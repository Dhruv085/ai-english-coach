# AI English Coach — Complete System Map
### Version 3.0 | Last Updated: April 2026
### Purpose: Reference guide for future changes, debugging, and tool swaps

---

## QUICK REFERENCE — "Where Do I Change X?"

| I want to change...                       | File to open          | Section / Variable                      |
|-------------------------------------------|-----------------------|-----------------------------------------|
| STT model                                 | `config.py`           | `STT_ENGINE`, `WHISPER_*`               |
| LLM model                                 | `config.py`           | `OLLAMA_MODEL`                          |
| Analyzer model (Impromptu)                | `config.py`           | `OLLAMA_ANALYZER_MODEL`                 |
| TTS voice or speed                        | `config.py`           | `KOKORO_VOICE`, `KOKORO_SPEED`          |
| VAD silence threshold                     | `config.py`           | `VAD_SILENCE_DURATION_MS`               |
| Stop keywords                             | `config.py`           | `STOP_KEYWORDS`                         |
| VRAM cycling on/off                       | `config.py`           | `VRAM_CYCLE_ENABLED`                    |
| Add a new scenario                        | `scenarios/` folder   | Create new `.json` matching the schema  |
| Database location                         | `config.py`           | `DATABASE_PATH`                         |
| Filler word list                          | `config.py`           | `FILLER_WORDS`                          |
| CEFR feedback on/off                      | `config.py`           | `CEFR_ENABLED`                          |
| AI response length                        | `config.py`           | `LLM_MAX_TOKENS`                        |
| Max conversation turns                    | `config.py`           | `MAX_SESSION_TURNS`                     |
| Socratic Mentor persona/rules             | `llm_engine.py`       | `MentorEngine.system_prompt` (f-string) |
| Mentor context window size                | `llm_engine.py`       | `utterances[-8:]` slice in `MentorEngine.__init__()` |
| 5-Block analysis prompt                   | `analyzer.py`         | `_llm_evaluate()` impromptu prompt      |
| Curriculum goals UI                       | `static/script.js`    | `fetchCurriculumGoals()`, `renderGoals()` |
| Tab colors in session modal               | `static/script.js`    | `switchModalTab()` className assignments |
| Score override token format               | `llm_engine.py`       | Rule 7 in `MentorEngine.system_prompt`; `<CHANGE_SCORE:XX>` |
| Score override DB write                   | `web_app.py`          | `/api/update_score` route               |

> ✅ **Rule:** Almost everything configurable lives in `config.py`. Touch that first, not individual engine files.

---

## DEPENDENCY CHAIN (How Files Use Each Other)

```
config.py  ←──────────────────────────── Imported by EVERY file below
    │
    ├── session_manager.py   (standalone — only imports config)
    │
    ├── vram_manager.py      (imports config)
    │       ↕ registers ↕
    ├── stt_engine.py        (imports config, uses vram_manager)
    ├── llm_engine.py        (imports config, uses vram_manager)
    │       └── MentorEngine (class inside llm_engine.py — no vram_manager needed)
    ├── tts_engine.py        (imports config — independent of vram_manager)
    │
    ├── analyzer.py          (imports config, session_manager)
    ├── event_bus.py         (standalone — no imports)
    │
    ├── web_app.py           (imports config, event_bus, main, llm_engine, session_manager)
    │       └── All API routes live here
    │
    └── main.py              (imports ALL engines and orchestrates them)
```

**Simple English:** `config.py` is the root. `main.py` is the conductor. `web_app.py` is the waiter serving the browser. Every other file is a specialist.

---

## OLLAMA URL CONSTANTS (CRITICAL — READ BEFORE EDITING llm_engine.py)

> ⚠️ **Known Error:** If you write `OLLAMA_URL` in any file, it will crash with `NameError: name 'OLLAMA_URL' is not defined`.
> The correct constants imported from `config.py` are:

| Constant            | Value                              | Use                                  |
|---------------------|------------------------------------|--------------------------------------|
| `OLLAMA_BASE_URL`   | `http://localhost:11434`           | Health check base only               |
| `OLLAMA_CHAT_URL`   | `http://localhost:11434/api/chat`  | **All LLM calls** (llm_engine, analyzer, MentorEngine) |
| `OLLAMA_HEALTH_URL` | `http://localhost:11434/api/tags`  | Ping to check if Ollama is running   |

**Rule:** Always use `OLLAMA_CHAT_URL` in `requests.post()` calls, never construct the URL manually.

---

## FILE-BY-FILE BREAKDOWN

---

