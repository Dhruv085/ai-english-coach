# AI English Coach — Complete File Summary, Online Mode & Launch Roadmap

> **Last Audited:** December 13, 2026  
> **Project Root:** `C:\Users\dhruv\Documents\AntiGravity\AI Coach(English)`  
> **Hardware Baseline:** Windows 11, NVIDIA RTX 3050 (4 GB VRAM), Python 3.12

---

## 1. Complete Summary of All Project Files

### A. Core Python Engines (The Backend Brain)
| File | Role | Plain-English Explanation |
|---|---|---|
| `config.py` | **Control Panel** | Single source of truth for all settings: file paths, Whisper STT, Ollama LLM (`llama3.2`), Kokoro TTS (`af_heart`, `1.15x`), Silero VAD (`512` samples / `32ms`), safe full-phrase `STOP_KEYWORDS`, filler word lists, and CEFR levels. |
| `main.py` | **Conductor** | Orchestrates the live conversation loop (`LISTEN` → `THINK` → `SPEAK` → `LOG`), detects stop intent via Levenshtein fuzzy matching (`0.80`), injects `[pause X.Xs]` markers, and runs post-session analysis in a background thread. |
| `stt_engine.py` | **Ears (Speech-to-Text)** | Captures 16 kHz microphone audio via `sounddevice`, uses **Silero VAD** on CPU to detect speech vs. silence, and transcribes with `faster-whisper` (`base.en`, `int8`) using an Indian-accent biasing prompt. Holds UI control flags (`AUTOSEND_ENABLED`, `MANUAL_SEND_TRIGGERED`, `SESSION_PAUSED`, `END_SESSION_TRIGGERED`). |
| `llm_engine.py` | **Brain & Socratic Mentor** | Contains two classes: `LLMEngine` (streams replies from Ollama into `stream2sentence` with a trailing-period fail-safe and injects `curriculum_goals`) and `MentorEngine` (reads the last 8 turns, challenges pauses/fillers, and can emit `<CHANGE_SCORE:XX>` to update the database score). |
| `tts_engine.py` | **Voice (Text-to-Speech)** | Uses **Kokoro 82M** on CPU with dual background worker threads (`_synthesis_worker` and `_playback_worker`) so sentences play smoothly as they are generated. Supports instant `interrupt()`. |
| `vram_manager.py` | **GPU Memory Guard** | Prevents Out-of-Memory crashes on 4 GB VRAM by coordinating `EMPTY`, `STT`, and `LLM` slots. Automatically disables cycling when STT runs on CPU. |
| `analyzer.py` | **Grader** | Computes pure-Python speech stats (WPM, pauses, cognitive vs. structural fillers) and calls Ollama for **CEFR (A1–C2)** feedback or **5-Block Impromptu Speaking** evaluation, using a multi-step JSON cleaner. |
| `fact_checker.py` | **Fact-Checker 2.0** | Filters out greetings/small talk (`BLACKLIST_PATTERNS`), detects known tech/book names and proper nouns, extracts 2–5 claims for user review, searches DuckDuckGo, and uses a 5-stage resilient JSON/AST parser to save 4-box verdict cards. |
| `session_manager.py` | **Record Keeper (SQLite)** | Only file that talks to SQLite (`sessions.db`). Manages `sessions`, `utterances`, and `curriculum_goals` tables. |
| `event_bus.py` | **Intercom** | In-memory pub/sub queue broadcasting live events (`state`, `transcript_user`, `transcript_ai`, `setup_progress`, `analysis_complete`, `factcheck_status`) to the browser. |
| `profiler.py` | **Stopwatch** | Provides `@profile_func` and `SpeedTracker` to measure execution time and print turn-by-turn latency tables in the console. |

