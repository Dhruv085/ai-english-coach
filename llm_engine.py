"""
llm_engine.py â€” Conversational AI Brain (v2.0)

v2.0 Changes:
  - get_response_streaming(): yields sentences as they're generated
    (used with stream2sentence for pipelined TTS)
  - offload_gpu() / reload_gpu(): VRAM cycling support
  - get_response() kept for compatibility (non-streaming/analyzer use)

Think of this as the "mind" of the AI coach.
"""

import json
import logging
import requests
from config import (
    OLLAMA_BASE_URL, OLLAMA_CHAT_URL, OLLAMA_HEALTH_URL,
    OLLAMA_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS, LLM_NUM_CTX,
    STOP_KEYWORDS, VRAM_CYCLE_ENABLED, STREAM2SENTENCE_MIN_CHARS
)

from profiler import profile_func
logger = logging.getLogger(__name__)
SESSION_END_MARKER = "[SESSION_END]"


class LLMEngine:
    """
    Manages the AI conversation via Ollama REST API.

    v2.0 key method: get_response_streaming() â€” yields sentences
    one at a time as the LLM generates them. This enables TTS to
    start speaking the first sentence while the LLM writes the second.

    Usage:
        llm = LLMEngine(scenario)
        for sentence in llm.get_response_streaming("Hi, a latte please"):
            tts.enqueue(sentence)   # speak each sentence immediately
    """

    def __init__(self, scenario: dict, curriculum_goals: list[str] = None):
        import ai_router
        if ai_router.get_mode() == "offline":
            self._check_ollama_running()
        self.scenario      = scenario
        self.curriculum_goals = curriculum_goals or []
        self.system_prompt = self._build_system_prompt(scenario)
        self.history: list[dict] = []
        # Seed opening line
        opening = scenario.get("opening_line", "Hello! Let's begin.")
        self.history.append({"role": "assistant", "content": opening})
        logger.info("LLM engine ready. Model: %s | Scenario: %s",
                    OLLAMA_MODEL, scenario["name"])

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # VRAM Cycling
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('LLM')
    def offload_gpu(self):
        """
        Tell Ollama to unload the model from VRAM.
        Frees ~2.5GB VRAM. Called by VRAMManager before STT reloads.
        Takes ~150-200ms.
        """
        import ai_router
        if ai_router.get_mode() != "offline" or not VRAM_CYCLE_ENABLED:
            return
        try:
            # Ollama's keep_alive=0 forces immediate model unload
            payload = {
                "model": OLLAMA_MODEL,
                "messages": [{"role": "user", "content": " "}],
                "keep_alive": 0,    # 0 = unload immediately after response
                "stream": False,
                "options": {"num_predict": 1}
            }
            requests.post(OLLAMA_CHAT_URL, json=payload, timeout=10)
            logger.info("[LLM] Model offloaded from GPU (keep_alive=0).")
        except Exception as e:
            logger.warning("LLM GPU offload failed: %s", e)

    @profile_func('LLM')
    def reload_gpu(self):
        """
        Warm up Ollama model back into VRAM.
        Sends a tiny 1-token dummy request to force model load.
        Takes ~200-400ms on first load, ~100ms on subsequent loads.
        """
        import ai_router
        if ai_router.get_mode() != "offline" or not VRAM_CYCLE_ENABLED:
            return
        try:
            payload = {
                "model": OLLAMA_MODEL,
                "messages": [{"role": "user", "content": " "}],
                "keep_alive": "10m",  # Keep loaded for 10 minutes
                "stream": False,
                "options": {"num_predict": 1}
            }
            requests.post(OLLAMA_CHAT_URL, json=payload, timeout=30)
            logger.info("[LLM] Model reloaded to GPU.")
        except Exception as e:
            logger.warning("LLM GPU reload failed: %s", e)

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Streaming Response (v2.0 â€” primary method)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('LLM')
    def get_response_streaming(self, user_text: str):
        """
        Send the user's message to the LLM and YIELD sentences as they arrive.

        Uses stream2sentence to detect sentence boundaries in the token stream.
        Each yielded string is a complete sentence/clause ready for TTS.

        This is the key to pipelined latency: TTS starts on sentence 1
        while the LLM is still generating sentence 2.

        Args:
            user_text: What the user said (transcribed text)

        Yields:
            str â€” one complete sentence at a time, in order
        """
        self.history.append({"role": "user", "content": user_text})
        messages = [{"role": "system", "content": self.system_prompt}] + self.history

        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": True,
            "keep_alive": "10m",
            "options": {
                "temperature": LLM_TEMPERATURE,
                "num_predict": LLM_MAX_TOKENS,
                "num_ctx": LLM_NUM_CTX,
            }
        }

        import ai_router, re
        if ai_router.get_mode() != "offline":
            try:
                resp = ai_router.generate_text(
                    messages, task_type="chat",
                    temperature=LLM_TEMPERATURE, max_tokens=LLM_MAX_TOKENS
                )
                self.history.append({"role": "assistant", "content": resp})
                # Split into short clauses (commas, semicolons, dashes, periods) so Kokoro TTS starts speaking in ~2s
                clean_resp = resp.replace("**", "").replace("*", "")
                buf = ""
                for part in re.split(r'(?<=[.!?,;:\u2014])\s+', clean_resp.strip()):
                    buf = (buf + " " + part).strip() if buf else part
                    if len(buf) >= 35 or (buf and buf[-1] in ".!?"):
                        yield buf
                        buf = ""
                if buf:
                    yield buf
                return
            except Exception as e:
                logger.error("Online LLM error: %s", e)
                yield "I'm sorry, I had trouble reaching the online AI. Please check your API key."
                return

        try:
            from stream2sentence import generate_sentences

            # Token generator from Ollama stream
            def token_generator():
                with requests.post(
                    OLLAMA_CHAT_URL, json=payload, stream=True, timeout=60
                ) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line.decode("utf-8"))
                            token = chunk.get("message", {}).get("content", "")
                            if not token and "response" in chunk:
                                token = chunk.get("response", "")
                            if token:
                                logger.debug(f"[LLM_TOKEN] '{token}'")
                                yield token
                            if chunk.get("done"):
                                break
                        except json.JSONDecodeError:
                            continue

            # Collect full response for history
            full_response = ""
            for sentence in generate_sentences(
                token_generator(),
                minimum_sentence_length=STREAM2SENTENCE_MIN_CHARS,
                minimum_first_fragment_length=STREAM2SENTENCE_MIN_CHARS,
                quick_yield_single_sentence_fragment=True
            ):
                sentence = sentence.strip()
                if not sentence:
                    continue
                # Fail-safe: if stream2sentence yielded a fragment that doesn't end in punctuation, 
                # append a period so Kokoro CPU doesn't hang trying to process an unfinished clause.
                if sentence[-1] not in ".!?,;:\n":
                    sentence += "."
                full_response += sentence + " "
                logger.debug("[LLM] Sentence yielded: %s", sentence[:60])
                yield sentence

            full_response = full_response.strip()
            self.history.append({"role": "assistant", "content": full_response})
            logger.info("[LLM] Full response stored: %s", full_response[:80])

        except ImportError:
            # stream2sentence not installed â€” fall back to full response
            logger.warning("stream2sentence not installed. Falling back to full response.")
            response = self.get_response(user_text, _already_added=True)
            yield response

        except requests.exceptions.ConnectionError:
            logger.error("Ollama connection refused.")
            yield "I'm sorry, I seem to have lost my connection. Could you repeat that?"

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Non-Streaming Response (kept for analyzer and fallback use)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('LLM')
    def get_response(self, user_text: str, _already_added: bool = False) -> str:
        """
        Get the full response in one call (non-streaming).
        Used by analyzer.py and as fallback when stream2sentence is unavailable.
        """
        if not _already_added:
            self.history.append({"role": "user", "content": user_text})

        messages = [{"role": "system", "content": self.system_prompt}] + self.history
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "keep_alive": "10m",
            "options": {
                "temperature": LLM_TEMPERATURE,
                "num_predict": LLM_MAX_TOKENS,
                "num_ctx": LLM_NUM_CTX,
            }
        }
        import ai_router
        try:
            response = ai_router.generate_text(
                messages, task_type="chat",
                temperature=LLM_TEMPERATURE, max_tokens=LLM_MAX_TOKENS, num_ctx=LLM_NUM_CTX
            )
            self.history.append({"role": "assistant", "content": response})
            return response
        except Exception as e:
            logger.error("LLM non-stream error: %s", e)
            return "I'm sorry, something went wrong. Let's continue."

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Helpers
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def get_opening_line(self) -> str:
        return self.scenario.get("opening_line", "Hello! Let's begin.")

    def reset(self):
        self.history = []
        opening = self.scenario.get("opening_line", "Hello!")
        self.history.append({"role": "assistant", "content": opening})

    def get_history(self) -> list[dict]:
        return self.history.copy()

    def _is_ollama_process_running(self) -> bool:
        """
        Check if the 'ollama' process is currently running on the Windows system.
        This is like looking outside to see if Ollama's shop is open, even if the door is temporarily locked.
        """
        import subprocess
        try:
            # We use Windows' built-in 'tasklist' tool to list all running programs
            output = subprocess.check_output("tasklist", shell=True).decode('utf-8', errors='ignore')
            return "ollama" in output.lower()
        except Exception as e:
            logger.debug("Failed to scan process list: %s", e)
            return False

    def _check_ollama_running(self):
        """
        Ensure Ollama is running and responding.
        
        We act like a persistent courier trying to deliver a parcel:
        1. We try to ring the front doorbell (standard local URL).
        2. If that fails, we try the side door (explicit IPv4 address 127.0.0.1).
        3. We check the driveway to see if the car is parked (Windows process list).
        4. If the car is there, we wait and knock again (retrying up to 5 times).
        """
        import time
        import requests
        from config import OLLAMA_HEALTH_URL
        
        # Determine fallback URL using explicit IP in case localhost has IPv6 resolution hiccups
        fallback_url = OLLAMA_HEALTH_URL.replace("localhost", "127.0.0.1")
        
        max_attempts = 5
        for attempt in range(1, max_attempts + 1):
            # Try standard URL first
            try:
                r = requests.get(OLLAMA_HEALTH_URL, timeout=3)
                r.raise_for_status()
                print("  [LLM] âœ… Ollama is running and responding.")
                return
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                # Try fallback URL (explicit IPv4 127.0.0.1)
                try:
                    r = requests.get(fallback_url, timeout=3)
                    r.raise_for_status()
                    print("  [LLM] âœ… Ollama is running and responding (via IPv4 fallback).")
                    return
                except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                    pass
            
            # If we reached here, connection failed. Let's check if process is active.
            process_active = self._is_ollama_process_running()
            
            if attempt < max_attempts:
                if process_active:
                    print(f"  [LLM] âš ï¸ Ollama program is running, but the connection was refused. "
                          f"Waiting for it to wake up... (Attempt {attempt}/{max_attempts})")
                else:
                    print(f"  [LLM] âš ï¸ Cannot reach Ollama yet. "
                          f"Retrying connection... (Attempt {attempt}/{max_attempts})")
                time.sleep(2)
        
        # If we failed all attempts
        process_active = self._is_ollama_process_running()
        if process_active:
            print("\nâŒ ERROR: Ollama is running on your computer, but is not responding to network requests!\n"
                  "This usually means the program is frozen, or your GPU is overloaded.\n"
                  "Please close Ollama from your system tray/taskbar, then reopen it and try again.\n")
        else:
            print("\nâŒ ERROR: Ollama is not running!\n"
                  "Please open the Ollama app or run: ollama serve\n")
        raise SystemExit(1)

    def _build_system_prompt(self, scenario: dict) -> str:
        stop_kw_list = ", ".join(f'"{kw}"' for kw in STOP_KEYWORDS[:6])
        vocab_list   = ", ".join(scenario.get("target_vocabulary", []))
        focus_list   = "\n  - ".join(scenario.get("evaluation_focus", []))
        difficulty   = scenario.get("difficulty", "intermediate")
        
        curriculum_instruction = ""
        if self.curriculum_goals:
            goals_list = "\n  - ".join(self.curriculum_goals)
            curriculum_instruction = f"\nCURRICULUM GOALS (IMPORTANT - TEST THE USER):\n  The user has recently failed the following grammar rules. Naturally steer the conversation to FORCE the user to practice these structures:\n  - {goals_list}\n"

        return f"""You are playing the following character for an English conversation practice session.

CHARACTER: {scenario.get('ai_persona', 'A friendly conversation partner.')}

SCENARIO: {scenario.get('description', '')}
{curriculum_instruction}
DIFFICULTY LEVEL: {difficulty}
  - beginner:     Use simple, short sentences. Avoid idioms.
  - intermediate: Use varied vocabulary. Occasional idioms are fine.
  - advanced:     Use complex structures, idioms, and sophisticated vocabulary.

RULES â€” follow strictly:
  1. Keep every response engaging and informative (3-4 sentences). Provide enough detail and context so the learner can naturally pick up the conversation and learn from your phrasing. Do NOT write mini-essays or over-explain.
  2. ACT HUMAN. Radically ban academic phrasing, robotic lists, and overly formal structures. 
  3. Use natural back-channeling markers (e.g., "Hmm,", "Right,", "I see,", "Oh,", "Yeah,") occasionally at the start of your responses to mimic real human dialogue.
  4. Stay fully in character. Never break character to give grammar corrections. If the learner makes a mistake, simply respond naturally.
  5. When natural, use these vocabulary words: {vocab_list}
  6. Focus conversation around: {focus_list}
  7. Match your language complexity to the difficulty level.

SESSION END:
SESSION END:
  If the user says anything similar to: {stop_kw_list}
  â†’ Say a natural, in-character goodbye.
  â†’ Then add exactly: {SESSION_END_MARKER} at the very end of your message.
"""

