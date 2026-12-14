# AI English Coach — Change Log
### All changes to this project, in reverse chronological order

## [2026-12-14] — 4-Mode AI Router (Hybrid, Gemini, Groq, Offline)

**Version:** v3.1.0
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `ai_router.py`, `.env.example`, `config.py`, `llm_engine.py`, `analyzer.py`, `fact_checker.py`, `web_app.py`, `CHANGELOG.md`

### NEW — 4-Mode AI Brain (`hybrid`, `gemini`, `groq`, `offline`)
**Description:** Added a unified AI router (`ai_router.py`) supporting 4 modes:
1. `hybrid` (default): Uses **Groq** for fast live voice chat (falls back to **Gemini**), and **Gemini Flash** for heavy 5-Block analysis, fact-checking, and Socratic Mentor.
2. `gemini`: Uses **Google Gemini Flash** for all AI tasks.
3. `groq`: Uses **Groq** for all AI tasks (with Gemini fallback).
4. `offline`: Uses **local Ollama (`llama3.2`)** on PC only.
**Technical Details:**
- Added lightweight `.env` loader and `AI_MODE`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `GEMINI_MODEL`, `GROQ_MODEL` constants in `config.py`.
- Wired `ai_router.generate_text()` into `LLMEngine`, `MentorEngine`, `Analyzer`, and `FactChecker`.
- Added `/api/ai_mode` (GET/POST) endpoint in `web_app.py` to switch modes or pass BYOK keys at runtime.

---

## [2026-12-14] — Phase 1 GitHub Sanitization (Portable Launcher Paths)

**Version:** v3.0.2
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `launch_coach.ps1`, `LAUNCH_RESEARCH_PLAN.md`, `CHANGELOG.md`

