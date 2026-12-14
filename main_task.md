# Conversational English Coach — AI Role-Play Agent

## Phase 1: Deep Research
- [x] Research Speech-to-Text (STT) tools → **faster-whisper + Silero VAD**
- [x] Research Conversational LLM options → **Ollama + Qwen3 8B**
- [x] Research Text-to-Speech (TTS) tools → **Kokoro 82M**
- [x] Research Session Data Storage & Analysis → **SQLite + JSON**
- [x] Compile findings into research report
- [/] Present tool selection with justification for user approval

## Phase 2: Build the System (After Research Approval)
- [x] Project setup & directory structure
- [x] Implement scenario config system
- [x] Implement STT pipeline
- [x] Implement LLM conversation engine
- [x] Implement TTS pipeline
- [x] Implement session recording & data storage
- [x] Implement core conversation loop (Steps 1-5)
- [x] Implement session analysis (Step 6)
- [x] Implement feedback report (Step 7)
- [x] End-to-end testing (Alpha Prototype passed)

---

## 🚀 CRUCIAL UPDATE — Batch 1 Speed optimizations
- [x] **Latency Crisis Solved**: Swapped `Qwen3:4b` to `llama3.2` to eliminate 40-second `<think>` block delays.
- [x] **CPU STT Efficiency**: Downgraded Whisper fallback from `medium` to `base.en`, achieving 1.5s real-time transcription speeds.
- [x] **VAD Tuning**: Restored Silero voice cutoff strictly to `800ms` limiting aggressive user cutoff errors.

## Phase 3: Prototype Beta (The Polish Roadmap)
- [x] **Batch 2: Database & UI Dashboard** — Build a visual web/local interface to review SQL session feedback cleanly outside the terminal.
- [x] **Batch 3 (Detour): Advanced Exercises & Latency UX** — 
  - Implemented Impromptu Speaking module.
  - Built Dual-Model Post-Session Analysis Framework (`llama3.2` for chat, `llama3.1:8b`/`qwen3:4b` for deep assessment) with custom 404 fallback handling.
  - Implemented real-time zero-latency STT-TTS pipelining via nested background threads.
  - Introduced web-integrated DuckDuckGo deep fact-checker for analyzing truthfulness of user claims.
  - Redesigned UI Dashboard to parse and showcase rich CEFR feedback metrics (Grammar, Vocabulary, Justifications).
  - Designed manual "Send" state handling + 2-second VAD silence thresholds.
- [x] **Batch 4: The Human Touch (Conversational Back-channeling & Prompt Tuning)** 
  - Overhaul `llama3.2` system prompts to strictly ban robotic structure and academic phrasing.
  - Inject natural conversational markers ("Hmm", "Right", "I see") into the dialogue engine.
  - Implement strict verbosity caps forcing concise, context-aware responses rather than mini-essays.
- [x] **Batch 5: The Assessor & Curriculum Tracking (Memory & Progressive Overload)**
  - Retrofit `analyzer.py` to evaluate the transcript on a turn-by-turn microscopic level for actionable grammar points.
  - Create a new SQLite `curriculum_goals` tracking layer that persists a user's weaknesses across multiple days.
  - Establish a dynamic feedback-loop: In passing their new weaknesses to the AI Coach's system prompt prior to the *next* session, forcing the AI to actively test past failures.
- [ ] **Batch 6: Final Walkthrough & Release Documentation**
  - **Codebase Optimization & Cleanup:** Delete temporary test scripts (`tmp_*`), verify dependency lists in `requirements.txt`, and remove dead testing code.
  - **End-to-End Workflow Optimization:** Test the total flow from STT down to Web Dashboard parsing. Ensure AI models, TTS playback queues, and SSE stream states never overlap or freeze. 
  - **The Release "Manual":** Rewrite the main setup guides and READMEs to easily explain how to trigger VRAM-Cycling, how Factual Checking works, and how to utilize the Curriculum memory.
  - Finalize the milestone and bring the system to a clean v3.0 release state.