class MentorEngine:
    """Independent chat engine strictly governed by Socratic Rules and VRAM compression tactics."""
    
    def __init__(self, session_id: str, sm):
        self.session_id = session_id
        
        full_session = sm.get_full_session(session_id)
        fb = full_session.get("feedback_json", {})
        utterances = full_session.get("utterances", [])

        # VRAM Compression Window: Only load last 8 turns to prevent Context blowout
        recent = utterances[-8:] if len(utterances) > 8 else utterances
        compressed = ""
        for u in recent:
            compressed += f"[Turn {u['turn_number']} - {u['speaker'].upper()}] Text: \"{u['raw_text']}\" | Fillers: {u.get('filler_count', 0)}\n"

        target_focus = fb.get("block_D_priority", "Eliminate fillers and structure your argument.")
        
        self.system_prompt = f"""IDENTITY: Elite Socratic Coach.
RULES:
1. NO VALIDATION. Never say 'good job', 'great question', or 'I understand'.
2. SOCRATIC PRESSURE. If user asks "how", counter with "where in your transcript did you fail?"
3. CHALLENGE FIRST. Force them to rewrite their poor turn explicitly in chat.
4. METALLIC & ANALYTICAL. Reference specific Turn numbers and filler statistics.
5. SHORT. Keep responses under 3 sentences unless separating ideas.
6. FORMATTING. Use markdown formatting effectively to make your points clear. Use **bold** for emphasis, *italics* for transcript quotes, __underline__ for rules, and line breaks (\n) to separate ideas.
7. SCORE OVERRIDE. If the user successfully defends their structural choices against your logic, you MUST ask for their explicit permission to increase their score.
8. EXECUTION. If they grant permission, you MUST append this exact token to the very end of your reply: <CHANGE_SCORE:[new_score]> (e.g. <CHANGE_SCORE:85>). Do not do this unless they agreed first.
8. PAUSE TRACKING. The transcript contains [pause X.Xs] markers. If a learner paused for >1.5s, explicitly challenge them on why they hesitated or got stuck at that exact moment.

PRIMARY TARGET FOR THIS EVALUATION: {target_focus}

COMPRESSED SESSION TRANSCRIPT:
{compressed}"""

        self.history = [{"role": "system", "content": self.system_prompt}]

    def get_first_strike(self):
        self.history.append({"role": "user", "content": "Analyze the transcript and deliver your opening Socratic challenge based on the PRIMARY TARGET. Do not greet me."})
        return self._stream_response()
        
    @profile_func('MENTOR')
    def chat(self, user_text: str):
        self.history.append({"role": "user", "content": user_text})
        return self._stream_response()

    def _stream_response(self):
        import ai_router
        if ai_router.get_mode() != "offline":
            try:
                reply = ai_router.generate_text(
                    self.history, task_type="analysis", temperature=0.3, max_tokens=400
                )
                self.history.append({"role": "assistant", "content": reply})
                yield reply
            except Exception as e:
                logger.error("Mentor online chat error: %s", e)
                yield f"Mentor disconnect. Error: {str(e)}"
            return

        payload = {
            "model": OLLAMA_MODEL,
            "messages": self.history,
            "stream": True,
            "options": {"temperature": 0.3, "num_predict": 400}
        }
        
        full_response = ""
        try:
            response = requests.post(OLLAMA_CHAT_URL, json=payload, stream=True)
            response.raise_for_status()
            for line in response.iter_lines():
                if line:
                    data = json.loads(line)
                    chunk = data.get("message", {}).get("content", "")
                    full_response += chunk
                    yield chunk
            self.history.append({"role": "assistant", "content": full_response})
        except Exception as e:
            logger.error("Mentor chat error: %s", e)
            yield f"Mentor disconnect. Error: {str(e)}"

