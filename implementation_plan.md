# Conversational English Coach — AI Role-Play Agent
### Full Implementation Plan · Version 1.0 · March 2026

---

## 1. Executive Summary

This document describes the complete technical implementation plan for a **fully local, zero-cost, voice-first AI English coaching system**. The system allows a learner to practice spoken English through real-time AI role-play conversations — the user speaks, the AI listens, responds naturally, and at the end of each session provides a detailed feedback report covering fluency, grammar, pauses, and filler words.

**What makes this different:**
- Runs **100% on the user's own computer** — no internet required after setup
- **Zero ongoing cost** — no API keys, no subscriptions, no cloud bills
- Designed specifically for **Indian-accent English learners**
- Produces **structured, data-backed feedback** after every session
- Response latency target: **under 2 seconds** end-to-end

**Target Hardware (Validated):**
| Component | Spec |
|---|---|
| GPU | NVIDIA RTX 3050 — 4 GB VRAM |
| CPU | AMD Ryzen 5 |
| RAM | 16 GB System RAM |
| OS | Windows 11 |

---

## 2. Project Goals & Success Criteria

### 2.1 Primary Goals
1. **Real-time voice conversation** — User speaks → AI transcribes → AI replies via voice, all within ~2 seconds
2. **Role-play scenarios** — Structured practice contexts (café, job interview, debate) with difficulty levels
3. **Session recording** — Every conversation is stored locally with timestamps, word-level data, and metadata
4. **Post-session feedback** — Automated analysis report: fluency score, grammar issues, pause patterns, filler word count, vocabulary tips

### 2.2 Success Criteria (Measurable)
| Metric | Target |
|---|---|
| End-to-end response latency | ≤ 2 seconds (speech end → AI voice starts) |
| Speech recognition accuracy (Indian English) | ≥ 85% Word Accuracy Rate |
| VRAM usage (peak) | ≤ 3.5 GB (under 4 GB hard limit) |
| System RAM usage | ≤ 6 GB during active session |
| Session feedback report generation | ≤ 30 seconds after session ends |
| Conversation context retention | Full session history (up to 128K tokens) |

### 2.3 Out of Scope (Version 1.0)
- Mobile app or web interface (CLI/terminal only in v1)
- Voice cloning or custom voice for AI
- Multi-language support (English only)
- Cloud sync or remote access
- Real-time grammar correction mid-sentence (post-session only)

---

## 3. Technology Stack — Detailed Justification

### 3.1 Speech-to-Text (STT): `faster-whisper` + `Silero VAD`

**What it does:** Converts the user's spoken words into text that the AI can read.

Think of it like a court stenographer — it listens to everything you say and writes it down instantly, word by word.

#### Tool Selected: `faster-whisper` (medium model, INT8 quantized)

| Property | Value |
|---|---|
| Library | `faster-whisper` v1.x (CTranslate2 backend) |
| Model | `medium` (769M parameters) |
| Quantization | INT8 (reduces memory, minimal quality loss) |
| VRAM Usage | ~1.5 GB on GPU |
| Transcription Speed | ~4× faster than original OpenAI Whisper |
| Word Error Rate (Indian English) | ~12-15% (acceptable for conversational use) |
| License | MIT (free, commercial use allowed) |

**Why `faster-whisper` over alternatives:**
- OpenAI's original Whisper is too slow for real-time (1-3 seconds per utterance)
- `whisper.cpp` is CPU-optimized but slower on GPU than `faster-whisper`
- Vosk is fast but lower accuracy for accented English
- `faster-whisper` runs on both GPU (fast) and CPU (fallback) with the same code

**Why the `medium` model over `large-v3-turbo`:**
- `large-v3-turbo` needs ~4 GB VRAM alone — exactly the RTX 3050's limit, leaving zero headroom for the LLM
- `medium` uses ~1.5 GB VRAM, freeing 2.5 GB for the AI brain
- Accuracy trade-off is acceptable for conversational English (not medical transcription)

**Why `Silero VAD` for Voice Activity Detection:**

VAD (Voice Activity Detection) is like a "push-to-talk" that works automatically. It tells the system: *"The user has started speaking"* and *"The user has stopped speaking."* Without VAD, the system would constantly send silence to Whisper and waste processing time.

| Property | Value |
|---|---|
| Library | `silero-vad` |
| Latency | <1ms per audio chunk on CPU |
| False positive rate | <3% in quiet environments |
| RAM usage | ~50 MB |