### `config.py` — Master Settings File
**Role:** Single source of truth. Every constant lives here.

| Constant Block | Purpose |
|---|---|
| `BASE_DIR`, `DATABASE_PATH`, `SCENARIOS_DIR`, `LOGS_DIR` | File system paths |
| `STT_ENGINE`, `WHISPER_*` | STT model selection |
| `OLLAMA_BASE_URL`, `OLLAMA_CHAT_URL`, `OLLAMA_HEALTH_URL` | Ollama endpoints |
| `OLLAMA_MODEL` | Main conversation model (llama3.2) |
| `OLLAMA_ANALYZER_MODEL` | Heavier model used for 5-Block analysis |
| `VRAM_CYCLE_ENABLED` | GPU memory management toggle |
| `KOKORO_*` | TTS voice settings |
| `VAD_*`, `SAMPLE_RATE`, `AUDIO_CHUNK_MS` | Microphone settings |
| `STOP_KEYWORDS` | Session end detection |
| `FILLER_WORDS`, `LONG_PAUSE_THRESHOLD_SEC` | Fluency analysis |
| `CEFR_ENABLED`, `CEFR_LEVELS`, `CEFR_DESCRIPTIONS` | Feedback framework |

---

### `session_manager.py` — Database (Memory)
**Role:** All SQLite read/write. No other file touches SQL directly.

**Tables:**
```
sessions        → one row per conversation session
utterances      → one row per spoken turn (user or AI)
curriculum_goals → one row per tracked grammar weakness
```

**Key columns in `sessions` table:**
- `session_id` (TEXT, PK)
- `scenario_name`, `difficulty`
- `fluency_score` (REAL) ← updated by `/api/update_score` when Mentor overrides score
- `feedback_json` (TEXT) ← full 5-Block or CEFR dict stored as JSON string
- `fact_check_json` (TEXT)

**Key methods:**

| Method | Called By | When |
|---|---|---|
| `start_session()` | `main.py` | Session begins |
| `log_utterance()` | `main.py` | After every turn |
| `end_session()` | `main.py` | Session ends |
| `get_full_session()` | `analyzer.py`, `MentorEngine` | For analysis / mentor context |
| `save_feedback()` | `analyzer.py` | After analysis saves full dict as JSON |
| `get_all_curriculum_goals()` | `web_app.py /api/goals` | Dashboard panel fetch |
| `toggle_curriculum_goal()` | `web_app.py /api/goals/toggle` | User hits ignore button |
| `delete_curriculum_goal()` | `web_app.py /api/goals/delete` | User hits delete button |
| `add_curriculum_goals()` | `analyzer.py` | After CEFR analysis, grammar rules stored |

> ⚠️ **Known Issue with Existing Sessions:** If `feedback_json` was saved before the 5-Block schema was introduced, the keys will be `cefr_level`, `strengths`, etc. — NOT `block_A_diagnosis`. The frontend detects this and shows a "🔄 Generate 5-Block Analysis" button which calls `/api/reanalyze`.

---

### `vram_manager.py` — VRAM Orchestrator
**Role:** Prevents OOM crashes by ensuring only one heavy model is loaded at a time.

**VRAM Budget (RTX 3050, 4GB):**
```
Windows overhead (always): ~800 MB
STT phase:  800 + 1800 = 2,600 MB  ✅
LLM phase:  800 + 2500 = 3,300 MB  ✅
Both at once:              5,100 MB  ❌ OOM crash
```

**Note:** `MentorEngine` uses `OLLAMA_CHAT_URL` directly (Ollama manages its own VRAM). It does NOT go through `VRAMManager`. Keep it that way.

---

### `stt_engine.py` — Speech-to-Text (Ears)

**Process flow:**
```
sounddevice → _mic_callback() [every 32ms]
    → Silero VAD (CPU) [0.0–1.0 speech score]
    → audio buffer accumulates
    → silence detected → _transcribe()
    → faster-whisper (CPU) → TranscriptResult → main.py
```

**UI Interaction Hooks (State Flags):**
- `AUTOSEND_ENABLED`: Toggled via `/api/toggle_autosend`. If false, waits for `MANUAL_SEND_TRIGGERED` instead of automatically returning the transcript after silence.
- `SESSION_PAUSED`: Toggled via `/api/pause`. Bypasses VAD accumulation and drops frames instantly; artificially squashes SSE volume to 0.0.
- `END_SESSION_TRIGGERED`: Triggered via `/api/end_session`. Returns a completely empty result bypassing recording, forcing `main.py` to break out of the session gracefully without losing analytics.