### B. Web Server & Frontend UI
| File | Role | Plain-English Explanation |
|---|---|---|
| `web_app.py` | **Web Server (Flask)** | Serves the dashboard on `http://localhost:5000` and provides REST + SSE endpoints for sessions, live controls (`/api/pause`, `/api/end_session`, `/api/manual_send`), fact-checking, Socratic Mentor, curriculum goals, re-analysis, and session deletion (`/api/sessions/delete`, `/api/sessions/bulk_delete`). |
| `dashboard.py` | **Legacy Dashboard** | Earlier read-only Flask server (65 lines) superseded by `web_app.py`. |
| `templates/index.html` | **Web Page Structure** | Contains Dashboard view (score gauge, radar chart, session list, curriculum goals), Live Arena view (voice orb, scenario/impromptu setup, transcript, controls), Session Detail Modal (Analysis, Fact-Checking, Socratic Mentor), and Guide Modal (Overview & PREP+ guide). |
| `static/script.js` | **Browser Logic** | Draws canvas gauges, radar chart, and animated voice orb; manages SSE connection (`connectSSE()`); renders 5-Block vs. CEFR reports, fact-check cards, and Socratic Mentor chat. |
| `static/style.css` | **Visual Styling** | Dark-themed UI with glassmorphism, animations, and responsive `@media` breakpoints (`1100px`, `720px`, `680px`). |

### C. Scenarios (`scenarios/`)
| File | Difficulty | Persona & Focus |
|---|---|---|
| `scenarios/coffee_shop.json` | Beginner | *Alex* (barista at Brew & Co.) — polite requests, sizes, ordering. |
| `scenarios/hotel_checkin.json` | Beginner | *James* (front desk at The Grand Hotel) — reservations, amenities, check-in. |
| `scenarios/doctor_visit.json` | Intermediate | *Dr. Collins* (GP) — describing symptoms, duration, medical advice. |
| `scenarios/job_interview.json` | Intermediate | *Sarah* (tech hiring manager) — STAR structure, professional tone. |
| `scenarios/tech_debate.json` | Advanced | *Dr. Priya Mehta* (AI ethics researcher) — argumentation and counterarguments. |

### D. Launchers, Utilities & Scratch Files
| File(s) | Purpose |
|---|---|
| `Start_AI_Coach.bat`, `run_coach.bat`, `launch_coach.ps1` | One-click Windows launchers that start Ollama, launch `web_app.py` on port `5000`, and open Chrome. *(Note: `launch_coach.ps1` still contains hardcoded `C:\Users\dhruv\...` paths.)* |
| `requirements.txt` | Python package list (`faster-whisper`, `silero-vad`, `sounddevice`, `kokoro`, `stream2sentence`, `python-Levenshtein`, `Flask`, `pytest`). |
| `mic_test.py` | 10-second live microphone + Silero VAD diagnostic script. |
| `debug_db.py`, `dump_db.py` | Quick scripts to inspect recent sessions in `sessions.db`. |
| `login_helper.py`, `save_login.py` | Playwright scripts for saving Google NotebookLM login cookies (separate utility, not part of the voice loop). |
| `extract.py`, `test_*.py`, `tmp_*.py`, `dump*.txt`, `ollama_*.txt/json`, `pdf_output.txt` | One-off testing, PDF extraction, and debugging scratch files. |

### E. Documentation, Rules, Data & Logs
| File(s) | Purpose |
|---|---|
| `PROJECT_CASE_BIBLE.md` | Master v3.0 architecture bible, hardware math, algorithms, benchmarks, and GitHub roadmap. |
| `SYSTEM_MAP.md` | Quick-reference guide ("Where do I change X?") and dependency map *(last updated May 2026; newer Sept 2026 routes like `/api/sessions/bulk_delete` are not yet documented there)*. |
| `CHANGELOG.md` | Reverse-chronological log of changes up to v3.0.1 (May 2026). |
| `README.md`, `setup_guide.md`, `Guide/manual_start_guide.md` | Setup instructions and manual start guide. |
| `AGENT_RULES.md`, `.agents/rules/ai_coach_agentrules.md` | Rules for AI assistants (changelog tracking, `SYSTEM_MAP.md` lookup, documentation gate, transparency reports). |
| `implementation_plan.md`, `implementation_plan_v2.md`, `main_task.md` | Earlier v1/v2 planning documents. |
| `Inspiration/Traning Exercise/Impromptu Speaking.pdf` | Source PDF that inspired the 5-Block Impromptu Speaking mode. |
| `sessions.db`, `sessions-Dhruv.db` | SQLite databases containing personal session transcripts and scores. |
| `logs/` | Daily session logs (`session_2026-05-19.log` to `session_2026-10-13.log`). |
| `.gitignore` | Protects repo from committing cache/build artifacts. *(Verify `sessions*.db`, `logs/`, `tmp_*.py`, and `dump*.txt` are included before pushing to GitHub.)* |