**How STT + VAD work together (step by step):**
1. Microphone captures audio at 16kHz, 16-bit mono (standard for speech)
2. Silero VAD processes audio in 30ms chunks continuously
3. When VAD detects speech start → begins buffering audio
4. When VAD detects 800ms of silence → speech segment is complete
5. Buffered audio sent to faster-whisper for transcription
6. faster-whisper returns: transcript text + word-level timestamps (start/end time per word)
7. Post-processor receives transcript for analysis

---

### 3.2 Conversational LLM: `Ollama` + `Qwen3 4B`

**What it does:** This is the "brain" — it reads the user's transcribed words and generates a smart, contextual, in-character reply.

Think of it like a very fast, very smart text author who has read the entire conversation so far and writes the next line instantly.

#### Tool Selected: `Ollama` runtime + `Qwen3 4B` (Q4_K_M quantized)

| Property | Value |
|---|---|
| Runtime | Ollama v0.4.x |
| Model | `qwen3:4b` (Q4_K_M quantization) |
| Parameters | 4 Billion |
| VRAM Usage | ~2.5 GB on GPU |
| Inference Speed | ~35-40 tokens/second on RTX 3050 |
| Context Window | 128,000 tokens (~300 pages of text) |
| API Protocol | REST (`http://localhost:11434/api/chat`) |
| License | Apache 2.0 (free, commercial use allowed) |

**Why Ollama as the runtime:**
- One-click Windows installer — no complex setup
- Automatically handles model downloading, storage, quantization
- Exposes a simple REST API — our Python code just sends HTTP requests
- Automatically uses GPU if available, falls back to CPU
- Models are stored in `~/.ollama/models` — can be deleted/swapped easily

**Why `Qwen3 4B`:**
- Best-in-class for multi-turn dialogue quality at the 4B parameter scale
- Excellent at staying in character for role-play scenarios
- Supports 128K context window — entire session history fits without summarization tricks
- Q4_K_M quantization: 4-bit precision with K-Mean optimization — near full quality at half the memory

**Why NOT Qwen3 8B (original plan):**
- Requires ~5.6 GB VRAM — exceeds the RTX 3050's 4 GB limit
- Would cause GPU out-of-memory errors and force slow CPU offloading

**System Prompt Design:**
The LLM receives a system prompt that defines:
- Its persona (e.g., "You are a friendly café barista...")
- The scenario context (topic, difficulty, vocabulary targets)
- Strict response format (2-3 sentences maximum for natural conversation pace)
- Coaching rules (never correct grammar mid-conversation, stay in character)
- Session end detection (recognizes stop keywords)

**Conversation History Management:**
- Full conversation history is accumulated in a Python list
- Each turn: `{"role": "user", "content": "..."}` and `{"role": "assistant", "content": "..."}`
- Entire history sent with every request (Qwen3 4B handles 128K tokens)
- Also simultaneously written to SQLite database

---

### 3.3 Text-to-Speech (TTS): `Kokoro 82M`

**What it does:** Converts the AI's text reply back into natural-sounding spoken audio.

Think of it as a very clear, pleasant-voiced announcer reading out whatever the AI wrote.

#### Tool Selected: `Kokoro 82M`

| Property | Value |
|---|---|
| Library | `kokoro` (pip installable) |
| Model Size | 82 Million parameters |
| Voice Quality | Ranked #1 on HuggingFace TTS Arena (crowd-voted) |
| Latency (CPU) | ~400-600ms for a 2-sentence response |
| Latency (GPU) | ~40-80ms (not used — VRAM reserved for STT/LLM) |
| Audio Format | WAV, 24kHz, streamed |
| Voices Available | 10 pre-packaged (American English, British English) |
| RAM Usage | ~300 MB |
| License | Apache 2.0 |

**Why Kokoro over alternatives:**
- Piper TTS: faster but sounds flat/robotic — poor for a coaching app where the learner is listening to learn pronunciation
- Coqui XTTS v2: requires GPU, larger, voice cloning is unnecessary here
- Bark (Suno): very realistic but too slow (~3-5 seconds per sentence)
- Kokoro: best balance of quality + speed + lightweight

**Why running on CPU (not GPU):**
- Kokoro's 82M parameters are tiny — CPU handles it fine at ~500ms latency
- All 4 GB VRAM is needed for STT + LLM; TTS running on CPU prevents VRAM contention

**Audio Playback:**
- Kokoro generates audio as a NumPy array
- `sounddevice` library plays it directly through the default audio output device
- Playback is non-blocking — session manager logs data while audio plays

---

### 3.4 Session Data Storage: `SQLite` + `JSON`

**What it does:** Saves everything that happens in a session — who said what, when, how long pauses were, what filler words were used — so the AI can analyze it later.

Think of it as a detailed transcript notebook that also logs timestamps and speech quality notes in the margins.