---

### `llm_engine.py` — AI Brain + Socratic Mentor

**Contains two independent classes:**

#### Class 1: `LLMEngine` (Conversation AI)
- Manages `self.history` list for full conversation context
- `get_response_streaming()` yields sentences via `stream2sentence`
- `_build_system_prompt()` reads scenario JSON + curriculum goals

#### Class 2: `MentorEngine` (Socratic Interrogation)
- **Instantiated per-session** by `web_app.py /api/mentor_init`
- Reads last **8 utterances only** from DB (VRAM compression — context window protection)
- Formats them as `[Turn N - SPEAKER] Text: "..." | Fillers: N` strings
- Has its own `self.history` (separate from `LLMEngine`)
- `get_first_strike()` — opens the interrogation cold, no greeting
- `chat(user_text)` — takes user's typed defense, returns streamed response
- `_stream_response()` — streams to `/api/mentor_stream` SSE endpoint

**Score Override Protocol:**
- If user wins the argument, Mentor appends `<CHANGE_SCORE:85>` to its response
- `script.js` catches this with regex: `/\<CHANGE_SCORE:\s*(\d+)\>/`
- Strips token from visible chat text
- POSTs new score to `/api/update_score` → updates `sessions.fluency_score` in DB
- Displays `[ SCORE OFFICIALLY UPGRADED TO 85 ]` in cyan

**Import rule:** `MentorEngine._stream_response()` must use `OLLAMA_CHAT_URL`, NOT `OLLAMA_URL`.

---

### `tts_engine.py` — Voice Output

**Two modes:**
1. `enqueue(text)` → non-blocking, pipelined (used in conversation loop)
2. `speak(text)` → blocking, used for opening lines and goodbyes

---

### `analyzer.py` — Feedback Generator (Examiner)

**Dual-mode evaluation:**

| Session Type | Prompt Schema | Output Keys |
|---|---|---|
| Regular roleplay | CEFR A1–C2 grading | `cefr_level`, `grammar_issues`, `strengths`, `improvement_tips` |
| `impromptu_speaking` | 5-Block Diagnostic | `fluency_score`, `verdict_line`, `block_A_diagnosis`, `block_B_filler_audit`, `block_C_framework`, `block_D_priority`, `block_E_strengths` |

**Detection:** `is_impromptu = session['scenario_name'] == "impromptu_speaking"`

**JSON Parse Error Handling:**
> ⚠️ **Known Error:** LLM sometimes generates invalid JSON (unescaped quotes, truncated output). Error looks like: `Expecting ',' delimiter: line 8 column 123 (char 1106)`
>
> **Solution:** The `_fallback_feedback(error, is_impromptu)` method catches `json.JSONDecodeError` and returns a valid 5-Block dict with the parse error in `block_D_priority`. The session card will show fallback data. **Fix:** Re-analyze via the "🔄 Generate 5-Block Analysis" button — a second attempt usually succeeds since LLM responses are non-deterministic.
>
> **Root cause:** The `OLLAMA_ANALYZER_MODEL` (heavier model) tends to wrap output in markdown code fences or add narrative text. The `_llm_evaluate()` method already strips ` ```json ` fences and `<think>` tags. If the model still fails, consider lowering `num_predict` to force shorter, cleaner JSON.

**Background threading:** `main.py` calls `Analyzer().analyze_session()` in a `threading.Thread(daemon=True)` so the UI returns to Dashboard immediately after the session ends.

**Curriculum tracking:** After CEFR analysis, grammar rule strings are extracted from `grammar_issues[].rule` and written to `curriculum_goals` table via `sm.add_curriculum_goals()`.

---

### `main.py` — Conversation Orchestrator (Conductor)

**Main loop (VRAM-cycled):**
```
PHASE A — LISTEN:
  vram.switch_to_stt()
  result = stt.listen_and_transcribe()

PHASE B — THINK + SPEAK:
  vram.switch_to_llm()
  for sentence in llm.get_response_streaming():
      tts.enqueue(sentence)
  tts.wait_for_completion()
  vram.release_all()

PHASE C — LOG & LOOP:
  session_manager.log_utterance()
  → back to PHASE A
