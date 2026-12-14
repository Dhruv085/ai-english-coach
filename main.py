"""
main.py â€” Entry Point & Conversation Orchestrator (v2.0)

v2.0 Changes:
  - VRAM-cycled conversation loop (STT â†” LLM cycling via VRAMManager)
  - Pipelined TTS: enqueue sentences as LLM generates them
  - Fuzzy stop keyword detection (Levenshtein similarity â‰¥ 0.80)
  - Explicit phase logging (LISTEN / THINK / SPEAK)

How to run:
    python main.py --scenario coffee_shop
    python main.py --scenario job_interview --difficulty intermediate
    python main.py --history
    python main.py --list
"""

import argparse
import json
import logging
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import time
from pathlib import Path
import event_bus

from config import (
    SCENARIOS_DIR, STOP_KEYWORDS, STOP_KEYWORD_FUZZY_THRESHOLD,
    MAX_SESSION_TURNS, FILLER_WORDS, LONG_PAUSE_THRESHOLD_SEC, LOGS_DIR
)
from session_manager import SessionManager
from stt_engine import STTEngine
from llm_engine import LLMEngine, SESSION_END_MARKER
from tts_engine import TTSEngine
from vram_manager import VRAMManager
from analyzer import Analyzer
from profiler import profile_func, SpeedTracker