#### Tool Selected: `SQLite` (built into Python)

| Property | Value |
|---|---|
| Library | `sqlite3` (Python standard library — no install needed) |
| Storage Type | Local file on disk (`~\AI Coach\sessions.db`) |
| RAM Usage | ~5 MB (minimal) |
| ACID Compliant | Yes (no data loss on crash) |
| Query Language | Full SQL |

**Database Schema Design:**

```
TABLE: sessions
  - session_id       TEXT  PRIMARY KEY  (UUID)
  - scenario_name    TEXT               (e.g., "coffee_shop")
  - difficulty       TEXT               (beginner/intermediate/advanced)
  - started_at       DATETIME
  - ended_at         DATETIME
  - total_turns      INTEGER
  - fluency_score    REAL               (0.0 - 10.0, filled after analysis)
  - feedback_json    TEXT               (full JSON feedback report)

TABLE: utterances
  - utterance_id     INTEGER  PRIMARY KEY AUTOINCREMENT
  - session_id       TEXT     FOREIGN KEY → sessions.session_id
  - speaker          TEXT               ("user" or "ai")
  - turn_number      INTEGER
  - raw_text         TEXT               (exact transcription)
  - started_at       REAL               (Unix timestamp, ms precision)
  - ended_at         REAL
  - duration_sec     REAL
  - pause_before_sec REAL               (silence gap before this utterance)
  - word_timestamps  TEXT               (JSON array of {word, start, end})
  - filler_words     TEXT               (JSON array: ["uh", "um", ...])
  - filler_count     INTEGER
```

**Why SQLite over plain JSON files:**
- JSON files cannot be queried — finding all sessions from last week requires loading all files
- SQLite supports SQL queries: `SELECT AVG(fluency_score) FROM sessions WHERE scenario_name = 'job_interview'`
- ACID compliance means no corrupted data even if the app crashes mid-session
- Built into Python — zero additional dependencies

---

## 4. Full System Architecture

```
╔══════════════════════════════════════════════════════════════════════╗
║                    CONVERSATIONAL ENGLISH COACH                       ║
║                    Complete System Architecture                       ║
╚══════════════════════════════════════════════════════════════════════╝

  ┌─────────────────────┐
  │   USER'S MICROPHONE  │
  │  (16kHz, 16-bit mono)│
  └──────────┬──────────┘
             │ raw audio stream (continuous)
             ▼
  ┌─────────────────────────────────────────────────────┐
  │                  stt_engine.py                       │
  │                                                      │
  │   ┌─────────────────┐    ┌─────────────────────┐    │
  │   │   Silero VAD    │───▶│  Audio Frame Buffer  │    │
  │   │ (speech detect) │    │  (accumulates audio) │    │
  │   └─────────────────┘    └──────────┬──────────┘    │
  │                                     │ on silence (800ms)│
  │                                     ▼                │
  │   ┌────────────────────────────────────────────┐    │
  │   │         faster-whisper (medium, INT8)       │    │
  │   │    GPU: RTX 3050 · ~1.5GB VRAM · ~400ms    │    │
  │   │    Output: text + word-level timestamps     │    │
  │   └────────────────────────────────────────────┘    │
  └──────────────────────┬──────────────────────────────┘
                         │ TranscriptResult(text, word_timestamps)
                         ▼
  ┌─────────────────────────────────────────────────────┐
  │              Post-Processor (in main.py)             │
  │                                                      │
  │  • Detects filler words: "uh", "um", "like", "you   │
  │    know", "basically", "actually" (configurable list)│
  │  • Calculates pause before this utterance            │
  │  • Computes words-per-minute speaking rate           │
  │  • Writes utterance record to SQLite                 │
  └──────────────────────┬──────────────────────────────┘
                         │ clean text + analytics dict
                         ▼
  ┌─────────────────────────────────────────────────────┐
  │                  llm_engine.py                       │
  │                                                      │
  │   Ollama REST API: POST http://localhost:11434       │
  │   Model: qwen3:4b (Q4_K_M) · ~2.5GB VRAM           │
  │   Speed: 35-40 tokens/sec on RTX 3050               │
  │                                                      │
  │   Request body:                                      │
  │   {                                                  │
  │     "model": "qwen3:4b",                            │
  │     "messages": [system_prompt, ...history,          │
  │                  current_user_turn],                 │
  │     "stream": true,                                  │
  │     "options": {"temperature": 0.8, "num_ctx": 4096}│
  │   }                                                  │
  │                                                      │
  │   Response: streamed token by token                  │
  └──────────────────────┬──────────────────────────────┘
                         │ AI response text
                         ▼
  ┌─────────────────────────────────────────────────────┐
  │                  tts_engine.py                       │
  │                                                      │
  │   Kokoro 82M · CPU · ~300MB RAM · ~500ms latency    │
  │   Voice: "af_heart" (American Female, warm tone)    │
  │   Output: WAV audio array → sounddevice playback    │
  └──────────────────────┬──────────────────────────────┘
                         │ audio output
                         ▼
  ┌─────────────────────────────────────────────────────┐
  │            USER'S SPEAKERS / HEADPHONES               │
  └──────────────────────────────────────────────────────┘

  ═══════════════════════ PARALLEL WRITES ═══════════════════════
  Every turn → session_manager.py → sessions.db (SQLite)
  Every turn → in-memory conversation history list (for LLM context)

  ═══════════════════════ SESSION END ═══════════════════════════
  User says stop keyword → main.py detects → session ends →
  analyzer.py reads full session from SQLite →
  sends to Qwen3 4B for evaluation →
  writes structured JSON report → prints to terminal
```

