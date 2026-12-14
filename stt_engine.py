"""
stt_engine.py â€” Speech-to-Text Pipeline (v2.0)

v2.0 Changes:
  - CrisperWhisper as primary engine (verbatim filler capture)
  - faster-whisper medium as automatic fallback
  - offload_gpu() / reload_gpu() for VRAM cycling
  - VAD still runs on CPU (unchanged â€” correct by design)

Think of this module as the "ears" of the AI coach.
"""

import time
import queue
import logging
import numpy as np  # type: ignore
import sounddevice as sd  # type: ignore
from dataclasses import dataclass, field

from config import (  # type: ignore
    STT_ENGINE,
    CRISPER_DEVICE, CRISPER_COMPUTE_TYPE, CRISPER_LANGUAGE,
    WHISPER_MODEL_SIZE, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE, WHISPER_LANGUAGE,
    WHISPER_INITIAL_PROMPT,
    VAD_THRESHOLD, VAD_SILENCE_DURATION_MS, VAD_MIN_SPEECH_DURATION_MS,
    SAMPLE_RATE, AUDIO_CHUNK_MS, VAD_CHUNK_SAMPLES,
    VRAM_CYCLE_ENABLED
)

from profiler import profile_func
logger = logging.getLogger(__name__)

# Shared state for UI interaction
# Shared state for UI interaction
AUTOSEND_ENABLED = True
MANUAL_SEND_TRIGGERED = False
END_SESSION_TRIGGERED = False
SESSION_PAUSED = False

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Data Structure
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@dataclass
class TranscriptResult:
    """Everything returned after one user utterance is transcribed."""
    text: str
    word_timestamps: list = field(default_factory=list)  # [{word, start, end}, ...]
    duration_sec: float = 0.0
    speech_start: float = 0.0
    speech_end: float = 0.0
    is_empty: bool = False


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# STT Engine (v2.0)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class STTEngine:
    """
    Listens to microphone and transcribes speech to text.

    Primary:  CrisperWhisper (verbatim â€” preserves uh/um/false starts)
    Fallback: faster-whisper medium (if CrisperWhisper not installed)

    Supports VRAM cycling via offload_gpu() / reload_gpu().
    VAD (Silero) always runs on CPU â€” never uses VRAM.

    Usage:
        engine = STTEngine()
        result = engine.listen_and_transcribe()
        engine.offload_gpu()   # free VRAM before LLM loads
        engine.close()
    """

    def __init__(self):
        from typing import Any
        self._model: Any = None
        self._engine_type: str = ""   # "crisper" or "whisper"
        self._gpu_loaded: bool = False

        self._load_stt_model()

        # Silero VAD â€” always CPU
        logger.info("Loading Silero VAD (CPU)...")
        print("  [STT] Loading Silero VAD (CPU)...")
        from silero_vad import load_silero_vad  # type: ignore
        self._vad = load_silero_vad()
        print("  [STT] âœ… Silero VAD ready (CPU).")

        # Microphone stream â€” blocksize MUST be exactly 512 samples at 16kHz
        # Silero VAD v5.x rejects any other value. DO NOT compute from ms.
        self._audio_queue   = queue.Queue()
        self._chunk_samples = VAD_CHUNK_SAMPLES   # Hard-pinned: 512 samples = 32ms
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=self._chunk_samples,
            callback=self._mic_callback,
        )
        self._stream.start()
        print("  [STT] âœ… Microphone ready.")
        logger.info("STT engine initialised. Engine: %s | GPU loaded: %s",
                    self._engine_type, self._gpu_loaded)

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Model Loading (CrisperWhisper with fallback)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('STT')
    def _load_stt_model(self):
        """Try CrisperWhisper first. Auto-fall back to faster-whisper on failure."""
        if STT_ENGINE == "crisper":
            try:
                self._load_crisper()
                return
            except (ImportError, Exception) as e:
                print(f"  [STT] âš ï¸  CrisperWhisper failed: {e}")
                print("  [STT] â†©ï¸  Falling back to faster-whisper medium...")
                logger.warning("CrisperWhisper load failed (%s). Falling back.", e)
        self._load_whisper()

    def _load_crisper(self):
        """Load CrisperWhisper model onto GPU."""
        import crisperwhisper  # type: ignore
        print("  [STT] Loading CrisperWhisper (verbatim mode)...")
        self._model = crisperwhisper.load_model(
            device=CRISPER_DEVICE,
            compute_type=CRISPER_COMPUTE_TYPE,
        )
        self._engine_type = "crisper"
        self._gpu_loaded  = True
        print("  [STT] âœ… CrisperWhisper loaded on GPU.")
        logger.info("CrisperWhisper loaded on GPU.")

    def _load_whisper(self):
        """Load faster-whisper medium onto GPU (or CPU fallback)."""
        from faster_whisper import WhisperModel  # type: ignore
        
        import os
        try:
            # Windows Python 3.8+ requires explicit DLL directory addition.
            # CTranslate2 needs cublas64_12.dll, which is bundled with PyTorch.
            import torch  # type: ignore
            torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.exists(torch_lib) and hasattr(os, "add_dll_directory"):
                add_dll_directory_func = getattr(os, "add_dll_directory")
                add_dll_directory_func(torch_lib)
        except Exception as e:
            logger.warning("Failed to add torch lib to DLL search path: %s", e)

        print(f"  [STT] Loading faster-whisper '{WHISPER_MODEL_SIZE}'...")
        try:
            self._model = WhisperModel(
                WHISPER_MODEL_SIZE,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE_TYPE,
            )
            self._gpu_loaded = True
            print("  [STT] âœ… faster-whisper loaded on GPU.")
        except Exception as e:
            logger.warning("GPU load failed (%s). Using CPU.", e)
            print("  [STT] âš ï¸  GPU failed â€” switching to CPU.")
            self._model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
            self._gpu_loaded = False
        self._engine_type = "whisper"

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # VRAM Cycling
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('STT')
    def offload_gpu(self):
        """
        Move model weights off GPU into CPU RAM.
        Frees ~1.8GB VRAM (CrisperWhisper) or ~1.5GB (faster-whisper).
        Called by VRAMManager before the LLM loads.
        Takes ~150-200ms.
        """
        if not VRAM_CYCLE_ENABLED or not self._gpu_loaded:
            return
        try:
            if self._engine_type == "crisper" and hasattr(self._model, "to_cpu"):
                self._model.to_cpu()
            elif self._engine_type == "whisper" and hasattr(self._model, "model"):
                import ctranslate2  # type: ignore
                self._model.model.unload_model()
            self._gpu_loaded = False
            logger.info("[STT] Model offloaded from GPU.")
        except Exception as e:
            logger.warning("STT GPU offload failed: %s", e)

    @profile_func('STT')
    def reload_gpu(self):
        """
        Move model weights back onto GPU.
        Called by VRAMManager at the start of a new listening phase.
        Takes ~200-300ms.
        """
        if not VRAM_CYCLE_ENABLED or self._gpu_loaded:
            return
        try:
            if self._engine_type == "crisper" and hasattr(self._model, "to_cuda"):
                self._model.to_cuda()
            elif self._engine_type == "whisper" and hasattr(self._model, "model"):
                self._model.model.load_model()
            self._gpu_loaded = True
            logger.info("[STT] Model reloaded to GPU.")
        except Exception as e:
            logger.warning("STT GPU reload failed: %s", e)

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Public API
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('STT')
    def listen_and_transcribe(self) -> TranscriptResult:
        """
        Block until the user speaks and stops speaking.
        Returns a TranscriptResult with verbatim text and word timestamps.
        """
        print("\n  ðŸŽ¤ Listening... (speak now)")
        logger.info("Listening for speech...")

        speech_buffer    = []
        silence_samples  = 0
        speech_detected  = False
        speech_start_time = 0.0

        silence_threshold = int((VAD_SILENCE_DURATION_MS / 1000) * SAMPLE_RATE)

        # Clear stale audio
        while not self._audio_queue.empty():
            self._audio_queue.get_nowait()

        import stt_engine
        while True:
            # Check for End Session trigger
            if stt_engine.END_SESSION_TRIGGERED:
                # Do NOT set to False here, main.py needs to see it to break out of its loop.
                return TranscriptResult(text="", is_empty=True)

            # Check for manual send button trigger
            if stt_engine.MANUAL_SEND_TRIGGERED:
                stt_engine.MANUAL_SEND_TRIGGERED = False
                break
                
            try:
                chunk = self._audio_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            # If paused, perfectly drop chunks and keep silent
            if stt_engine.SESSION_PAUSED:
                try:
                    import event_bus
                    event_bus.bus.publish("volume", {"vo": 0.0, "vad": 0.0})
                except Exception:
                    pass
                continue

            # VAD runs on CPU â€” convert to torch tensor
            vad_score = self._vad_score(chunk)
            
            # Pulse the visualizer on the web interface
            try:
                import event_bus
                volume = float(np.sqrt(np.mean(chunk**2)))
                event_bus.bus.publish("volume", {"vo": volume, "vad": float(vad_score)})
            except Exception:
                pass

            if vad_score >= VAD_THRESHOLD:
                if not speech_detected:
                    speech_detected   = True
                    speech_start_time = time.time()
                speech_buffer.extend(chunk.tolist())
                silence_samples = 0
            else:
                if speech_detected:
                    speech_buffer.extend(chunk.tolist())
                    chunk_len: int = len(chunk)  # type: ignore
                    silence_samples += chunk_len
                    if stt_engine.AUTOSEND_ENABLED and silence_samples >= silence_threshold:
                        break   # Enough silence â†’ speech ended

        if not speech_buffer:
            return TranscriptResult(text="", is_empty=True)

        audio = np.array(speech_buffer, dtype=np.float32)
        duration_ms = len(audio) / SAMPLE_RATE * 1000
        
        if duration_ms < VAD_MIN_SPEECH_DURATION_MS:
            logger.info("Speech too short (%.1fms) - ignoring.", duration_ms)
            return TranscriptResult(text="", is_empty=True)

        speech_end_time = time.time()
        duration = len(audio) / SAMPLE_RATE

        return self._transcribe(audio, speech_start_time, speech_end_time, duration)

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Internal
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _vad_score(self, chunk: np.ndarray) -> float:
        """Run Silero VAD on a single audio chunk. Returns 0.0â€“1.0."""
        import torch  # type: ignore
        
        # Silero VAD requires EXACTLY 512 samples at 16kHz.
        # If the OS mic driver sends less, skip.
        if len(chunk) < 512:
            logger.debug("VAD skipped: chunk too short (%d samples)", len(chunk))
            return 0.0
            
        # If the OS mic driver ignores blocksize=512 and sends more (e.g. 1024),
        # slice off just the most recent 512 samples to prevent TorchScript crash.
        if len(chunk) > 512:
            chunk = chunk[-512:]
            
        tensor = torch.from_numpy(chunk).float()
        try:
            with torch.no_grad():
                score = self._vad(tensor, SAMPLE_RATE)
            return float(score.item())
        except Exception as e:
            logger.debug("VAD score error (chunk size %d): %s", len(chunk), e)
            return 0.0

    def _mic_callback(self, indata, frames, time_info, status):
        """sounddevice callback â€” fires every 30ms with new audio chunk."""
        if status:
            logger.warning("Mic status: %s", status)
        self._audio_queue.put(indata[:, 0].copy())

    @profile_func('STT')
    def _transcribe(self, audio, speech_start, speech_end, duration) -> TranscriptResult:
        """Send buffered audio to the loaded STT model."""
        print("  [STT] ðŸ”„ Transcribing...")
        logger.info("Transcribing %.1fs of audio (engine: %s)", duration, self._engine_type)

        try:
            if self._engine_type == "crisper":
                return self._transcribe_crisper(audio, speech_start, speech_end, duration)
            else:
                return self._transcribe_whisper(audio, speech_start, speech_end, duration)
        except Exception as e:
            logger.error("Transcription failed: %s", e)
            return TranscriptResult(text="", is_empty=True)

    def _transcribe_crisper(self, audio, speech_start, speech_end, duration) -> TranscriptResult:
        """CrisperWhisper transcription â€” returns verbatim text with fillers."""
        result = self._model.transcribe(
            audio,
            language=CRISPER_LANGUAGE,
            word_timestamps=True,
        )
        text = result.get("text", "").strip()
        word_timestamps = [
            {"word": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3)}
            for w in result.get("words", [])
        ]
        print(f"  [You] {text}")
        logger.info('CrisperWhisper: "%s"', text)
        return TranscriptResult(
            text=text, word_timestamps=word_timestamps,
            duration_sec=duration, speech_start=speech_start,
            speech_end=speech_end, is_empty=(not text)
        )

    def _transcribe_whisper(self, audio, speech_start, speech_end, duration) -> TranscriptResult:
        """faster-whisper transcription (fallback path)."""
        segments, _ = self._model.transcribe(
            audio, 
            language=WHISPER_LANGUAGE, 
            word_timestamps=True, 
            vad_filter=False,
            initial_prompt=WHISPER_INITIAL_PROMPT
        )
        full_text = ""
        word_timestamps = []
        for seg in segments:
            full_text += seg.text
            if seg.words:
                for w in seg.words:
                    word_timestamps.append({
                        "word": w.word.strip(),
                        "start": round(w.start, 3),
                        "end": round(w.end, 3)
                    })
        full_text = full_text.strip()
        print(f"  [You] {full_text}")
        logger.info('faster-whisper: "%s"', full_text)
        return TranscriptResult(
            text=full_text, word_timestamps=word_timestamps,
            duration_sec=duration, speech_start=speech_start,
            speech_end=speech_end, is_empty=(not full_text)
        )

    def close(self):
        """Stop microphone stream."""
        if self._stream:
            self._stream.stop()
            self._stream.close()
        logger.info("STT engine closed.")