LOGS_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    filename=LOGS_DIR / f"session_{time.strftime('%Y-%m-%d')}.log",
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Fuzzy Stop Keyword Detection (v2.0)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _is_stop_intent(text: str) -> bool:
    """
    Check if the user intends to end the session.

    v2.0: Uses Levenshtein similarity for fuzzy matching.
    This catches natural speech like "can we end the session please"
    even if it doesn't exactly match any keyword.

    Falls back to exact matching if python-Levenshtein not installed.

    SAFETY: Uses whole-phrase matching only â€” not substring matching.
    This prevents words like 'quite' from accidentally matching 'quit'.
    Only the End Session button or clear full-phrase intent ends a session.
    """
    import re
    text_lower = text.lower().strip()

    # Whole-phrase match (safe â€” checks full phrase boundary, not substring)
    for kw in STOP_KEYWORDS:
        # Use word boundaries so "quit" won't match inside "quite"
        pattern = r'\b' + re.escape(kw.lower()) + r'\b'
        if re.search(pattern, text_lower):
            logger.info("Stop keyword phrase match: '%s'", kw)
            return True

    # Fuzzy match via Levenshtein
    try:
        from Levenshtein import ratio
        for kw in STOP_KEYWORDS:
            # Compare keyword against rolling windows of the transcript
            words = text_lower.split()
            kw_words = kw.split()
            window_size = len(kw_words) + 2  # slight buffer
            for i in range(max(1, len(words) - window_size + 1)):
                window = " ".join(words[i:i + window_size])
                sim = ratio(kw.lower(), window)
                if sim >= STOP_KEYWORD_FUZZY_THRESHOLD:
                    logger.info("Stop keyword fuzzy match: '%s' ~ '%s' (%.2f)", kw, window, sim)
                    return True
    except ImportError:
        logger.debug("python-Levenshtein not found. Using exact matching only.")

    return False


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Helpers
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def load_scenario(name: str) -> dict:
    path = SCENARIOS_DIR / f"{name}.json"
    if not path.exists():
        available = [f.stem for f in SCENARIOS_DIR.glob("*.json")]
        print(f"\nâŒ Scenario '{name}' not found.")
        print(f"   Available: {', '.join(available)}")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def list_scenarios():
    print("\nðŸ“š Available Scenarios:\n")
    for path in sorted(SCENARIOS_DIR.glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        icon = {"beginner": "ðŸŸ¢", "intermediate": "ðŸŸ¡", "advanced": "ðŸ”´"}.get(s["difficulty"], "âšª")
        print(f"  {icon} {s['name']:<22} {s['display_name']} ({s['difficulty']})")
    print()


STRUCTURAL_FILLERS = [
    "basically", "you know", "kind of", "sort of", "actually", 
    "literally", "i mean", "okay so", "so basically", "anyways"
]

def detect_fillers(text: str) -> dict:
    text_lower = text.lower()
    word_list = []
    cognitive = 0
    structural = 0
    
    for filler in FILLER_WORDS:
        count = text_lower.count(filler)
        if count > 0:
            word_list.extend([filler] * count)
            if filler in STRUCTURAL_FILLERS:
                structural += count
            else:
                cognitive += count
                
    return {"words": word_list, "cognitive": cognitive, "structural": structural}


def show_history(sm: SessionManager):
    sessions = sm.list_sessions()
    if not sessions:
        print("\nðŸ“­ No sessions recorded yet.")
        return
    print(f"\n{'â”€'*72}")
    print(f"{'#':<4} {'Scenario':<22} {'Difficulty':<14} {'Date':<12} {'CEFR':<6} {'Score':<8} Turns")
    print(f"{'â”€'*72}")
    for i, s in enumerate(sessions, 1):
        score = f"{s['fluency_score']:.1f}" if s['fluency_score'] else "â€”"
        date  = s['started_at'][:10] if s.get('started_at') else "?"
        # Try to get CEFR level from stored feedback
        cefr = "â€”"
        if s.get('feedback_json'):
            try:
                fb = json.loads(s['feedback_json']) if isinstance(s['feedback_json'], str) else s['feedback_json']
                cefr = fb.get("cefr_level", "â€”")
            except Exception:
                pass
        print(f"{i:<4} {s['scenario_name']:<22} {s['difficulty']:<14} {date:<12} {cefr:<6} {score:<8} {s['total_turns']}")
    print(f"{'â”€'*72}\n")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Main Conversation Loop (v2.0 â€” VRAM-Cycled + Pipelined)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@profile_func('SESSION')
def run_session(scenario_name: str, difficulty: str, genre: str = "", custom_genre: str = "", topic_keywords: str = ""):
    """Start and run a full VRAM-cycled coaching session."""

    print("\n" + "â•"*62)
    print("  ðŸŽ“  AI ENGLISH COACH v2.0 â€” Conversation Session")
    print("â•"*62)

    # Load scenario
    if scenario_name == "impromptu_speaking":
        final_genre = custom_genre if genre == "Custom" else genre
        
        difficulty_mode = difficulty.lower()
        if difficulty_mode == "beginner":
            difficulty_prompt = "Keep the topic simple, relatable, and easy to understand. Use basic vocabulary. Example: 'Working from home is always better than working in an office.'"
        elif difficulty_mode == "intermediate":
            difficulty_prompt = "Make the topic moderately complex, requiring some thought and nuance. Example: 'The most honest feedback an intern ever receives comes from the person who was too busy to soften it.'"
        elif difficulty_mode == "advanced":
            difficulty_prompt = "Make the topic highly abstract, controversial, or philosophically complex. Use sophisticated vocabulary. Example: 'True altruism is a myth; every act of charity is inherently self-serving.'"
        else: # expert or other
            difficulty_prompt = "Make the topic brutally difficult, extremely abstract, and highly polarizing. Demand flawless logic and elite rhetorical skills. Example: 'The concept of a meritocracy is a statistical illusion designed to comfort the fortunate.'"

        scenario = {
            "name": "impromptu_speaking",
            "display_name": f"Impromptu Speaking ({final_genre})",
            "description": f"An elite impromptu speaking challenge centered on {final_genre}. Context keywords: {topic_keywords}.",
            "difficulty": difficulty,
            "ai_persona": f"You are an elite communication coach. The user is practicing impromptu speaking. The focus context is: '{final_genre}' and '{topic_keywords}'. DIFFICULTY MODE: {difficulty_mode.upper()}. {difficulty_prompt} Your FIRST message MUST welcome them and immediately deliver a single, provocative declarative statement for them to debate. The statement must have a strong point of view and two defensible sides. It must NEVER be a question, NEVER a neutral observation, and NEVER contain a request to 'discuss' or ask 'what do you think'. Introduce this topic statement and tell them to begin their argument. For all subsequent turns, act as a strict intellectual challenger: NEVER evaluate mid-session, and use constant Socratic pressure.",
            "target_vocabulary": [],
            "evaluation_focus": ["Structural Coherence", "Opening Impact", "Argument Density", "Vocabulary Precision", "Closure Quality", "Composure Under Challenge"]
        }
    else:
        scenario = load_scenario(scenario_name)
        if difficulty:
            scenario["difficulty"] = difficulty

    print(f"\n  ðŸ“Œ Scenario  : {scenario['display_name']}")
    print(f"  ðŸ“Š Difficulty: {scenario['difficulty'].capitalize()}")
    print(f"  ðŸŽ¯ Focus     : {scenario.get('description', '')}")
    print(f"\n  ðŸ’¡ To end session, say: 'end session', 'I'm done', etc.")
    print("â”€"*62)

    # â”€â”€ Initialise all engines â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    print("\nâ³ Starting up engines...\n")
    
    event_bus.bus.publish("setup_progress", {"message": "Starting Data Context...", "progress": 10})
    sm   = SessionManager()
    
    event_bus.bus.publish("setup_progress", {"message": "Loading TTS Engine (Kokoro)...", "progress": 30})
    tts  = TTSEngine()          # CPU â€” loads first, no VRAM conflict
    
    event_bus.bus.publish("setup_progress", {"message": "Loading STT Engine (CrisperWhisper)...", "progress": 60})
    stt  = STTEngine()          # GPU â€” CrisperWhisper loaded now
    
    event_bus.bus.publish("setup_progress", {"message": "Loading Conversation Core...", "progress": 90})
    active_goals = sm.get_active_curriculum_goals()
    llm  = LLMEngine(scenario, curriculum_goals=active_goals)  # Ollama checked; model NOT loaded to VRAM yet
    vram = VRAMManager(stt, llm)

    # STT is on GPU after __init__ â€” register as current slot
    from vram_manager import VRAMSlot
    vram._current = VRAMSlot.STT   # Reflect actual state after STTEngine.__init__

    event_bus.bus.publish("setup_progress", {"message": "Agents Ready!", "progress": 100})
    print("\nâœ… All engines ready!\n" + "â”€"*62)

    # â”€â”€ Start session â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    session_id = sm.start_session(scenario_name, scenario["difficulty"])
    logger.info("Session started: %s", session_id)
    import ai_router
    from profiler import SessionTimelineLogger
    SessionTimelineLogger.start(session_id, mode=ai_router.get_mode(), device="PC")

    # â”€â”€ Opening line â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    opening = scenario.get("opening_line") or llm.get_opening_line()
    event_bus.bus.publish("state", "SPEAKING")
    event_bus.bus.publish("transcript_ai", {"text": opening})
    
    print(f"\n  [AI Coach] {opening}\n")
    tts.speak(opening)   # Blocking â€” we want this fully spoken before listening
    sm.log_utterance(session_id, "ai", 0, opening, [], 0.0, [])

    # â”€â”€ Conversation loop â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    turn_number     = 1
    last_speech_end = time.time()
    session_active  = True
    full_ai_response = ""

    try:
        while session_active and turn_number <= MAX_SESSION_TURNS:

            # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• PHASE A â€” LISTEN â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
            SpeedTracker.reset_turn()
            logger.debug("--- PHASE A: LISTEN (turn %d) ---", turn_number)
            SessionTimelineLogger.log("TURN", f"Turn {turn_number} STARTED (Phase A: LISTEN)")
            vram.switch_to_stt()   # CrisperWhisper on GPU, Qwen3 off
            
            event_bus.bus.publish("state", "LISTENING")
            
            result = stt.listen_and_transcribe()
            
            import stt_engine
            if getattr(stt_engine, 'END_SESSION_TRIGGERED', False):
                stt_engine.END_SESSION_TRIGGERED = False
                session_active = False
                print("\n  [Session ended gracefully via UI...]")
                logger.info("End Session UI button triggered. Ending session.")
                break

            if result.is_empty or not result.text.strip():
                print("  (Didn't catch that â€” please speak again)")
                continue

            # Inject mid-utterance pauses > 1.5s
            if result.word_timestamps:
                parts = []
                last_end = 0.0
                for i, wt in enumerate(result.word_timestamps):
                    if i > 0:
                        gap = wt["start"] - last_end
                        if gap >= 1.5:
                            parts.append(f"[pause {gap:.1f}s]")
                    parts.append(wt["word"])
                    last_end = wt["end"]
                result.text = " ".join(parts)
                
            event_bus.bus.publish("transcript_user", {"text": result.text})

            # Compute pause before this utterance
            pause_before = max(0.0, result.speech_start - last_speech_end)
            if pause_before >= LONG_PAUSE_THRESHOLD_SEC:
                logger.debug("Long pause: %.1fs before turn %d", pause_before, turn_number)

            # Detect fillers in transcript
            filler_data = detect_fillers(result.text)
            SessionTimelineLogger.log("SPEECH", f"Turn {turn_number} User spoke | words={len(result.text.split())} | dur={result.duration_sec:.2f}s | pause={pause_before:.2f}s | fillers={len(filler_data['words'])}")

            # Log user utterance
            sm.log_utterance(
                session_id, "user", turn_number, result.text,
                result.word_timestamps, pause_before, filler_data["words"],
                cognitive_fillers=filler_data["cognitive"],
                structural_fillers=filler_data["structural"],
                started_at=result.speech_start,
                ended_at=result.speech_end,
                duration_sec=result.duration_sec,
            )

            # Check stop intent (fuzzy matching)
            if _is_stop_intent(result.text):
                session_active = False
                print("\n  [Session ending gracefully...]")
                logger.info("Stop intent detected. Ending session.")
                break

            # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• PHASE B â€” THINK + SPEAK (Pipelined) â•â•â•â•â•â•â•â•â•â•â•â•
            logger.debug("--- PHASE B: THINK + SPEAK (pipelined) ---")
            vram.switch_to_llm()   # Qwen3 on GPU, CrisperWhisper off

            event_bus.bus.publish("state", "THINKING")

            full_ai_response = ""
            sentence_count   = 0
            first_sentence   = True
            tts_chars_sent   = 0
            TTS_SPEAK_CHAR_LIMIT = 280

            # Metrics
            stt_latency = time.time() - result.speech_end
            llm_start_time = time.time()
            tts.reset_metrics()

            print("\n  [AI Coach] ", end="", flush=True)

            # Stream sentences from LLM â†’ enqueue each to TTS immediately
            for sentence in llm.get_response_streaming(result.text):
                if first_sentence:
                    ttft = time.time() - llm_start_time
                    total_delay = time.time() - result.speech_end
                    print(f"\n  [âš¡ Metrics: STT={stt_latency:.2f}s | LLM={ttft:.2f}s | Total Delay={total_delay:.2f}s]\n  ", end="", flush=True)
                    event_bus.bus.publish("state", "SPEAKING")
                    SessionTimelineLogger.log("LATENCY", f"Turn {turn_number} | STT={stt_latency:.2f}s | LLM_TTFT={ttft:.2f}s | TotalDelay={total_delay:.2f}s")
                    first_sentence = False

                # Check if this sentence contains the session-end signal
                if SESSION_END_MARKER in sentence:
                    sentence = sentence.replace(SESSION_END_MARKER, "").strip()
                    session_active = False

                if sentence.strip():
                    event_bus.bus.publish("transcript_ai", {"text": sentence})
                    print(sentence + " ", end="", flush=True)
                    full_ai_response += sentence + " "
                    if tts_chars_sent < TTS_SPEAK_CHAR_LIMIT:
                        tts.enqueue(sentence)   # Non-blocking synthesis + queue
                        tts_chars_sent += len(sentence)
                    sentence_count += 1
            print("\n")
            
            # Wait for all enqueued audio to finish playing
            tts.wait_for_completion()
            time.sleep(1.2) # Delay to allow speakers to naturally die out before listening

            # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• PHASE C â€” LOG & FREE VRAM â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
            full_ai_response = full_ai_response.strip()
            
            # Calculate TTS latency metrics
            ttft_sec = getattr(tts, 'playback_start_time', 0.0) - llm_start_time
            if ttft_sec < 0 or ttft_sec > 100: ttft_sec = 0.0
            tts_duration_sec = getattr(tts, 'playback_end_time', 0.0) - getattr(tts, 'playback_start_time', 0.0)
            if tts_duration_sec < 0 or tts_duration_sec > 1000: tts_duration_sec = 0.0
            
            sm.log_utterance(session_id, "ai", turn_number, full_ai_response, [], 0.0, [],
                             ttft_sec=ttft_sec, tts_duration_sec=tts_duration_sec)
            SessionTimelineLogger.log("TURN", f"Turn {turn_number} COMPLETED | ttft={ttft_sec:.2f}s | tts_dur={tts_duration_sec:.2f}s")

            # Free all VRAM between turns (Kokoro plays on CPU anyway)
            vram.release_all()

            last_speech_end = time.time()
            turn_number += 1
            SpeedTracker.print_turn_summary(turn_number - 1)

            if not session_active:
                break

    except KeyboardInterrupt:
        print("\n\n  âš ï¸  Session interrupted (Ctrl+C).")
        logger.warning("Session interrupted via KeyboardInterrupt.")

    finally:
        # â”€â”€ End and queue analysis â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        sm.end_session(session_id, turn_number - 1)
        stt.close()
        tts.close()

        print("\n" + "â”€"*62)
        print(f"  âœ… Session ended | Turns: {turn_number - 1} | ID: {session_id[:8]}...")
        print("â”€"*62)
        print("\nâ³ Queuing background feedback report...")

        # Fire session complete immediately so UI returns to Dashboard
        event_bus.bus.publish("session_complete", {"session_id": session_id})

        def background_analysis():
            t_ana = time.perf_counter()
            SessionTimelineLogger.log("ANALYSIS", "Background post-session analysis STARTED")
            bg_sm = None
            try:
                bg_sm = SessionManager()
                analyzer = Analyzer()
                analyzer.analyze_session(session_id, bg_sm)
                logger.info("Session analysis complete. Feedback saved. Session ID: %s", session_id)
                SessionTimelineLogger.log("ANALYSIS", f"Background post-session analysis COMPLETED in {time.perf_counter() - t_ana:.2f}s")
                SessionTimelineLogger.stop()
                event_bus.bus.publish("analysis_ready", {"session_id": session_id})
            except Exception as e:
                logger.error("Error in background analysis: %s", e)
                SessionTimelineLogger.stop()
            finally:
                if bg_sm:
                    bg_sm.close()

        # Run analysis detached so context token crunching doesn't freeze the session
        import threading
        threading.Thread(target=background_analysis, daemon=True).start()



# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# CLI Entry Point
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def main():
    parser = argparse.ArgumentParser(
        description="AI English Coach v2.0 â€” Voice role-play + CEFR feedback",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --scenario coffee_shop
  python main.py --scenario job_interview --difficulty intermediate
  python main.py --history
  python main.py --list
        """,
    )
    parser.add_argument("--scenario",   type=str)
    parser.add_argument("--difficulty", type=str,
                        choices=["beginner", "intermediate", "advanced"])
    parser.add_argument("--history",    action="store_true", help="Show past sessions")
    parser.add_argument("--list",       action="store_true", help="List scenarios")
    args = parser.parse_args()

    if args.list:
        list_scenarios()
        return

    if args.history:
        sm = SessionManager()
        show_history(sm)
        sm.close()
        return

    if not args.scenario:
        print("\nâŒ Please specify a scenario. Use --list to see options.\n")
        parser.print_help()
        sys.exit(1)

    run_session(args.scenario, args.difficulty or "")


if __name__ == "__main__":
    main()