---

## 5. Detailed File-by-File Specification

### 5.1 `config.py` — Configuration Constants

**Purpose:** Single source of truth for all configurable values. No magic numbers anywhere else in the codebase.

**Contents:**
```python
# ── Paths ──────────────────────────────────────────────
DATABASE_PATH = "sessions.db"
SCENARIOS_DIR = "scenarios/"
LOGS_DIR = "logs/"

# ── STT Settings ───────────────────────────────────────
WHISPER_MODEL_SIZE = "medium"        # "tiny", "base", "small", "medium", "large-v3-turbo"
WHISPER_DEVICE = "cuda"              # "cuda" for GPU, "cpu" for CPU-only
WHISPER_COMPUTE_TYPE = "int8_float16"  # Best for 4GB VRAM cards
WHISPER_LANGUAGE = "en"
VAD_THRESHOLD = 0.5                  # Silero VAD sensitivity (0.0-1.0)
VAD_SILENCE_DURATION_MS = 800        # ms of silence before utterance ends
SAMPLE_RATE = 16000                  # Hz

# ── LLM Settings ───────────────────────────────────────
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3:4b"
LLM_TEMPERATURE = 0.8
LLM_MAX_TOKENS = 200                 # Limits response length (2-3 sentences)
LLM_NUM_CTX = 4096                   # Context window per API call (not global)

# ── TTS Settings ───────────────────────────────────────
KOKORO_VOICE = "af_heart"
KOKORO_SPEED = 1.0

# ── Conversation Control ────────────────────────────────
STOP_KEYWORDS = ["end session", "stop session", "i'm done", "exit", "quit"]
MAX_SESSION_TURNS = 50

# ── Analysis Settings ──────────────────────────────────
FILLER_WORDS = ["uh", "um", "like", "you know", "basically",
                "actually", "literally", "kind of", "sort of"]
LONG_PAUSE_THRESHOLD_SEC = 2.0       # Pause > 2s flagged in report
```

---

### 5.2 `session_manager.py` — Database Layer

**Purpose:** All SQLite read/write operations. The rest of the codebase never touches SQL directly.

**Class: `SessionManager`**

| Method | Input | Output | Description |
|---|---|---|---|
| `__init__()` | — | — | Opens DB connection, runs `CREATE TABLE IF NOT EXISTS` |
| `start_session(scenario, difficulty)` | str, str | `session_id` (UUID str) | Inserts new row into `sessions` table, returns UUID |
| `end_session(session_id)` | str | — | Sets `ended_at` timestamp |
| `log_utterance(session_id, speaker, turn, text, timestamps, pause, fillers)` | multiple | — | Inserts one row into `utterances` table |
| `get_full_session(session_id)` | str | dict | Returns session metadata + all utterances as Python dict |
| `save_feedback(session_id, score, feedback_json)` | str, float, dict | — | Updates `sessions` row with analysis results |
| `list_sessions()` | — | list[dict] | Returns summary of all past sessions (for history view) |
| `close()` | — | — | Commits and closes DB connection |

---

### 5.3 `stt_engine.py` — Speech-to-Text Pipeline

**Purpose:** Captures microphone input, runs VAD to detect speech boundaries, transcribes with faster-whisper.

**Class: `STTEngine`**

| Method | Description |
|---|---|
| `__init__()` | Loads faster-whisper model (`medium`, INT8) to GPU. Initializes Silero VAD. Opens microphone stream via `sounddevice`. |
| `listen_and_transcribe()` | Blocking call. Returns when user finishes speaking. Returns `TranscriptResult`. |
| `_vad_callback(audio_chunk)` | Internal — processes each 30ms audio chunk through Silero VAD |
| `_transcribe(audio_buffer)` | Internal — sends audio buffer to faster-whisper, returns text + word timestamps |
| `close()` | Closes microphone stream |