### CLEANUP — Removed Hardcoded User Paths in `launch_coach.ps1`
**Problem:** `launch_coach.ps1` contained hardcoded `C:\Users\dhruv\...` paths for Python and the project directory, which would fail for anyone cloning the repo from GitHub.
**Fix:** Updated `launch_coach.ps1` to use `$PSScriptRoot` (relative to the script's own folder) and auto-detect `env\Scripts\python.exe` with a fallback to `python`.
**How to Undo:** Restore the hardcoded `C:\Users\dhruv\...` paths in `launch_coach.ps1`.

---

## [2026-05-20] — Fixed TTS 1-Minute Hang (stream2sentence configuration)

**Version:** v3.0.1
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `llm_engine.py`, `SYSTEM_MAP.md`, `CHANGELOG.md`

### FIX — stream2sentence API Parameter Update & TTS Hanging
**Problem:** The AI speech abruptly hung for almost 1 minute during a complex sentence ("It highlights the importance of having a moral compass...").
**Root Cause:** `stream2sentence` was not fed the `STREAM2SENTENCE_MIN_CHARS` configuration constraint. Without this, it occasionally split complex mid-sentence clauses (like "and a"). Since Kokoro CPU requires terminal punctuation to quickly and accurately chunk synthesis, passing an unfinished text block with no punctuation caused the synthesis queue to freeze for a minute.
**Fix:** 
1. Re-added `minimum_sentence_length` and `minimum_first_fragment_length` to `generate_sentences` using the `config.py` constants.
2. Enabled `quick_yield_single_sentence_fragment=True` for faster initial latency.
3. Added a fail-safe in `llm_engine.py` that intercepts generated fragments and injects a trailing period `.` if no natural punctuation exists, ensuring Kokoro never chokes on dangling phrases.
**How to Undo:** Revert the loop inside `llm_engine.py` `get_response_streaming()` back to the empty `generate_sentences(token_generator())` call.

---

### [2026-04-04] — Batch 3: Socratic Evaluation, Factual Checker Overhaul & UI Fixes (v3.0.0)

---

### NEW — Live Session "Pause" and "End Session" Hardware Bridge
**Description:** Built out explicit, user-friendly live coaching controls inside the web dashboard to pause the listening engine or completely stop the session securely without breaking multithreading constraints.
**Technical Details:** 
- Added dynamic Pause/Play circular SVG button to `index.html`. 
- Hooked up JS handlers for tracking state and applying CSS overrides to freeze the central web orb animation instantly upon pausing.
- Added `/api/pause` and `/api/end_session` routes in the Flask layer.
- Thread-safely bypassed the heavy STT models entirely when `stt_engine.SESSION_PAUSED` is active, keeping microphone chunks out of memory indefinitely while simulating a 0 volume frame natively to the front-end SSE bus so the UI freezes organically. Wait loops in `main.py` explicitly detect `stt_engine.END_SESSION_TRIGGERED` and break down gracefully.
**Files Modified:** `index.html`, `script.js`, `stt_engine.py`, `web_app.py`, `main.py`

---
**Problem:** Fact Check modal was stuck displaying "No claims could be extracted" even when terminal logged "All claims verified" and saved them to SQLite.
**Root Cause:** The database returned the `fact_check_json` safely as a string. However, JavaScript evaluated `!data.results` before properly parsing the string into an Object. Since a `string` doesn't have a `.results` property, the UI crashed into the fallback "empty text" screen.
**Fix:** Added an aggressive `typeof data === 'string'` check in `renderFactCheckResults` that intercepts and unpacks double-stringified objects with `JSON.parse` before validation.
**How to Undo:** Remove the `typeof` check in `renderFactCheckResults` inside `script.js`.

---

### FIX — Multi-threading "Click Spam" Collision on Fact Checker
**Problem:** Terminal logged interwoven output like `[VERDICT] Claim 3: Falseled for claim 1: Expecting ',' delimiter`.
**Root Cause:** The "Initiate Deep Fact-Check" button could be clicked multiple times since it was asynchronous. This spawned parallel daemon threads running overlapping fact checks that blasted the SSE connection and corrupted the output event string.
**Fix:** Disabled the `fc-setup` interface instantly upon initialization and forced a hard block by clearing `fc-log-box`.

---

### FIX — `fact_checker` Web Indexing Hangs & "Not mentioned in transcript" Hallucination
**Problem:** The fact checker hung instantly for 5+ minutes trying to web-verify every capitalized word in the transcript. Furthermore, the LLM returned fake outputs like `["Anthropic is not mentioned in the transcript"]` instead of claims.
**Root Cause 1:** The `ddgs.text()` check inside `_find_unknown_possible_names` was waiting up to 6 times over the single HTTP block.
**Root Cause 2:** The LLM's `extract_prompt` examples literally featured the word "Anthropic" which triggered literal hallucinations.
**Fix:** Replaced the name finder with a network-free RegEx fast scan. Changed the LLM examples to generic phrases, added a rigid negative instruction `NEVER output sentences like "X is not mentioned"`, and added a Python sanitation loop dropping matching string variants before verification.

---

### FIX — `OLLAMA_URL` NameError in MentorEngine
**Problem:** Clicking "Initiate Interrogation" crashed with `NameError: name 'OLLAMA_URL' is not defined`.
**Root Cause:** `llm_engine.py → MentorEngine._stream_response()` used a non-existent variable `OLLAMA_URL`. The correct constant imported from `config.py` is `OLLAMA_CHAT_URL`.
**Fix:** Replaced `OLLAMA_URL` with `OLLAMA_CHAT_URL` in `_stream_response()`.
**How to Undo:** In `llm_engine.py`, change `OLLAMA_CHAT_URL` back to `OLLAMA_URL` (but do NOT — it will crash again).

---

### FIX — 5-Block Analysis Not Showing In Modal
**Problem:** Sessions analyzed with the new 5-block schema were not displaying the blocks in the UI — only the old CEFR generic layout appeared.
**Root Cause:** The `openModal()` in `script.js` was only checking for old keys (`strengths`, `cefr_level`). It had no knowledge of `block_A_diagnosis` etc.
**Fix 1:** Added conditional rendering in `script.js` — if `fb.block_A_diagnosis` exists, render 5-Block layout. If not + scenario is `impromptu_speaking`, show "Analysis Pending" panel with a Reanalyze button.
**Fix 2:** Added `/api/reanalyze` POST endpoint in `web_app.py` that re-runs `Analyzer().analyze_session()` in a background thread.
**How to Undo:** Revert `script.js` `mview-report` section to show only `strengths/improvement_tips` keys.

---

### FIX — Missing `@app.route` Decorator on `get_goals()`
**Problem:** `/api/goals` was returning 404 silently. Curriculum goals panel never loaded.
**Root Cause:** When inserting `/api/reanalyze` route above `get_goals()`, the `@app.route('/api/goals')` decorator was accidentally orphaned (separated from its function definition).
**Fix:** Ensured `@app.route('/api/goals', methods=['GET'])` is on the line directly above `def get_goals():`.
**Lesson:** Always verify decorator is immediately above its function after route insertions in `web_app.py`.

---

### FIX — JSON Parse Error in Analyzer (Fallback Error Showing In Modal)
**Problem:** Analysis tab showed "Session parsing failed. Analysis error. Expecting ',' delimiter: line 8 column 123" — fallback placeholder data was stored in DB.
**Root Cause:** The LLM occasionally returns JSON with unescaped commas inside string values, truncation, or invisible control characters. `json.loads()` crashed on first attempt.
**Fix:** Added 4-step JSON cleaner in `analyzer.py._llm_evaluate()`:
  1. Extract `{...}` block only (strips LLM narrative prefix/suffix)
  2. Remove invisible control chars `\x00–\x1f`
  3. Attempt `json.loads()` as-is
  4. If fails: replace raw newlines with spaces, retry
**Also:** Added fallback-error detection in JS — if `verdict_line` contains "parsing failed", shows orange error panel with Reanalyze button instead of displaying error data as if it's real analysis.

---

### FEATURE — Tab Color Overhaul (Modal Tabs)
**Problem:** All 3 modal tabs (Analysis, Factual Checking, Socratic Mentor) looked identical — no visual distinction between active and inactive.
**Fix:** Rewrote `switchModalTab()` in `script.js`:
  - Inactive tabs → silver text `#7a7085`, transparent background
  - Active tab → purple glow `rgba(133,57,165,0.25)` bg, `#a855cc` text, purple border
**Files:** `static/script.js`

---

### FEATURE — Factual Checker Full Overhaul
**Problem:** Old fact checker only found "objective facts", bailed if nothing found, showed a single verdict line with no depth.
**Features Added:**
  1. **Known-name priority list** — 30+ tech/AI names auto-detected (ChatGPT, NotebookLM, Claude, Ollama, etc.)
  2. **Unknown word detection** — scans for capitalised unusual words, web-searches each to confirm if it's a real product/name
  3. **Guaranteed 3–5 takes** — triple-layered guarantee: LLM extraction → punctuation fallback → hard minimum enforcement
  4. **4-section report per claim:**
     - 🟣 "What You Said" — restates the speaker's claim
     - 🟢 "What Is Real" — web-sourced evidence
     - ⬜ "Correct Perspective" — what they should believe
     - 🟠 "Improvement Tip" — one actionable knowledge improvement
  5. **Redesigned result cards** in `script.js → renderFactCheckResults()`
**Files:** `fact_checker.py` (full rewrite), `static/script.js`

---

### DOCS — SYSTEM_MAP.md Full Rewrite (v3.0)
- Added all Batch 3 routes, classes, and data flows
- Added **Known Errors & Solutions** table (7 documented bugs + fixes)
- Added OLLAMA URL constants warning block
- Added MentorEngine context compression details
- Added `active_mentors` dict documentation
- Added Agent Rules section for PowerShell gotchas
**File:** `SYSTEM_MAP.md`

---

### DOCS — Agent Rules Updated
**New Rules Added:**
- Rule 6: Always grep SYSTEM_MAP before editing, read neighbouring context
- Rule 7: Never update docs until user confirms task is working (Documentation Gate)
**Note:** Rule 8 (read ±10 lines before editing) was added then removed per user request.
**File:** `.agents/rules/ai_coach_agentrules.md`

---

### DOCS — devbook.md Updated to v3.0.0
- Added Batch 3 section: Context Compressor, Socratic Mentor, Background Analyzer, Topic Engine
- Updated version tag from v2.2.0 → v3.0.0
**File:** `Guide/devbook.md`

---

## [2026-04-02] — Prompt Verbosity Tweak (3-4 Sentences)


**Version:** v2.4.1
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `llm_engine.py`
**Feature Categorization:** Conversational Dynamics / Prompt Tuning

**Reason:**
The previous extreme restriction of 1-2 sentences was slightly too short. While it stopped the "mini-essay" problem, it starved the user of enough phrasing context to naturally learn and pick up the flow of the conversation.

**What Changed:**
- Re-adjusted the system prompt in `llm_engine.py` to target an engaging 3-4 sentence response.
- Added explicit instructions for the AI to provide enough context so the learner can naturally continue the dialogue stream.

**How to Undo/Modify:**
- Edit `_build_system_prompt()` in `llm_engine.py` to change the sentence bounds back to 1-2.

---

## [2026-04-02] — The Human Touch & Curriculum Tracker (Batch 4 & 5)

**Version:** v2.4.0
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `llm_engine.py`, `session_manager.py`, `analyzer.py`, `main.py`
**Feature Categorization:** Conversational Dynamics / User Memory

**Reason:**
The LLM response structure needed a deep overhaul to stop presenting robotic "mini-essays" and start operating with tight, conversational turn-taking. Additionally, the system had no long-term memory to realize a user was consistently failing the same grammatical structures across multiple days.

**What Changed:**
- Ripped out academic structure from `llm_engine.py` prompt constraints, enforcing a strict 1-2 sentence maximum and mandating back-channeling markers ("Hmm", "Right").
- Built a new `curriculum_goals` internal SQL layer inside `session_manager.py`.
- Updated `analyzer.py` to harvest explicit grammar rules from the user's mistakes at the end of each session and ingest them into the Curriculum database.
- Upgraded `main.py` loop to actively pull active curriculum goals right before a fresh session starts, injecting them into `LLMEngine` to forcefully practice previously failed structures.

**How to Undo/Modify:**
- Revert `llm_engine.py` System Prompt to remove back-channeling logic.
- Comment out the `sm.get_active_curriculum_goals()` call inside `main.py` if the AI becomes too heavily targeted on past failures.

---

## [2026-04-02] — Dual-Model Fallbacks and Deep UI Feedback Parsing

**Version:** v2.3.1
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `analyzer.py`, `fact_checker.py`, `static/script.js`
**Feature Categorization:** Bug Fix / UI Redesign

**Reason:**
The new Dual-Model Assessment (running `llama3.1:8b`) would instantly crash with a server `404 Not Found` if a user hadn't explicitly downloaded the 4.7GB reasoning model. Furthermore, the frontend dashboard was ignoring the deep JSON structure (`cefr_justification`, `vocabulary_missed`, etc.), so detailed analytical feedback remained hidden from the user.

**What Changed:**
- Engineered an automated 404 Intercept inside `analyzer.py` and `fact_checker.py`. If the targeted Heavy model is missing, the code gracefully downgrades to the standard chat `OLLAMA_MODEL` (`llama3.2`) to execute the pipeline without abruptly crashing the session.
- Completely re-architected the `openModal()` HTML generation loop in `script.js`. It now actively detects missing vocabulary, strikes out grammar mistakes in red while printing the corrected rule, and displays exactly how far the user is from the next CEFR target benchmark.

**How to Undo/Modify:**
- Remove the `r.status_code == 404` validation bypass blocks inside the Python files.
- Revert the string destructuring in `openModal()` to purely scan for `fb.recommendations`.

---

## [2026-04-01] — Impromptu Speaking & Factual Checker (Batch 4 Setup)

**Version:** v2.3.0
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `main.py`, `analyzer.py`, `session_manager.py`, `tts_engine.py`, `web_app.py`, `fact_checker.py`, `templates/index.html`, `static/script.js`, `config.py`
**Feature Categorization:** Advanced Exercises / Factual Verification / Bug Fixes

**Reason:**
The user requested the implementation of an elite "Impromptu Speaking" module involving a dual-model processing architecture (`llama3.2` for live, `llama3.1:8b` for analysis). Additionally, a web-crawler based Factual Checker was requested to verify objective claims. During this feature rollout, multiple bugs in the TTS synchronization and microphone capture stages required critical re-pathing.

**What Changed:**
- Added the **Impromptu Speaking Mode** which dynamically overrides standard AI Personas to deliver a 2-3 sentence strict constraint with specialized grading metrics (Structural Coherence, Argument Density).
- Implemented **Factual Checker** via `duckduckgo-search` library hooked to `llama3.1:8b` running strictly in an asynchronous fallback thread using Server-Sent Events (SSE).
- Rebuilt **TTS Pipeline (Kokoro)**: Deprecated `enqueue` audio-blocking logic and shifted to pure text-based chronological queuing within the background worker thread. This solved "sentence skipping" and overlap issues.
- Integrated **VAD Delay Buffers**: Implemented exactly 1.2s delay before activating microphone listener after AI finishes talking to drastically prevent echo capture.
- Designed comprehensive UI loading overlays indicating AI engine spin-up states.

**How to Undo/Modify:**
- Revert `tts_engine.py` text queueing variables back to audio chunking methodologies.
- Remove `fact_checker.py` file completely and strip endpoints in `web_app`.
- Undo Database Schema updates bridging `fact_check_json`, `structural_fillers`, and `cognitive_fillers`.

---

## [2026-03-31] — Local UI Dashboard Deployment (Batch 2)

**Version:** v2.2.0
**Changed By:** AI Agent (Antigravity)
**Files Modified/Created:** `dashboard.py`, `templates/index.html`, `static/style.css`, `static/script.js`
**Feature Categorization:** UI / UX Enhancement

**Reason:**
Reading CEFR feedback entirely from the command line is messy and doesn't allow for long-term progress tracking. A pristine, web-based UI gives the user a centralized training hub to parse detailed metrics and historical performance securely on their local machine.

**What Changed:**
- Engineered a lightweight `Flask` backend to safely read `sessions.db` without altering the core AI pipeline.
- Designed a **Vanilla HTML/CSS/JS** frontend leveraging modern, WOW-factor aesthetics (glassmorphism, vibrant dark mode colors, data visualization grids). 
- Added a full **"Second Screen" Live Coach Interface** using Server-Sent Events (SSE). 
- Modified `main.py` and `stt_engine.py` to stream real-time Voice VAD arrays and Transcript states directly through a new `event_bus.py` architecture.
- Added a dynamic pulsing `Voice Visualizer` orb that automatically scales using CSS `transform` bound directly to microphone RMS Volume chunks.
- Separated frontend and backend purely so future UI Artists can overhaul HTML/CSS entirely devoid of Python friction.

**How to Undo/Modify:**
- The Dashboard runs totally independently. To change colors/layouts, Artists only need to edit `static/style.css` and refresh the page.

---

## [2026-03-26] — Reverting aggressive VAD microphone cutoff (Too Fast)

**Version:** v2.1.0
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `config.py`
**Error Categorization:** UX Issue / Choppy Detection

**Reason:**
I shortened `VAD_SILENCE_DURATION_MS` to 400ms to make the conversation feel 'snappy', but this proved far too aggressive. Whenever the user took a natural breath or paused to search for a word, the microphone incorrectly assumed they were done speaking and cut their sentence off prematurely (e.g. Session 62297249). 

**What Changed:**
- Reverted `VAD_SILENCE_DURATION_MS` in `config.py` back to `800` (0.8 seconds), restoring a comfortable human conversational rhythm.

**How to Undo:**
- Change `VAD_SILENCE_DURATION_MS = 800` to `400`.

---

## [2026-03-26] — Banning Reasoning Models (Fixing 45s Delay)

**Version:** v2.0.4
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `config.py`
**Error Categorization:** Extreme Latency / Infinite Wait Loop

**Reason:**
The previous Local LLM (`qwen3:4b`) defaults to a deep reasoning mode. During normal conversation, it would spend 40 to 50 seconds generating thousands of hidden `<think>` tokens internally before generating a single word of dialogue. This destroyed real-time interaction and made the user think the AI was broken ("Silent AI"). 

**What Changed:**
- Downgraded `WHISPER_MODEL_SIZE` from `medium` to `base.en` to instantly slash audio transcription time on the CPU.
- Exchanged `OLLAMA_MODEL` from `qwen3:4b` to `llama3.2`, a lightweight chat model specifically designed for sub-2-second conversation tracking without invisible text reasoning.

**How to Undo:**
- Swap the model tags back in `config.py` (though highly ill-advised for live voice).

---

## [2026-03-25] — Fixed stream2sentence API deprecation (cleanup_text_formatters)

**Version:** v2.0.3
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `llm_engine.py`
**Error Categorization:** API Deprecation / Library Crash

**Reason:**
A secondary crash occurred in `stream2sentence` immediately after fixing the first one: `TypeError: generate_sentences_async() got an unexpected keyword argument 'cleanup_text_formatters'`. The library author has completely purged multiple optional keyword arguments from their backend in recent versions.

**What Changed:**
- Completely stripped all optional kwargs (`cleanup_text_formatters`, `cleanup_text_links`) from `generate_sentences()` to stick to the bare minimum valid API surface.

**How to Undo:**
- Add those kwargs back to the call in `llm_engine.py`.

---

## [2026-03-25] — Fixed stream2sentence TypeError during LLM phase

**Version:** v2.0.2
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `llm_engine.py`
**Error Categorization:** API Deprecation / Library Crash

**Reason:**
STT successfully ran end-to-end on CPU, but the program crashed during the LLM TTS streaming phase with `TypeError: generate_sentences_async() got an unexpected keyword argument 'min_sentence_length'`. The `stream2sentence` library removed this parameter in its newer versions, causing the keyword argument to fail.

**What Changed:**
- Removed `min_sentence_length=STREAM2SENTENCE_MIN_CHARS` from the `generate_sentences()` call inside `llm_engine.py`.

**How to Undo:**
- Add `min_sentence_length=STREAM2SENTENCE_MIN_CHARS` back to the `generate_sentences()` kwargs in `llm_engine.py`.

---

## [2026-03-25] — Fixed STT Freeze (CUDA Fallback to CPU)

**Version:** v2.0.1
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `config.py`
**Error Categorization:** Missing CUDA DLLs / C++ Thread Crash

**Reason:**
The previous fix for `cublas64_12.dll` (`os.add_dll_directory` targeting PyTorch) failed because the local Python virtual environment (`env/`) actually has a **CPU-only version of PyTorch** installed. Because it is CPU-only, the essential Nvidia CuBLAS DLLs literally do not exist on the machine. 
When `faster-whisper` (`CTranslate2`) attempted to load a model using `device="cuda"`, it hard-crashed the STT thread entirely.

**What Changed:**
- Changed `WHISPER_DEVICE = "cpu"` (from `"cuda"`) in `config.py`.
- Changed `WHISPER_COMPUTE_TYPE = "int8"` (from `"int8_float16"`) because CPU doesn't do float16 math acceleration via CTranslate2 on this specific pipeline.

**Why the Previous Fixes Failed:**
We assumed PyTorch was bundled with CUDA 12, but standard `pip install -r requirements.txt` often pulls the CPU variant on Windows unless the explicit `--index-url` for NVIDIA is provided.

**How to Undo / Future Upgrade Path:**
1. Once the user explicitly installs PyTorch CUDA (`pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121`) or the standalone CuBLAS DLLs (`nvidia-cublas-cu12`).
2. Revert `WHISPER_DEVICE` back to `"cuda"` and `WHISPER_COMPUTE_TYPE` back to `"int8_float16"`.
### 4. Qwen3 Reasoning Tokens Exhaustion & JSON Parsing
- **Reason:** `qwen3:4b` is a reasoning model that generates a massive hidden `<think>` chain-of-thought block before it outputs the actual text. The default `LLM_MAX_TOKENS = 200` meant the engine was running out of tokens during its internal thinking phase, causing it to abort and yield `""` for every conversational turn. Furthermore, the `analyzer.py` crashed because the thinking tags were leaking into the `jsons.loads()` parser.
- **What Changed:** 
  - `config.py`: Increased `LLM_MAX_TOKENS = 2048` to give the AI enough budget to finish its thoughts and speak.
  - `analyzer.py`: Increased `num_predict = 3000` and added explicit regex stripping for `<think>...</think>` tags before parsing the JSON matrix.
- **How to Undo:** Revert `LLM_MAX_TOKENS` back to `200` in `config.py` and remove the `.split("</think>")[-1]` line inside `analyzer.py`.
---

## [2026-03-25] — Fixed STT Freeze (VAD Chunking & cuBLAS missing DLL)

**Version:** v2.0
**Changed By:** AI Agent (Antigravity)
**Files Modified:** `config.py`, `stt_engine.py`
**Error Categorization:** Microphone freeze / Silent Crash during Transcription

**Reason:**
The microphone loop froze on the second turn. Initial investigation pointed to Silero VAD strictly requiring 512-sample chunks, while the OS driver was providing 1024 samples. 
However, after patching VAD to slice exactly 512 samples, the freeze persisted.
Deep log inspection revealed the true root cause: `Transcription failed: Library cublas64_12.dll is not found or cannot be loaded`. CTranslate2 (faster-whisper backend) was hard-crashing at the C++ level because it couldn't find CUDA 12 DLLs, completely bypassing Python's try-catch blocks and hanging the listener thread silently.

**What Changed:**
1. **Fix 1 (VAD Chunk Slicing):** In `stt_engine.py`, modified `_vad_score()` to slice `[-512:]` of incoming audio chunks. This ensures Silero never receives >512 samples regardless of OS hardware buffer sizes. (This fix remains necessary to prevent VAD ValueError crashes).
2. **Fix 2 (Upcoming - DLL Pathing):** Required patching `stt_engine.py` to use `os.add_dll_directory` to point CTranslate2 to PyTorch's bundled CUDA 12 DLLs (`torch\lib`).

**Why the First Fix Failed:**
The first fix solved a real Python-level `ValueError` from Silero VAD (which was triggering), but it unmasked a deeper C++ Level abort from CTranslate2. The pipeline never made it to transcription until the VAD was fixed, at which point CTranslate2 immediately crashed the thread.

**How to Undo:**
- Revert `_vad_score` to not slice the chunk.
- Remove the `os.add_dll_directory` hack.

---

## [2026-03-24] — Batch 1 Complete: All v2.0 Code Files Written

**Version:** v2.0
**Changed By:** AI Agent (Antigravity) — Green Light Batch 1
**Files Modified/Created:**
- `main.py` — VRAM-cycled loop, pipelined TTS, fuzzy Levenshtein stop detection
- `analyzer.py` — CEFR-aligned LLM evaluation prompt, CEFR report display
- `tests/test_vram_cycling.py` — NEW: 10 unit tests for VRAMManager state machine
- `setup_guide.md` — Updated for v2.0 (CrisperWhisper, VRAM cycling explained)

**Status:** All code written. No commands run. Ready for Batch 2 (environment verification).

---

## How to Add an Entry

Copy this template and fill it in:

```
## [Date] — [Short title of change]
**Version:** v2.x
**Changed By:** [Name / AI Agent]
**Files Modified:** list of files
**Reason:** Why this was changed
**What Changed:** What exactly was done
**How to Undo:** What to revert if something breaks
```

---

## [2026-03-24] — v2.0 Code Rewrite (Higher-Up Technical Review)

**Version:** v2.0
**Changed By:** AI Agent (Antigravity)
**Files Modified:**
- `requirements.txt` — added: `crisperwhisper`, `stream2sentence`, `python-Levenshtein`
- `config.py` — added: VRAM cycling, CrisperWhisper, streaming, CEFR, fuzzy stop configs
- `stt_engine.py` — replaced faster-whisper with CrisperWhisper; added VRAM offload methods
- `llm_engine.py` — added `get_response_streaming()`, VRAM offload via Ollama `keep_alive`
- `tts_engine.py` — full rewrite: audio queue, background playback thread, `enqueue()` API
- `vram_manager.py` — NEW FILE: centralized VRAM orchestration
- `SYSTEM_MAP.md` — NEW FILE: system reference documentation
- `CHANGELOG.md` — NEW FILE: this file

**Reason:** Higher-up technical review identified 4 issues:
1. VRAM OOM risk — STT + LLM + Windows overhead exceeded 4GB
2. Whisper sanitizes filler words — filler detection was inaccurate
3. Sequential TTS latency was ~3.7s — too slow for natural conversation
4. Stop keywords used exact matching — natural speech variations not detected
(Two additional improvements also adopted: CEFR feedback, fuzzy matching)

**What Changed:**
- Memory: simultaneous loading → VRAM cycling (peak 3.3GB, safe)
- STT: faster-whisper medium → CrisperWhisper (verbatim fillers)
- Response: sequential → pipelined streaming via stream2sentence
- Stop detection: exact match → Levenshtein fuzzy (≥0.80)
- Feedback: 0–10 score → CEFR A1–C2 aligned

**How to Undo (if v2.0 causes issues):**
- Restore `config.py`: set `STT_ENGINE = "whisper"`, `VRAM_CYCLE_ENABLED = False`
- Restore `stt_engine.py` from git/backup (v1.0 used only faster-whisper)
- Restore `llm_engine.py` from backup (v1.0 had only `get_response()`)
- Restore `tts_engine.py` from backup (v1.0 had only `speak()`)
- Remove `vram_manager.py`
- Remove `stream2sentence`, `crisperwhisper`, `python-Levenshtein` from `requirements.txt`

---

## [2026-03-24] — v1.0 Initial Build (Yellow Light — Code Written, Not Installed)

**Version:** v1.0
**Changed By:** AI Agent (Antigravity)
**Files Created (NEW):**
- `requirements.txt`
- `config.py`
- `session_manager.py`
- `stt_engine.py` (faster-whisper medium + Silero VAD)
- `llm_engine.py` (Ollama + Qwen3 4B)
- `tts_engine.py` (Kokoro 82M, CPU)
- `main.py`
- `analyzer.py`
- `scenarios/coffee_shop.json`
- `scenarios/job_interview.json`
- `scenarios/tech_debate.json`
- `scenarios/hotel_checkin.json`
- `scenarios/doctor_visit.json`
- `setup_guide.md`
- `tests/test_session_manager.py`
- `tests/test_scenarios.py`
- `tests/test_llm_connection.py`
- `tests/__init__.py`

**Reason:** Initial implementation based on Phase 1 research and tool selection.

**Tool selections rationale:**
- STT: faster-whisper medium (INT8) — ~1.5GB VRAM, Indian accent support
- LLM: Qwen3 4B (Q4_K_M) — ~2.5GB VRAM, fits RTX 3050
- TTS: Kokoro 82M — #1 HuggingFace TTS Arena, runs on CPU
- DB: SQLite — built into Python, zero setup

**Status:** Code written but NOT yet installed or tested. Awaiting green light.

---

## [2026-03-24] — Implementation Plan v2.0 Created

**Version:** Plan only
**Changed By:** AI Agent (Antigravity)
**Files Modified:**
- `implementation_plan_v2.md` — NEW: full revised plan for higher-up review

**Reason:** Higher-up review feedback incorporated into a new formal document.

---

## [2026-03-24] — Implementation Plan v1.0 Created

**Version:** Plan only
**Changed By:** AI Agent (Antigravity)
**Files Modified:**
- `implementation_plan.md` — original detailed plan created for higher-up review

---

## Template for Future Entries

```markdown
## [YYYY-MM-DD] — Short description

**Version:** vX.X
**Changed By:** [Name]
**Files Modified:** file1.py, file2.py
**Reason:** Why was this change needed?
**What Changed:** Specific changes made
**How to Undo:** Steps to revert if this breaks something
**Tests Run:** pytest tests/ -v → PASS/FAIL
```