---

## 2. Did We Implement an Online Mode?

**Short Answer: No — not yet.**  
Right now, the app is **100% Local / Offline** for voice and AI (aside from the optional DuckDuckGo web search inside `fact_checker.py`).

### What Was Planned (in `PROJECT_CASE_BIBLE.md`, Section 9)
You designed a **"BYOK" (Bring Your Own Key) Dual-Mode** toggle:
1. **Offline Mode (Local Ollama):** For users with NVIDIA GPUs who want complete privacy.
2. **Online Mode (Gemini 2.0 Flash BYOK):** Users paste their own free Google AI Studio API key in settings. This cuts AI response latency from ~25s (on CPU) down to ~0.8s, runs on any basic laptop/MacBook without a GPU, and costs you **$0** in server bills.

---

## 3. Launch Plans: GitHub vs. Google Play Store

### A. GitHub Open-Source Launch (Planned)
Planned in `PROJECT_CASE_BIBLE.md` (Section 9) and partially started in August 2026 (`README.md`, `.gitignore`):
1. **Sanitize the Repository:**
   - Ensure `.gitignore` blocks personal data and scratch files: `sessions.db`, `sessions-Dhruv.db`, `env/`, `logs/`, `dump*.txt`, `tmp_*.py`.
   - Replace hardcoded `C:\Users\dhruv\...` paths (such as in `launch_coach.ps1`) with relative paths.
2. **Add the BYOK Online/Offline Toggle:** So anyone cloning the repo on a Mac or non-GPU laptop can use it immediately.
3. **Sync Documentation:** Update `SYSTEM_MAP.md` and `CHANGELOG.md` to match the September 2026 codebase changes.

### B. Google Play Store Launch (Not Yet Planned)
In `implementation_plan.md` and `implementation_plan_v2.md`, a mobile app was explicitly marked **out of scope** for v1/v2, so there is no Android/Play Store build setup yet.

---

## 4. Making It Mobile-Friendly (Online Mode Roadmap)

### What Already Works on Mobile
- `static/style.css` already has responsive `@media` rules (`1100px`, `720px`, `680px`) that stack the dashboard cards, live arena, and guide grids into a single column on phone screens.

### What Must Change to Actually Run on a Phone
Right now, Python captures audio from **the PC's microphone** (`sounddevice` in `stt_engine.py`) and plays audio out of **the PC's speakers** (`tts_engine.py`). A phone browser cannot use the PC's hardware!

To make the app truly mobile-friendly in **Online Mode** (and ready for the Play Store):
1. **Move Audio to the Browser (Frontend):**
   - Capture the phone's microphone using the browser's **MediaRecorder / Web Audio API** (instead of `sounddevice` on the server) and send audio chunks to Flask, *or* use browser speech recognition.
   - Play AI voice responses in the phone's browser using HTML5 `<audio>` / Web Audio API (streaming synthesized audio bytes from the server or using a cloud TTS API).
2. **Switch AI Engines to Cloud APIs (Online Mode):**
   - **LLM:** Use **Gemini 2.0 Flash** (or Groq) via BYOK or a hosted backend.
   - **STT & TTS:** Use cloud/lightweight APIs (e.g., Groq Whisper / Deepgram for STT; Edge-TTS / Gemini / ElevenLabs for TTS) so a hosted server doesn't need heavy GPU/CPU resources per user.
3. **Package for Google Play Store:**
   - **Option 1 (Fastest): PWA + TWA (Trusted Web Activity)** — Add a `manifest.json` + service worker to make the Flask web app a Progressive Web App, host it online (HTTPS), and wrap it with **Bubblewrap** into an Android `.aab` for the Play Store.
   - **Option 2 (Native Wrapper): Capacitor** — Wrap the HTML/CSS/JS frontend in **Ionic Capacitor** to get native Android microphone permissions and publish directly to the Play Store.