**`TranscriptResult` dataclass:**
```python
@dataclass
class TranscriptResult:
    text: str                          # Full transcribed text
    word_timestamps: list[dict]        # [{word, start, end}, ...]
    duration_sec: float                # How long the user spoke
    speech_start: float                # Unix timestamp
    speech_end: float                  # Unix timestamp
```

**Audio Pipeline Detail:**
```
sounddevice InputStream (16kHz, 16-bit mono)
    → queue of 30ms audio chunks
    → Silero VAD evaluates each chunk
    → if VAD score > threshold (0.5):
        → add to speech_buffer
    → if VAD score < threshold for 800ms:
        → speech complete → send buffer to Whisper
    → faster-whisper transcribes
    → returns TranscriptResult
```

---

### 5.4 `llm_engine.py` — AI Conversation Brain

**Purpose:** Manages the conversation with the Ollama-hosted LLM. Maintains history, builds prompts, handles streaming responses.

**Class: `LLMEngine`**

| Method | Input | Output | Description |
|---|---|---|---|
| `__init__(scenario)` | `Scenario` object | — | Builds system prompt from scenario config. Initializes empty conversation history list. |
| `get_response(user_text)` | str | str | Appends user message to history. Calls Ollama API (streaming). Returns complete AI response string. |
| `_build_system_prompt(scenario)` | `Scenario` | str | Constructs the detailed system prompt (persona, rules, vocabulary targets) |
| `reset()` | — | — | Clears conversation history (new session) |
| `get_history()` | — | list[dict] | Returns full conversation history |

**System Prompt Template:**
```
You are [PERSONA]. [SCENARIO DESCRIPTION].

Rules:
1. Keep responses to 2-3 sentences maximum
2. Stay fully in character — do not break character to give grammar lessons
3. If the user makes a grammar error, respond naturally as your character would
4. Use vocabulary from this list when natural: [VOCABULARY_LIST]
5. Difficulty level: [DIFFICULTY] — adjust your language complexity accordingly
6. If you hear any of these words: "end session", "stop", "I'm done" — say a
   natural goodbye in character and add [SESSION_END] at the very end.

Opening line: [OPENING_LINE]
```

**Ollama API Call Structure:**
```python
POST http://localhost:11434/api/chat
{
    "model": "qwen3:4b",
    "messages": [
        {"role": "system", "content": system_prompt},
        {"role": "assistant", "content": opening_line},  # scenario opener
        {"role": "user", "content": "Hi, can I get a latte?"},
        {"role": "assistant", "content": "Of course! What size?"},
        ...current turn...
    ],
    "stream": true,
    "options": {
        "temperature": 0.8,
        "num_predict": 200,
        "num_ctx": 4096
    }
}
```

---

### 5.5 `tts_engine.py` — Text-to-Speech

**Purpose:** Converts AI response text to spoken audio and plays it.

**Class: `TTSEngine`**

| Method | Input | Output | Description |
|---|---|---|---|
| `__init__()` | — | — | Loads Kokoro model and voice pack into RAM |
| `speak(text)` | str | float | Synthesizes audio, plays through speakers. Returns playback duration in seconds. |
| `speak_async(text)` | str | `Thread` | Non-blocking version — returns immediately, plays in background thread |
| `close()` | — | — | Releases audio device |

**Audio Flow:**
```
input text string
    → Kokoro model (CPU, 82M params)
    → generates audio as numpy float32 array (24kHz)
    → sounddevice.play(audio_array, samplerate=24000)
    → blocks until playback complete (or async)
```

---

### 5.6 `main.py` — Core Conversation Loop

**Purpose:** The entry point and orchestrator. Ties all engines together into the conversation pipeline.

**Startup Flow:**
```
1. Parse command-line arguments (--scenario, --difficulty)
2. Load scenario config from scenarios/ directory
3. Initialize SessionManager → start_session()
4. Initialize STTEngine (loads Whisper model to GPU)
5. Initialize LLMEngine (loads scenario, builds system prompt)
6. Initialize TTSEngine (loads Kokoro)
7. Print session header to terminal
8. TTS speaks the scenario's opening line
9. → Enter main conversation loop
```