```

**Impromptu Topic Generation:**
- Generates a 2-sided declarative statement (no questions, no neutral topics)
- Prompts the user to speak for 90 seconds defending or attacking the statement
- Ends → background thread triggers `Analyzer().analyze_session()`

**Event bus publishing:**
- `event_bus.bus.publish("state", "LISTENING"|"THINKING"|"SPEAKING")`
- `event_bus.bus.publish("transcript_user", {"text": ...})`
- `event_bus.bus.publish("transcript_ai", {"text": ...})`
- `event_bus.bus.publish("volume", {"vo": 0.0-1.0})`

---

### `web_app.py` — Flask Web Server

**All Routes:**

| Route | Method | What it does |
|---|---|---|
| `GET /` | GET | Serves `index.html` |
| `/api/sessions` | GET | Returns all sessions + parsed `feedback` dict |
| `/api/start_session` | POST | Starts `run_session()` in background thread |
| `/api/stream` | GET | SSE stream — pushes live state to browser |
| `/api/mentor_init` | POST | Creates `MentorEngine` instance, stores in `active_mentors` dict |
| `/api/mentor_stream` | GET | SSE stream — Mentor tokens flow to browser; `msg=__INIT__` for first strike |
| `/api/update_score` | POST | Directly updates `fluency_score` in `sessions` table |
| `/api/reanalyze` | POST | Re-runs `Analyzer().analyze_session()` in background thread |
| `/api/goals` | GET | Returns all curriculum goals from DB |
| `/api/goals/toggle` | POST | Toggles active/ignored status on a goal |
| `/api/goals/delete` | POST | Deletes a goal permanently |
| `/api/start_factcheck` | POST | Starts `FactChecker().run_fact_check()` in background thread |

**`active_mentors` dict:** `{session_id: MentorEngine}` — lives in memory for the Flask process lifetime. Cleared on server restart.

> ⚠️ **Known Bug Fixed:** The `@app.route('/api/goals')` decorator was accidentally orphaned when the `/api/reanalyze` block was inserted above it, leaving `get_goals()` undecorated (Python silently ignores the function as a route). Fixed by ensuring the decorator is always on the line directly above `def get_goals():`.

---

### `event_bus.py` — Live Data Bridge
**Role:** Thread-safe pub/sub between Python backend and browser SSE connections.

Each browser tab gets its own `queue.Queue(maxsize=100)`. Events are dropped (not crashed) if queue is full.

---

### `static/script.js` — Frontend Brain

**Modal Tab System:**
- Tabs: `mtab-1` (Analysis), `mtab-2` (Factual Checking), `mtab-3` (Socratic Mentor)
- Active tab: `switchModalTab()` sets `className = 'tag tag-cefr'`
- Inactive tabs: `className = 'tag'` with `style.background = 'transparent'`
- `tag-cefr` CSS class → `background: rgba(255,255,255,0.08); color: var(--text-muted)`

**5-Block Modal Rendering Logic:**
```
if (fb.block_A_diagnosis)       → render 5-Block Impromptu layout
else if (scenario = impromptu)  → render "Analysis Pending" + reanalyze button
else                            → render legacy CEFR layout
```

**Mentor stream handler:** Checks each completed message for `<CHANGE_SCORE:\s*(\d+)>` regex. If found: strips token, updates DB, shows cyan upgrade notice.

**`triggerReanalyze(sessionId, btn)`:** POSTs to `/api/reanalyze`, disables button, shows status text. User must close and reopen modal after ~60s.

---

### `static/style.css` — Design System

**Key CSS Variables:**
| Variable | Value | Use |
|---|---|---|
| `--purple` | `#8539A5` | Active tab, score, primary accent |
| `--cyan` | `#04C080` | Filler audit, success states |
| `--orange` | `#F17000` | Priority fix, warnings |
| `--muted` / `--text-muted` | `#7a7085` | Inactive tab text, body text |
| `--surface-hi` | `#1a1020` | Card hover, metric rows |

**`.tag` vs `.tag-cefr`:**
- `.tag` alone = transparent background, muted text (inactive tab state)
- `.tag-cefr` = `rgba(255,255,255,0.08)` background, muted text (active tab currently)
- To make active tab purple: change `.tag-cefr` background to `rgba(133,57,165,0.25)` and color to `var(--purple)`

---

## KNOWN ERRORS & SOLUTIONS

