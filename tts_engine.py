"""
tts_engine.py â€” Text-to-Speech Pipeline (v2.0)

v2.0 Changes:
  - Audio queue + background playback thread
  - enqueue(text): non-blocking, fires TTS and adds to queue
  - wait_for_completion(): blocks until queue is empty
  - interrupt(): clears queue immediately (user started speaking)
  - speak() kept for non-pipelined use (opening line, analyzer)

This enables pipelined execution: TTS plays sentence 1 while
the LLM is still generating sentence 2.

Kokoro still runs on CPU â€” uses ZERO VRAM.
"""

import logging
import queue
import threading
import numpy as np
import sounddevice as sd

from config import KOKORO_VOICE, KOKORO_SPEED, KOKORO_SAMPLE_RATE

from profiler import profile_func
logger = logging.getLogger(__name__)


class TTSEngine:
    """
    Converts text to speech with pipelined audio queue.

    v2.0 usage (pipelined):
        tts = TTSEngine()
        for sentence in llm.get_response_streaming(user_text):
            tts.enqueue(sentence)       # Non-blocking. Starts playing immediately.
        tts.wait_for_completion()       # Block until all audio is done.

    Legacy usage (blocking):
        tts.speak("Hello!")            # Synthesize + play, blocks until done.
    """

    def __init__(self):
        print("  [TTS] Loading Kokoro 82M (CPU)...")
        try:
            from kokoro import KPipeline
            self._pipeline = KPipeline(lang_code="a")   # "a" = American English
            self._voice    = KOKORO_VOICE
            self._speed    = KOKORO_SPEED
            print(f"  [TTS] âœ… Kokoro ready. Voice: {KOKORO_VOICE} (CPU only)")
            logger.info("Kokoro TTS loaded. Voice: %s", KOKORO_VOICE)
        except ImportError as e:
            raise SystemExit(f"\nâŒ Kokoro import failed. Error: {e}\nRun: pip install kokoro\n")

        # Text queue â€” sentences are queued as strings
        self._text_queue: queue.Queue = queue.Queue()
        # Audio queue â€” numpy arrays are queued here
        self._audio_queue: queue.Queue = queue.Queue()
        
        self._stop_event  = threading.Event()
        self._done_event  = threading.Event()
        self._done_event.set()   # Initially "done" (nothing playing)

        # Background threads â€” one synthesizes, one plays
        self._synthesis_thread = threading.Thread(
            target=self._synthesis_worker, daemon=True
        )
        self._playback_thread = threading.Thread(
            target=self._playback_worker, daemon=True
        )
        
        # Metrics tracking
        self.playback_start_time = 0.0
        self.playback_end_time = 0.0
        self._is_first_chunk = True
        
        self._synthesis_thread.start()
        self._playback_thread.start()
        logger.info("TTS background threads started.")

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # v2.0 Pipelined API
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def reset_metrics(self):
        """Reset tracking variables for a new turn."""
        self.playback_start_time = 0.0
        self.playback_end_time = 0.0
        self._is_first_chunk = True

    def enqueue(self, text: str):
        """
        Add text to playback queue. Playback and synthesis start automatically
        in the background thread.

        Called in a loop by main.py alongside LLM streaming:
            for sentence in llm.get_response_streaming(text):
                tts.enqueue(sentence)
        """
        if not text or not text.strip():
            return
        self._done_event.clear()
        self._text_queue.put(text)
        logger.debug("Enqueued text: %s...", text[:40])

    @profile_func('TTS')
    def wait_for_completion(self):
        """
        Block until all enqueued audio has finished playing.
        Call this after the streaming loop to wait for the last sentence.
        """
        self._done_event.wait()

    def interrupt(self):
        """
        Stop all audio immediately and clear the queue.
        Called when user starts speaking â€” no point finishing the AI's sentence.
        """
        sd.stop()
        while not self._text_queue.empty():
            try:
                self._text_queue.get_nowait()
            except queue.Empty:
                break
        while not self._audio_queue.empty():
            try:
                self._audio_queue.get_nowait()
            except queue.Empty:
                break
        self._done_event.set()
        logger.info("[TTS] Playback interrupted.")

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Legacy Blocking API (unchanged from v1.0, still used for opening line)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('TTS')
    def speak(self, text: str) -> float:
        """
        Synthesize and play text synchronously. Blocks until audio is done.
        Used for: opening lines, session-end goodbyes, short announcements.
        Returns audio duration in seconds.
        """
        if not text or not text.strip():
            return 0.0
        logger.info("TTS speak (blocking): %s...", text[:60])
        import time
        self.reset_metrics()
        self.playback_start_time = time.time()
        audio = self._synthesize(text)
        if audio is None or len(audio) == 0:
            return 0.0
        duration = len(audio) / KOKORO_SAMPLE_RATE
        sd.play(audio, samplerate=KOKORO_SAMPLE_RATE)
        sd.wait()
        self.playback_end_time = time.time()
        return duration

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Internal
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _synthesis_worker(self):
        """
        Background thread. Waits for text in the queue, synthesizes, and puts audio in audio queue.
        """
        while True:
            try:
                text = self._text_queue.get(timeout=0.05)
                audio = self._synthesize(text)
                self._audio_queue.put(audio)
                self._text_queue.task_done()
            except queue.Empty:
                continue

    def _playback_worker(self):
        """
        Background thread. Waits for audio in the queue and plays it.
        Sets _done_event when both queues drain.
        """
        import time
        while True:
            try:
                audio = self._audio_queue.get(timeout=0.05)
                if audio is not None and len(audio) > 0:
                    if self._is_first_chunk:
                        self.playback_start_time = time.time()
                        self._is_first_chunk = False
                        from profiler import SessionTimelineLogger
                        print(f"[{time.strftime('%H:%M:%S')}] [OFFLINE: KOKORO TTS] AI Speaking STARTED", flush=True)
                        SessionTimelineLogger.log("OFFLINE: KOKORO TTS", "AI Speaking STARTED")
                    t_play = time.perf_counter()
                    sd.play(audio, samplerate=KOKORO_SAMPLE_RATE)
                    sd.wait()
                    self.playback_end_time = time.time()
                    dur = time.perf_counter() - t_play
                    print(f"[{time.strftime('%H:%M:%S')}] [OFFLINE: KOKORO TTS] AI Speaking chunk ENDED ({dur:.2f}s)", flush=True)
                    SessionTimelineLogger.log("OFFLINE: KOKORO TTS", f"AI Speaking chunk ENDED ({dur:.2f}s)")
                self._audio_queue.task_done()
                
                if self._text_queue.empty() and self._audio_queue.empty():
                    self._done_event.set()
            except queue.Empty:
                if self._text_queue.empty() and self._audio_queue.empty():
                    self._done_event.set()
                continue

    @profile_func('TTS')
    def _synthesize(self, text: str) -> np.ndarray:
        """Run Kokoro on CPU. Returns audio as float32 numpy array."""
        import time
        t0 = time.perf_counter()
        print(f"[{time.strftime('%H:%M:%S')}] [TTS] Converting text->speech ({len(text)} chars)...", flush=True)
        try:
            parts = []
            for _, _, chunk in self._pipeline(text, voice=self._voice, speed=self._speed):
                if chunk is not None and len(chunk) > 0:
                    parts.append(chunk)
            if not parts:
                return np.array([], dtype=np.float32)
            out = np.concatenate(parts).astype(np.float32)
            print(f"[{time.strftime('%H:%M:%S')}] [TTS] Converted text->speech in {time.perf_counter() - t0:.2f}s", flush=True)
            return out
        except Exception as e:
            logger.error("TTS synthesis error: %s", e)
            return np.array([], dtype=np.float32)

    def close(self):
        """Stop playback and release audio device."""
        sd.stop()
        logger.info("TTS engine closed.")