**Main Conversation Loop:**
```python
while session_active:
    # STEP 1: Listen
    result = stt.listen_and_transcribe()
    
    # STEP 2: Check for stop keywords
    if any(kw in result.text.lower() for kw in STOP_KEYWORDS):
        session_active = False
        break
    
    # STEP 3: Post-process transcript
    fillers = detect_fillers(result.text)
    pause_before = result.speech_start - last_speech_end
    
    # STEP 4: Log user utterance to DB
    session_manager.log_utterance(
        session_id, "user", turn_number, result.text,
        result.word_timestamps, pause_before, fillers
    )
    
    # STEP 5: Get AI response
    print(f"\n[AI thinking...]")
    ai_response = llm.get_response(result.text)
    
    # STEP 6: Check if AI signaled session end
    if "[SESSION_END]" in ai_response:
        ai_response = ai_response.replace("[SESSION_END]", "").strip()
        session_active = False
    
    # STEP 7: Log AI utterance
    session_manager.log_utterance(
        session_id, "ai", turn_number, ai_response,
        [], 0, []
    )
    
    # STEP 8: Speak AI response
    tts.speak(ai_response)
    last_speech_end = time.time()
    turn_number += 1

# After loop: trigger analysis
analyzer.analyze_session(session_id)
```

---

### 5.7 `analyzer.py` — Post-Session Feedback Engine

**Purpose:** After a session ends, reads the full session from SQLite and uses the LLM to generate a structured feedback report.

**Class: `Analyzer`**

| Method | Input | Output | Description |
|---|---|---|---|
| `analyze_session(session_id)` | str | dict | Main method — orchestrates full analysis |
| `_compute_metrics(utterances)` | list | dict | Pure Python stats — no LLM needed. Calculates: WPM, total filler count, avg pause, longest pause, total speaking time |
| `_llm_evaluate(session_text, metrics)` | str, dict | dict | Sends full session + metrics to LLM. Returns structured JSON feedback. |
| `_format_report(metrics, llm_feedback)` | dict, dict | str | Formats final printable report |
| `save_and_display(session_id, report)` | str, dict | — | Saves to DB and prints to terminal |

**Feedback Report Structure (JSON):**
```json
{
  "session_id": "uuid-here",
  "scenario": "coffee_shop",
  "difficulty": "beginner",
  "duration_minutes": 4.5,
  "total_user_turns": 8,
  "fluency_score": 7.2,
  "metrics": {
    "words_per_minute": 112,
    "total_filler_words": 6,
    "filler_breakdown": {"uh": 3, "um": 2, "like": 1},
    "avg_pause_sec": 1.1,
    "longest_pause_sec": 3.4,
    "total_speaking_time_sec": 87
  },
  "grammar_issues": [
    {
      "original": "I am go to the shop",
      "corrected": "I am going to the shop",
      "rule": "Present continuous tense: use verb+ing after 'am/is/are'"
    }
  ],
  "vocabulary_used": ["latte", "oat milk", "takeaway"],
  "vocabulary_missed": ["decaf", "barista", "americano"],
  "strengths": [
    "Good sentence variety",
    "Natural use of polite phrases"
  ],
  "improvement_tips": [
    "Reduce filler word 'uh' — try pausing silently instead",
    "Practice past tense verb forms (went, said, bought)"
  ]
}
```

---

### 5.8 `scenarios/` — Role-Play Scenario Configs

**Purpose:** JSON files that define each practice scenario. Easy to add new scenarios without changing any code.

**Schema for each scenario JSON:**
```json
{
  "name": "coffee_shop",
  "display_name": "Ordering at a Coffee Shop",
  "difficulty": "beginner",
  "description": "Practice ordering drinks and food at a café",
  "ai_persona": "You are Alex, a friendly barista at a busy coffee shop in London.",
  "opening_line": "Hi there! Welcome to Brew & Co. What can I get started for you today?",
  "target_vocabulary": [
    "latte", "cappuccino", "americano", "oat milk", "decaf",
    "takeaway", "for here", "medium", "large", "pastry"
  ],
  "duration_target_minutes": 5,
  "evaluation_focus": ["polite requests", "numbers and sizes", "confirming orders"]
}
```

**Planned Scenarios (v1.0):**

| File | Scenario | Difficulty | Focus |
|---|---|---|---|
| `coffee_shop.json` | Ordering at a café | Beginner | Requests, numbers, polite language |
| `job_interview.json` | Mock job interview | Intermediate | Professional language, self-description |
| `tech_debate.json` | Technology debate | Advanced | Argumentation, complex vocabulary |
| `hotel_checkin.json` | Hotel check-in | Beginner | Travel vocabulary, questions |
| `doctor_visit.json` | Doctor's appointment | Intermediate | Medical vocabulary, describing symptoms |

---

## 6. Implementation Phases & Timeline

### Phase 1: Foundation (Day 1)
**Goal:** Project runs without crashing, data layer works.