| Error | Where it appears | Root Cause | Solution |
|---|---|---|---|
| `NameError: name 'OLLAMA_URL' is not defined` | `llm_engine.py MentorEngine._stream_response()` | Wrong variable name — `OLLAMA_URL` doesn't exist | Use `OLLAMA_CHAT_URL` from `config.py` imports |
| `Expecting ',' delimiter: line 8 column 123` | Analyzer fallback block | LLM returned invalid JSON (unescaped chars or truncation) | Hit "🔄 Generate 5-Block Analysis" button to retry — LLM is non-deterministic, second attempt usually succeeds |
| JSON parse error in `web_app.py /api/sessions` | Browser console | `feedback_json` column value is null or malformed | Session was ended before analysis completed. Click reanalyze button. |
| `@app.route` missing on `get_goals()` | Flask startup (silent failure — route 404s) | A code insertion accidentally placed `if __name__=='__main__':` between the decorator and function | Always ensure `@app.route(...)` is on the line directly above `def get_goals():` |
| 5-Block Analysis tab shows nothing / shows old layout | Browser modal | Session was analyzed before Batch 3 schema change | Old keys (`strengths`, `cefr_level`) exist instead of `block_A_diagnosis`. Click reanalyze. |
| Mentor chat shows "Mentor not found" | Browser SSE | `/api/mentor_init` was not called before `/api/mentor_stream` | Ensure `startMentor()` JS function awaits the `mentor_init` fetch before opening the SSE stream |
| `SyntaxError: unterminated string literal` | PowerShell one-liner | PowerShell breaks Python f-strings with nested quotes | Always write multi-line Python scripts to a `.py` file and run with `python filename.py` |
| `"No claims could be extracted"` continuously shows | Browser modal (Fact Checker) | SQLite returned the JSON object double-stringified or JS processed string directly | Ensure `typeof data === 'string'` check wraps `JSON.parse(data)` before evaluating `data.results`. |
| Interwoven terminal logs (`Claim 3: Falseled for claim 1`) | Backend / Terminal | The "Initiate" button was clicked multiple times, spawning parallel fact-check daemon threads that crash the SSE bus. | Ensure `fc-setup` interface is instantly `display = 'none'` after click to block overlapping thread injection. |
| `[Anthropic] is not mentioned in the transcript` | LLM Output | The prompt examples used names (Anthropic), confusing the LLM into literally searching for them rather than following the structure. | Strip proper names from hidden prompt examples and include a hard filter dropping `not mentioned` bad phrases. |
| TTS engine hangs for 1 minute during long sentence | `tts_engine.py` playback / `stream2sentence` | `stream2sentence` was omitting `minimum_sentence_length` configuration and splitting mid-clause without punctuation (e.g. `"and a"`). Kokoro CPU chokes when synthesizing large text blocks lacking terminal punctuation. | Fixed `llm_engine.py` to pass `STREAM2SENTENCE_MIN_CHARS` and append a fallback period `.` to any dangling string fragments before enqueueing to TTS. |

---

## RUNTIME LOG LOCATIONS

| Log Type | Location |
|---|---|
| Session debug logs | `logs/session_YYYY-MM-DD.log` |
| All session data | `sessions.db` |
| Curriculum goals | `sessions.db` → `curriculum_goals` table |
| Fact check results | `sessions.db` → `sessions.fact_check_json` column |

---

## TOOL SWAP GUIDE

### To replace the LLM:
1. `config.py` → change `OLLAMA_MODEL`
2. Terminal: `ollama pull <new_model>`
3. Also update `OLLAMA_ANALYZER_MODEL` if the heavier analysis model changes
4. No code changes in `llm_engine.py` — it's model-agnostic

### To add a new Web API route:
1. Add route function to `web_app.py`
2. Ensure `@app.route(...)` decorator is on the line directly above the `def`
3. If it needs DB access, import `SessionManager` inside the function (lazy import)
4. If it needs to run in background, wrap in `threading.Thread(daemon=True)`

### To add a new session modal tab:
1. `script.js openModal()` → add new `<button id="mtab-N">` in the tab bar HTML string
2. Add new `<div id="mview-X">` inside the modal HTML string
3. `switchModalTab()` → add new `else if (tab === 'X')` branch

---

## TOKEN REDUCTION STRATEGIES (For AI Agents Working on This Project)

1. **Read `SYSTEM_MAP.md` first** — it maps every file, every error, every fix.
2. **Read `config.py`** — 90% of settings are there. Don't scan every file.
3. **Use the Known Errors table above** — before debugging, check if the error is already documented.
4. **One `write_to_file` over multiple `replace_file_content` calls** when rewriting large sections.
5. **Don't re-read files you already read this session** — use what's in context.
6. **When inserting routes into `web_app.py`**, always verify the `@app.route` decorator wasn't accidentally disconnected from its function.
7. **PowerShell multi-line Python:** Never use one-liners with nested quotes. Write to a `.py` file and run it.

---

*Last updated: April 2026 | Version 3.0 | Update this file after every significant code change.*
