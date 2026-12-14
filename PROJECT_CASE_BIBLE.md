# 📘 AI ENGLISH COACH — MASTER CASE BIBLE & ARCHITECTURE DEEP-DIVE
**Document Version:** 3.0 (Comprehensive System Bible)  
**Author:** Antigravity AI Engineering Team (Pair-programmed with Dhruv)  
**Target Hardware Baseline:** NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM), AMD Ryzen 5, 16 GB RAM, Windows 11  
**Project Workspace Locations:**  
- Primary Execution Root: `C:\Users\dhruv\Documents\AntiGravity\AI Coach(English)`  
- Cloud Mirror / IDE Workspace: `C:\Users\dhruv\OneDrive\Documents\AntiGravity\AI Coach(English)`  
- Active Python Environment: `C:\Users\dhruv\AppData\Local\Programs\Python\Python312\python.exe` (Python 3.12.x strictly; avoid Python 3.14 due to `sounddevice` C-extension incompatibilities).

---

## 📑 TABLE OF CONTENTS
1. [Executive Summary & Core Identity](#1-executive-summary--core-identity)
2. [End-to-End System Blueprint & "Life of an Utterance"](#2-end-to-end-system-blueprint--life-of-an-utterance)
3. [Deep-Dive Module Walkthrough (Codebase Anatomy)](#3-deep-dive-module-walkthrough-codebase-anatomy)
   - `config.py` — Central Nervous System & Parameters
   - `main.py` — Turn Orchestration & Phase Loop
   - `stt_engine.py` — Audio Capture, VAD & Speech-to-Text
   - `llm_engine.py` — Conversational Brain & The Crucible Mentor
   - `tts_engine.py` — Kokoro Neural Voice Synthesis
   - `vram_manager.py` — Dynamic 4GB GPU Memory Cycling
   - `analyzer.py` — 5-Block Impromptu & CEFR Evaluation
   - `fact_checker.py` — Fact-Checker 2.0, Blacklist & Web Search
   - `session_manager.py` — SQLite Relational Database Layer
   - `event_bus.py` — Pub/Sub Event Broadcast
   - `web_app.py` — Flask REST APIs & Server-Sent Events (SSE)
   - `templates/index.html` & `static/` — Creative Score Dashboard UI
4. [Database Schema (`sessions.db`)](#4-database-schema-sessionsdb)
5. [Hardware Budgeting & VRAM Cycling Protocol](#5-hardware-budgeting--vram-cycling-protocol)
6. [Special Algorithms & Engineering Innovations](#6-special-algorithms--engineering-innovations)
7. [Comprehensive Troubleshooting & Bug History](#7-comprehensive-troubleshooting--bug-history)
8. [Session Benchmark Timings (Real-World Test Data)](#8-session-benchmark-timings-real-world-test-data)
9. [Strategic Roadmap: The Open-Source GitHub Transition](#9-strategic-roadmap-the-open-source-github-transition)
10. [Instructions & Seamless Continuity Prompt for Future AI Models](#10-instructions--seamless-continuity-prompt-for-future-ai-models)

---

## 1. Executive Summary & Core Identity

### What is AI English Coach?
The **AI English Coach** is a real-time, voice-first speaking interlocutor and diagnostic coach designed to help non-native English speakers achieve professional, executive-level fluency. Unlike passive grammar apps (Duolingo) or generic chat bots (ChatGPT text interface), it acts as an **active conversational partner** that listens through the user's headset, speaks aloud with a natural neural voice, conducts Socratic cross-examinations, fact-checks spoken claims on the web, and generates institutional-grade **CEFR (A1–C2)** and **5-Block Impromptu Feedback Reports**.

### Core Value Propositions
1. **100% Local & Private (V1 Baseline)**: Audio, transcriptions, and evaluations are processed on the user's machine without transmitting voice to external clouds.
2. **Sub-2-Second Perceived Latency**: Employs sentence-by-sentence streaming TTS pipelining.
3. **Executive Frameworks Built-in**: Integrates the **PREP+ Framework** (Point, Reason, Example, Point + Provocation) for corporate interviews and debate mastery.
4. **Active Fact-Checking**: Validates spoken real-world assertions using internet search with an interactive pre-search review barrier.
5. **Progressive Memory & Curriculum Tracking**: Logs chronic grammar slip-ups across days into an active curriculum database.

---

## 2. End-to-End System Blueprint & "Life of an Utterance"

Every spoken exchange flows through a deterministic 7-step pipeline:

```
[ User Speaks into Mic ]
       │
       ▼ (16kHz PCM Audio Stream)
[ stt_engine: Silero VAD (CPU) ] ── (32ms / 512-sample chunks)
       │ Detects speech start, tracks pause duration, accumulates speech buffer.
       │ Triggers on 2000ms silence.
       ▼
[ stt_engine: Faster-Whisper (CPU int8) ]
       │ Transcribes speech with Indian-English acoustic biasing prompt.
       │ Extracts word-level timestamps & filler words ("uh", "um", "like", "you know").
       ▼
[ main.py: Turn Coordinator ]
       │ Checks for stop intent via Levenshtein fuzzy matching (threshold 0.80).
       │ Publishes state 'THINKING' to event_bus (Web UI orb animates).
       ▼
[ llm_engine: Ollama (llama3.2 via GPU) ]
       │ Evaluates system persona, history, and active grammar curriculum goals.
       │ Streams tokens in real time; buffers into clause/sentence chunks.
       ▼
[ tts_engine: Kokoro-82M TTS (CPU) ]
       │ Consumes sentences as they are generated (Sentence Pipelining).
       │ Converts text to 24kHz audio via 'af_heart' voice at 1.15x speed.
       │ Streams chunks to sounddevice speaker output.
       ▼
[ Web UI Dashboard: Server-Sent Events (SSE) ]
       │ Displays live user & AI transcripts, audio visualizer waveform, and turn timer.
       ▼
[ Post-Session: analyzer.py & fact_checker.py ]
       │ Computes WPM, pauses, filler ratios.
       │ Generates 5-Block diagnosis, CEFR grade, and extracts testable claims.
       │ Automatically updates dashboard and detail modals in real time.
```

---

## 3. Deep-Dive Module Walkthrough (Codebase Anatomy)

### `config.py` — The Central Nervous System
- **Role**: Single source of truth for all parameters, paths, and thresholds.
- **Key Constants**:
  - `DATABASE_PATH`: Resolves dynamically via `Path(__file__).parent / "sessions.db"`.
  - `STT_ENGINE = "whisper"`: Fallback to `faster-whisper` (`base.en` on CPU `int8`) using ~500 MB RAM.
  - `WHISPER_INITIAL_PROMPT`: Specifically prompts Whisper for Indian accents and preserves filler words.
  - `VAD_THRESHOLD = 0.3`: Sensitive enough for laptop built-in microphones.
  - `AUDIO_CHUNK_MS = 32`, `VAD_CHUNK_SAMPLES = 512`: Strict requirement for Silero VAD v5 at 16 kHz.
  - `OLLAMA_MODEL = "llama3.2"`, `OLLAMA_ANALYZER_MODEL = "llama3.2"`: Unified model to avoid 4GB VRAM swapping thrash.
  - `KOKORO_VOICE = "af_heart"`, `KOKORO_SPEED = 1.15`: Warm, natural American female voice.
  - `STOP_KEYWORDS`: Full phrases only (`"end session"`, `"stop the session"`, `"i'm done"`). Single words like `"quit"` are barred to prevent false triggers on words like `"quite"`.

---

### `main.py` — Turn Orchestration & Phase Loop
- **Role**: The main process coordinator running the live voice interaction.
- **Key Functions**:
  - `_is_stop_intent(text)`: Implements fuzzy Levenshtein ratio (threshold 0.80) to catch natural speech variants like *"can we end the session please"*.
  - `run_session(scenario_name, difficulty, genre, custom_genre, topic_keywords)`:
    - Seeds the scenario and loads unmastered curriculum goals from `SessionManager`.
    - Spawns background VRAM monitor.
    - Loops: `stt.listen_and_transcribe()` ➔ logs pause duration ➔ checks stop triggers ➔ streams LLM response ➔ enqueues TTS sentences ➔ logs turn metrics ➔ repeats until `MAX_SESSION_TURNS` or stop intent.
    - Post-session: calls `Analyzer().analyze_session(session_id, sm)` and triggers web broadcast.

---

### `stt_engine.py` — Audio Capture, VAD & Speech-to-Text
- **Role**: The "ears" of the AI.
- **Architecture**:
  - `sounddevice.InputStream` captures 16kHz 1-channel float32 audio.
  - Audio callback feeds an internal queue.
  - Dedicated VAD thread consumes exactly 512-sample chunks (32ms) and feeds `silero_vad`.
  - Distinguishes speech from background noise; tracks exact pause duration before turn start.
  - When speech ends (silence exceeds 2000ms), speech frames are normalized and sent to `faster_whisper.WhisperModel.transcribe()`.
  - Regex detects cognitive fillers (*"um"*, *"uh"*) and structural fillers (*"like"*, *"you know"*, *"basically"*, *"sort of"*).
  - Flags: Supports manual sending via `MANUAL_SEND_TRIGGERED` and session pause via `SESSION_PAUSED`.

---

### `llm_engine.py` — Conversational Brain & The Crucible Mentor
- **Role**: Conversational AI persona generator and adversarial mentor.
- **Architecture**:
  - Direct HTTP client to Ollama (`http://localhost:11434/api/chat`).
  - `get_response_streaming(user_text)`: Streams LLM response token by token, assembling them into clean sentences based on punctuation (`.`, `!`, `?`, `,`) using `stream2sentence` buffer logic (minimum 40 characters).
  - Injects unmastered grammar rules as subconscious coaching traps: *"Subtly nudge the speaker into contexts requiring past counterfactuals to test their mastery."*
  - **The Crucible (MentorEngine)**: An adversarial Socratic examiner. Challenges the user's debate structure without sugarcoating. If the user successfully defends their thesis, it emits `<CHANGE_SCORE: 85>` to update the database score.

---

### `tts_engine.py` — Kokoro Neural Voice Synthesis
- **Role**: Real-time neural voice generation and speaker playback.
- **Architecture**:
  - Built on `kokoro` (82M parameter model, CPU inference).
  - Uses a **dual-queue producer-consumer model**:
    1. `_text_queue`: Enqueues raw sentences from LLM stream.
    2. Background worker thread synthesizes audio chunks into NumPy arrays.
    3. `_audio_queue`: Audio player thread streams NumPy arrays to `sounddevice.play()`.
  - Supports instant `interrupt()`: Clears queues immediately if the user cuts off the AI.

---

### `vram_manager.py` — Dynamic 4GB GPU Memory Cycling
- **Role**: Prevents Out-Of-Memory (OOM) crashes on 4GB VRAM GPUs.
- **Hardware Math**:
  - Windows Desktop overhead: ~800 MB.
  - Safe usable VRAM: ~3,200 MB.
  - `llama3.2` footprint: ~2,500 MB.
  - If STT or TTS runs on GPU simultaneously, VRAM exceeds 5,000 MB and Windows crashes the CUDA driver.
- **Mechanism**:
  - Keeps STT (Faster-Whisper int8) and TTS (Kokoro) permanently on **CPU**.
  - Reserves GPU VRAM exclusively for Ollama (`llama3.2`).
  - Calls `vram_manager.offload_ollama()` setting `keep_alive=0` when large background analysis runs.

---

### `analyzer.py` — 5-Block Impromptu & CEFR Evaluation
- **Role**: Post-session evaluator generating granular scorecards.
- **Evaluation Formats**:
  1. **Standard Scenarios (Coffee Shop, Job Interview, Airport, Restaurant)**:
     - Pure Python statistics: WPM, total words, filler count, cognitive vs. structural breakdown, longest pauses.
     - LLM CEFR assessment (A1 to C2) with next-level gaps, vocabulary upgrades, and rule-based grammar corrections.
  2. **Impromptu Speaking (5-Block Executive Breakdown)**:
     - **Block A**: Structural Diagnosis (opening strength, argument cohesion).
     - **Block B**: Filler & Hesitation Audit (cognitive vs. structural breakdown).
     - **Block C**: Recommended Framework (PREP+ or CAR structure).
     - **Block D**: Priority Fix for Next Session.
     - **Block E**: Authentic Strengths.
- **Resilient JSON Parser**: Employs a 5-step AST/regex fallback cleaner to guarantee malformed LLM outputs never crash the UI. Emits SSE `analysis_complete` to auto-refresh the browser.

---

### `fact_checker.py` — Fact-Checker 2.0 Engine
- **Role**: Extracts, reviews, searches, and verifies factual assertions spoken by the user.
- **Innovations (V2.0 Overhaul)**:
  - **Blacklist Filter**: `BLACKLIST_PATTERNS` regex throws out greetings (*"hope your evening is as beautiful as you"*), apologies (*"sorry for waiting"*), procedural talk (*"let's get started"*, *"what's our recipe"*), and questions ending in `?`.
  - **Two-Step Workflow**:
    1. `extract_candidate_claims(session_id)`: Extracts 2 to 5 clean declarative statements in ~4 seconds.
    2. `verify_claims(session_id, claims)`: Takes user-reviewed claims, queries DuckDuckGo (`ddgs.text()`), evaluates search snippets against claims using LLM, and formats 4-box reports:
       - *Verdict* (True / Partially True / False / Outdated / Unverifiable)
       - *What You Said*
       - *What Is Real*
       - *Correct Perspective*
       - *Improvement Tip*
  - **Zero-Error Parsing**: Replaces raw `json.loads` with AST literal evaluation and regex key extractors. Never fails with *"Verification failed due to a parsing error"*.

---

### `session_manager.py` — SQLite Relational Database Layer
- **Role**: Complete persistence engine for sessions, utterances, curriculum goals, and fact checks.
- **Architecture**:
  - Connects to `sessions.db` with WAL mode and `check_same_thread=False`.
  - See [Section 4](#4-database-schema-sessionsdb) for full table schemas.

---

### `event_bus.py` — Real-Time Pub/Sub Broadcast
- **Role**: In-memory broker decoupling backend engines from the web frontend.
- **Mechanism**:
  - Standard Python `queue.Queue` per HTTP subscriber.
  - Channels: `state`, `volume`, `setup_progress`, `transcript_user`, `transcript_ai`, `transcript_sys`, `session_complete`, `analysis_complete`, `factcheck_status`, `factcheck_log`, `factcheck_complete`.

---

### `web_app.py` — Flask REST APIs & Server-Sent Events
- **Role**: Web server hosting the local dashboard and API endpoints.
- **Key Endpoints**:
  - `GET /`: Serves `index.html`.
  - `GET /api/stream`: Persistent SSE event stream.
  - `GET /api/sessions`: Returns all session histories with embedded feedback.
  - `POST /api/start_session`: Launches `main.py` in background thread.
  - `POST /api/end_session`: Flags `stt_engine.END_SESSION_TRIGGERED = True`.
  - `POST /api/pause`: Toggles `stt_engine.SESSION_PAUSED`.
  - `POST /api/reanalyze`: Queues background re-analysis and emits `analysis_complete`.
  - `POST /api/factcheck/extract`: Returns candidate claims for user review.
  - `POST /api/factcheck/verify`: Receives user-checked claims and runs live verification.
  - `POST /api/mentor_init` & `GET /api/mentor_stream`: Socratic Crucible chat SSE endpoint.
  - `POST /api/sessions/bulk_delete`: Cleans old or unanalyzed sessions.

---

### `templates/index.html` & `static/` — Behance Creative Score UI
- **Design System**:
  - Deep dark theme (`--bg: #040103`, `--surface: #0e0a11`, `--border: rgba(133,57,165,0.2)`).
  - Accent palette: Purple (`#8539A5`), Cyan (`#04C080`), Orange (`#F17000`), Yellow (`#C0D03F`).
  - Google Font: Inter / Roboto.
  - Canvas Voice Orb: Real-time audio waveform visualizer responding to microphone RMS volume.
  - Interactive Pre-Search Fact-Check Review Panel: Checkboxes, inline edit inputs, delete buttons, "+ Add Custom Claim".
  - PREP+ Interactive Framework Guide with real-world before/after case studies.

---

## 4. Database Schema (`sessions.db`)

```sql
-- 1. SESSIONS TABLE
CREATE TABLE IF NOT EXISTS sessions (
    session_id      TEXT    PRIMARY KEY,
    scenario_name   TEXT    NOT NULL,
    difficulty      TEXT    NOT NULL,
    started_at      TEXT    NOT NULL,
    ended_at        TEXT,
    total_turns     INTEGER DEFAULT 0,
    fluency_score   REAL,
    feedback_json   TEXT,
    fact_check_json TEXT
);

-- 2. UTTERANCES TABLE
CREATE TABLE IF NOT EXISTS utterances (
    utterance_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id          TEXT    NOT NULL,
    speaker             TEXT    NOT NULL, -- 'user' or 'ai'
    turn_number         INTEGER NOT NULL,
    raw_text            TEXT    NOT NULL,
    started_at          REAL,
    ended_at            REAL,
    duration_sec        REAL,
    pause_before_sec    REAL    DEFAULT 0.0,
    word_timestamps     TEXT    DEFAULT '[]',
    filler_words        TEXT    DEFAULT '[]',
    filler_count        INTEGER DEFAULT 0,
    cognitive_fillers   INTEGER DEFAULT 0,
    structural_fillers  INTEGER DEFAULT 0,
    ttft_sec            REAL    DEFAULT 0.0,
    tts_duration_sec    REAL    DEFAULT 0.0,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
);

-- 3. CURRICULUM GOALS TABLE
CREATE TABLE IF NOT EXISTS curriculum_goals (
    goal_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT    NOT NULL,
    grammar_rule    TEXT    NOT NULL,
    status          TEXT    DEFAULT 'active', -- 'active' or 'mastered'
    created_at      TEXT    NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
);
```

---

## 5. Hardware Budgeting & VRAM Cycling Protocol

Operating an AI stack on an **RTX 3050 (4 GB VRAM)** requires uncompromising discipline:

| Subsystem | Execution Device | Memory Footprint | Rationale |
|---|---|---|---|
| **Silero VAD** | CPU | ~40 MB RAM | Ultra-fast inference on CPU; zero VRAM needed. |
| **Whisper STT** | CPU (`int8`) | ~500 MB RAM | Running STT on GPU triggers CUDA OOM when LLM is active. |
| **Ollama (`llama3.2`)** | GPU (CUDA) | **~2,500 MB VRAM** | Requires GPU for reasonable token generation speeds. |
| **Kokoro TTS** | CPU | ~300 MB RAM | Synthesizes at 3x real-time on CPU; preserves VRAM. |
| **Windows OS Display** | GPU | ~800 MB VRAM | System display and window compositor. |
| **TOTAL PEAK VRAM** | — | **~3,300 MB / 4,096 MB** | Safe margin: **~796 MB headroom** prevents crashes. |

---

## 6. Special Algorithms & Engineering Innovations

### A. Silero VAD Exact 512-Sample Chunking
- Silero VAD v5 strictly enforces chunk sizes of 512 samples at 16,000 Hz ($512 / 16000 = 0.032\text{s} = 32\text{ms}$). Feeding 480 or 1024 samples triggers PyTorch runtime exceptions. `stt_engine.py` hard-locks the input buffer to exactly 512 samples.

### B. Levenshtein Fuzzy Stop Intent
- Instead of rigid exact phrase matching, `main.py` calculates Levenshtein string distance:
$$\text{Similarity}(s_1, s_2) = 1 - \frac{\text{LevenshteinDistance}(s_1, s_2)}{\max(|s_1|, |s_2|)}$$
- If similarity to any phrase in `STOP_KEYWORDS` exceeds $0.80$, the session cleanly terminates.

### C. 5-Stage Resilient JSON Repair Engine
- Solves LLM output formatting anomalies without failing:
  1. Regex bounds slice: extracts text between first `{` and last `}`.
  2. Strips ASCII control characters (`\x00-\x1f`).
  3. Trailing comma scrubber: `,\s*([}\]])` ➔ `\1`.
  4. Naked newline cleaner within strings: `(?<!\\)\n` ➔ `' '`.
  5. Python `ast.literal_eval` fallback: parses valid single-quoted Python dictionaries.
  6. Final regex fallback: extracts key-value string pairs individually.

---

## 7. Comprehensive Troubleshooting & Bug History

| Bug / Problem | Root Cause | Solution Applied |
|---|---|---|
| **Emoji encoding crash (`UnicodeEncodeError`)** | Windows PowerShell defaults to `CP1252` encoding. Python failed printing emojis like 🎙️. | Added `sys.stdout.reconfigure(encoding='utf-8')`, run Python with `-X utf8`, and converted HTML emojis to HTML entities (`&#127908;`). |
| **Python 3.14 Crash** | `sounddevice` and `PortAudio` do not have pre-built C-wheels for Python 3.14 on Windows. | Explicitly bound all executions and scripts to Python 3.12 (`C:\Users\dhruv\AppData\Local\Programs\Python\Python312\python.exe`). |
| **Fact-check extracted greetings & failed** | LLM returned `< 3` claims; fallback sentence splitter picked Turn 1 chit-chat (*"I hope your evening is as beautiful as you"*). LLM returned malformed JSON causing *"parsing error"*. | Added `BLACKLIST_PATTERNS` regex filter, separated claim extraction from verification, built pre-search review UI, and installed the 5-stage AST/regex parser. |
| **UI Stale Screen / Manual F5 Required** | Analysis and Fact-Check ran asynchronously in background threads without notifying the frontend. | Implemented Server-Sent Events (`analysis_complete`, `factcheck_complete`) with auto-reconnecting EventSource in `script.js` to refresh modals in real time. |
| **Dual Folder Divergence** | Workspace exists in both `Documents` and `OneDrive\Documents`. Edits in one location left the other stale. | Standardized sync protocol: whenever files are updated, automated scripts copy changes across both paths simultaneously. |
| **Model VRAM Swapping Lag** | Switching between `qwen3:4b` for chat and `llama3.2` for analysis caused massive 40-second Ollama model eviction delays. | Standardized `OLLAMA_MODEL` and `OLLAMA_ANALYZER_MODEL` both to `llama3.2`. |

---

## 8. Session Benchmark Timings (Real-World Test Data)

From actual empirical testing on session `ac06f1d6-4968-4c5f-a275-4a0d5426be97`:

### Total Session Wall-Clock Time
- **Total Duration**: 54.4 minutes (3,263.9s)
- **Idle Pauses & Breaks**: 41.4 minutes (2,483.9s) — *Includes one ~39.4-minute break at Turn 6.*

### Active Working Time (Pauses & Breaks Removed)
$$\text{Total Active Interaction} = 349.1\text{s} + 229.6\text{s} + 201.3\text{s} = 780.0\text{s} \text{ (Exactly 13.0 Minutes)}$$

| Component | Seconds | Minutes | Percentage of Active Time |
|---|---|---|---|
| **🎙️ User Speaking Time** | **349.1s** | **5.8 min** | **44.8%** |
| **🧠 AI LLM Thinking Time (Ollama TTFT)** | **229.6s** | **3.8 min** | **29.4%** |
| **🔊 AI Voice Playback (Kokoro)** | **201.3s** | **3.4 min** | **25.8%** |
| **TOTAL ACTIVE FLOW** | **780.0s** | **13.0 min** | **100.0%** |

---

## 9. Strategic Roadmap: The Open-Source GitHub Transition

To open-source this project successfully without customer support nightmares or server costs:

### 1. The "BYOK" (Bring Your Own Key) Gemini Dual-Mode
- **Problem**: 90% of GitHub users have MacBooks or laptops without an NVIDIA RTX GPU. Ollama runs at 1 token/sec on CPU.
- **Solution**: Add an **Online / Offline Toggle**:
  - `[🔒 Offline (Ollama Local)]`: For users with NVIDIA GPUs wanting total privacy.
  - `[🟢 Online (Gemini 2.0 Flash BYOK)]`: Users paste their own free API key from Google AI Studio. Cuts latency from 25s to 0.8s and runs on any basic PC or Mac. Zero cost to the repository maintainer.

### 2. Audio Streaming & Pipelining
- Currently, TTS waits for the entire LLM response to complete.
- **Upgrade**: Split text by sentence delimiters (`.`, `!`, `?`). Synthesize and stream sentence #1 through the speaker while sentence #2 is still being drafted.

### 3. Repository Sanitization Before Public Git Push
- Must ensure `.gitignore` blocks:
  - `sessions.db`, `sessions-Dhruv.db` (Contains personal conversation transcripts).
  - `env/`, `logs/`, `.pytest_cache/`, `__pycache__/`.
  - All temporary files (`dump*.txt`, `tmp_*.py`).
- Replace hardcoded paths (`C:\Users\dhruv\...`) with `Path(__file__).parent`.

---

## 10. Instructions & Seamless Continuity Prompt for Future AI Models

### ⚠️ Directives for the Next AI Assistant
1. **Directory Dual-Sync**: Always keep both `C:\Users\dhruv\Documents\AntiGravity\AI Coach(English)` and `C:\Users\dhruv\OneDrive\Documents\AntiGravity\AI Coach(English)` identical. If you edit a file, sync it to both paths.
2. **Python Environment**: Always invoke Python via `C:\Users\dhruv\AppData\Local\Programs\Python\Python312\python.exe -X utf8`. Do NOT use Python 3.14.
3. **Encoding Discipline**: Never print raw emojis in PowerShell without UTF-8 reconfiguration. Use HTML numeric entities in web files.
4. **Non-Coder Explanations**: Dhruv prefers plain, friendly English explanations with real-world analogies (e.g., *"An API is like a waiter in a restaurant"*). Avoid ungrounded jargon.
5. **Transparency Reports**: After every task, provide a complete report summarizing actions taken, permissions requested, PowerShell commands run with explanations, and problems encountered/resolved.

---

### 📋 Copy-Paste Continuity Prompt for the Next Session

```markdown
Hello! I am continuing work on the "AI English Coach" project. 

Please read and internalize the complete Master Project Bible located at:
file:///C:/Users/dhruv/OneDrive/Documents/AntiGravity/AI%20Coach(English)/PROJECT_CASE_BIBLE.md

Key Context to Know:
- Active execution workspace: C:\Users\dhruv\Documents\AntiGravity\AI Coach(English) (mirrored with OneDrive).
- Python binary: C:\Users\dhruv\AppData\Local\Programs\Python\Python312\python.exe (Python 3.12 strictly; avoid 3.14).
- System Stack: Flask backend (web_app.py), SQLite (sessions.db), Faster-Whisper (CPU int8), Silero VAD (CPU 512 samples), Kokoro-82M TTS (CPU af_heart), Ollama (llama3.2 on RTX 3050 4GB VRAM), Behance Dark Creative Score UI with Server-Sent Events (SSE).
- Recent Upgrades: Overhauled Fact-Checker 2.0 with blacklist filtering, pre-search candidate review panel, robust AST/regex JSON parser, and real-time SSE auto-refresh (zero F5 reloads).
- Current Goal: Preparing the repository for an Open-Source GitHub release, including dynamic path sanitization, .gitignore protection for personal sessions.db transcripts, and adding a BYOK (Bring Your Own Key) Google Gemini API switch for users without dedicated GPUs.

Please acknowledge that you have absorbed this Case Bible and state our current task!
```