| Task | File(s) | Time Estimate |
|---|---|---|
| Create project directory structure | folders | 10 min |
| Write `requirements.txt` | `requirements.txt` | 10 min |
| Write `config.py` | `config.py` | 20 min |
| Implement `SessionManager` class | `session_manager.py` | 1.5 hours |
| Write unit tests for `SessionManager` | `tests/test_session_manager.py` | 30 min |
| Create 3 scenario JSON files | `scenarios/` | 30 min |

**Deliverable:** `python -m pytest tests/test_session_manager.py` passes all tests.

---

### Phase 2: Speech-to-Text Pipeline (Day 2)
**Goal:** User can speak and see their words transcribed in the terminal.

| Task | File(s) | Time Estimate |
|---|---|---|
| Implement `STTEngine.__init__()` (load models) | `stt_engine.py` | 45 min |
| Implement VAD callback + audio buffering | `stt_engine.py` | 1 hour |
| Implement faster-whisper transcription | `stt_engine.py` | 45 min |
| Implement filler word detection | `main.py` (post-processor) | 30 min |
| Manual test: speak → see transcript | — | 30 min |

**Deliverable:** Running `python stt_engine.py` shows live transcription of speech.

---

### Phase 3: AI Conversation Engine (Day 3)
**Goal:** Typed messages get AI replies via Ollama.

| Task | File(s) | Time Estimate |
|---|---|---|
| Install & verify Ollama is running | Ollama app | 20 min |
| Pull `qwen3:4b` model | Terminal `ollama pull qwen3:4b` | varies (download) |
| Implement `LLMEngine` class | `llm_engine.py` | 1.5 hours |
| Implement system prompt builder | `llm_engine.py` | 45 min |
| Write Ollama connectivity test | `tests/test_llm_connection.py` | 20 min |

**Deliverable:** `python llm_engine.py` shows a text-based conversation in the terminal.

---

### Phase 4: Text-to-Speech (Day 4)
**Goal:** AI responses are spoken aloud.

| Task | File(s) | Time Estimate |
|---|---|---|
| Implement `TTSEngine` class | `tts_engine.py` | 1 hour |
| Test Kokoro voice quality | `tts_engine.py` | 30 min |
| Test audio device integration | — | 20 min |

**Deliverable:** Running `python tts_engine.py` speaks a test sentence aloud.

---

### Phase 5: Full Conversation Loop (Day 5)
**Goal:** End-to-end pipeline works: speak → transcribe → AI reply → voice out.

| Task | File(s) | Time Estimate |
|---|---|---|
| Implement main conversation loop | `main.py` | 2 hours |
| Implement session start/end logic | `main.py` | 45 min |
| Implement stop keyword detection | `main.py` | 20 min |
| Implement CLI argument parsing | `main.py` | 30 min |
| End-to-end manual test (coffee shop) | — | 1 hour |

**Deliverable:** Full 3-4 exchange conversation works with voice in and voice out.

---

### Phase 6: Analysis & Feedback (Day 6)
**Goal:** Post-session report is generated and printed.

| Task | File(s) | Time Estimate |
|---|---|---|
| Implement `_compute_metrics()` | `analyzer.py` | 45 min |
| Implement `_llm_evaluate()` | `analyzer.py` | 1 hour |
| Implement report formatter | `analyzer.py` | 45 min |
| Test feedback quality on sample session | — | 30 min |

**Deliverable:** After a test session, a formatted feedback report is printed and saved to DB.

---

### Phase 7: Polish & Documentation (Day 7)
**Goal:** System is user-friendly and ready for regular use.

| Task | File(s) | Time Estimate |
|---|---|---|
| Write `setup_guide.md` | `setup_guide.md` | 1 hour |
| Add error handling (Ollama offline, mic not found) | all engines | 1 hour |
| Add logging to `logs/` directory | all engines | 30 min |
| Final end-to-end test (all 3 scenarios) | — | 1 hour |

---

## 7. Complete Dependency List (`requirements.txt`)

```
# Speech-to-Text
faster-whisper==1.1.0       # Optimized Whisper inference
silero-vad==5.1.2           # Voice activity detection
sounddevice==0.5.1          # Microphone capture + audio playback
numpy==1.26.4               # Audio array processing

# Text-to-Speech
kokoro==0.9.4               # Kokoro 82M TTS

# Utilities
requests==2.32.3            # HTTP calls to Ollama REST API
uuid                        # Session ID generation (stdlib)
sqlite3                     # Database (stdlib)
dataclasses                 # TranscriptResult etc (stdlib)

# Testing
pytest==8.3.2
```

**External dependencies (not pip):**
- **Ollama** — downloaded from https://ollama.ai/download (Windows installer, ~50 MB)
- **CUDA Toolkit** — required for GPU inference (whisper runs on CUDA). User needs CUDA 12.x matching their NVIDIA driver.

---

## 8. Risk Register & Mitigation

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| VRAM overflow (STT + LLM simultaneous) | Low | High | Pipeline is sequential — STT completes before LLM starts. Peak VRAM ≤ 2.5GB. |
| Ollama not running when app starts | Medium | High | `llm_engine.py` checks Ollama health endpoint on startup and prints clear error message |
| Microphone not detected | Medium | High | `stt_engine.py` lists available devices and asks user to pick one |
| Kokoro TTS incompatible Python version | Medium | Medium | `setup_guide.md` warns Python 3.13+ is incompatible. Recommends 3.11. |
| Indian accent recognition errors | High | Medium | `medium` model handles Indian English reasonably. User can swap to `large-v3-turbo` if VRAM allows. |
| OneDrive path with spaces causes issues | Low | Low | All paths use `pathlib.Path` — handles spaces and Unicode correctly |
| Qwen3 4B gives out-of-character responses | Low | Medium | System prompt includes strict role-play rules. Temperature 0.8 keeps responses creative but bounded |

---

## 9. Project Directory Structure (Final)

```
AI Coach(English)/
│
├── main.py                  ← Entry point, conversation loop
├── config.py                ← All configurable constants
├── stt_engine.py            ← Speech-to-Text (Whisper + VAD)
├── llm_engine.py            ← LLM conversation (Ollama)
├── tts_engine.py            ← Text-to-Speech (Kokoro)
├── session_manager.py       ← SQLite database layer
├── analyzer.py              ← Post-session analysis & feedback
├── requirements.txt         ← Python dependencies
├── setup_guide.md           ← Installation instructions
│
├── scenarios/               ← Role-play scenario configs
│   ├── coffee_shop.json
│   ├── job_interview.json
│   ├── tech_debate.json
│   ├── hotel_checkin.json
│   └── doctor_visit.json
│
├── sessions.db              ← SQLite database (auto-created on first run)
│
├── logs/                    ← Debug logs (auto-created)
│   └── session_YYYY-MM-DD.log
│
└── tests/                   ← Automated tests
    ├── test_session_manager.py
    ├── test_scenarios.py
    └── test_llm_connection.py
```

---

## 10. Verification Plan

### 10.1 Automated Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Test 1: Database read/write
python -m pytest tests/test_session_manager.py -v
# Verifies: session creation, utterance logging, feedback saving, retrieval

# Test 2: Scenario config loading
python -m pytest tests/test_scenarios.py -v
# Verifies: all JSON files parse correctly, required fields present

# Test 3: Ollama connectivity
python -m pytest tests/test_llm_connection.py -v
# Verifies: Ollama is running, qwen3:4b is available, returns a valid response
```

### 10.2 Manual End-to-End Tests

**Test A — Microphone & Transcription:**
```
Run: python stt_engine.py
Speak: "Hello, my name is Dhruv and I am testing the microphone."
Expected: Exact or near-exact transcription appears in terminal within 1 second
```

**Test B — Full Conversation Loop:**
```
Run: python main.py --scenario coffee_shop
Action: Have a 3-4 exchange conversation
Expected:
  - AI speaks opening line within 3 seconds of startup
  - Each user turn is transcribed correctly
  - AI responds in character within 2 seconds
  - AI voice sounds natural
  - Session is saved to sessions.db
```

**Test C — Session End & Feedback:**
```
Continue from Test B
Action: Say "end session"
Expected:
  - AI says a natural goodbye
  - Session ends gracefully
  - Feedback report appears within 30 seconds
  - Fluency score, grammar issues, filler word count all present
  - sessions.db shows completed session with feedback_json populated
```

**Test D — VRAM Stress Check:**
```
Action: Open Windows Task Manager → Performance → GPU tab
During a full conversation session, observe VRAM usage
Expected: VRAM usage stays below 3.5 GB at all times
```

---

## 11. How to Run (Quick Reference)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start Ollama (run once, stays in background)
ollama serve

# 3. Pull the AI model (one-time download, ~2.6 GB)
ollama pull qwen3:4b

# 4. Start a session
python main.py --scenario coffee_shop

# Optional: choose difficulty
python main.py --scenario job_interview --difficulty intermediate

# View past sessions
python main.py --history
```

---

*Document prepared by: AI Engineering · March 2026*  
*Status: Approved for implementation · Hardware-validated for RTX 3050 (4GB VRAM)*
