"""
config.py â€” Single source of truth for all configurable constants.
Version 2.0 â€” Updated with VRAM cycling, CrisperWhisper, streaming,
fuzzy stop keywords, and CEFR feedback settings.

Rule: Change values HERE only. All other files import from this file.
Hardware target: NVIDIA RTX 3050 (4GB VRAM), Ryzen 5, 16GB RAM.
"""

import os
from pathlib import Path

# ── Project Root ─────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent

# Load .env file if present (zero external dependencies)
_env_path = BASE_DIR / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

# ── AI Mode & Cloud APIs (4 Modes: hybrid | gemini | groq | offline) ─────────
# Default: "hybrid" (Online). Use "offline" for PC-only local Ollama.
AI_MODE        = os.environ.get("AI_MODE", "hybrid").lower()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GROQ_API_KEY   = os.environ.get("GROQ_API_KEY", "")
GEMINI_MODEL   = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
GROQ_MODEL     = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

# â”€â”€ File Paths â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
DATABASE_PATH  = BASE_DIR / "sessions.db"
SCENARIOS_DIR  = BASE_DIR / "scenarios"
LOGS_DIR       = BASE_DIR / "logs"

# â”€â”€ STT Engine Selection â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# "crisper" = CrisperWhisper (NOT on PyPI â€” install via git if needed in future)
# "whisper" = faster-whisper medium (ACTIVE â€” stable, well-tested fallback)
# Fallback activated 2026-03-24: crisperwhisper has no PyPI release.
STT_ENGINE = "whisper"

# â”€â”€ CrisperWhisper Settings (primary) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# CrisperWhisper preserves "uh", "um", false starts for accurate filler metrics
CRISPER_DEVICE       = "cuda"           # "cuda" or "cpu"
CRISPER_COMPUTE_TYPE = "float16"        # float16 on GPU for RTX 3050
CRISPER_LANGUAGE     = "en"
CRISPER_VRAM_MB      = 1800            # Approx VRAM used when loaded

# â”€â”€ faster-whisper Fallback Settings â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
WHISPER_MODEL_SIZE   = "base.en"
WHISPER_DEVICE       = "cpu"
WHISPER_COMPUTE_TYPE = "int8"
WHISPER_LANGUAGE     = "en"
WHISPER_VRAM_MB      = 500           # Approx VRAM used when loaded

# Initial prompt teaches Whisper to expect Indian-accented English.
# This significantly improves transcription accuracy for Indian speakers.
WHISPER_INITIAL_PROMPT = (
    "The speaker has an Indian accent. They are ordering at a coffee shop "
    "or practicing English conversation. Transcribe exactly what is said, "
    "including filler words like 'uh', 'um', 'like', 'you know'."
)
# Initial prompt teaches Whisper to expect Indian-accented English.
# This significantly improves transcription accuracy for Indian speakers.
WHISPER_INITIAL_PROMPT = (
    "The speaker has an Indian accent. They are ordering at a coffee shop "
    "or practicing English conversation. Transcribe exactly what is said, "
    "including filler words like 'uh', 'um', 'like', 'you know'."
)

# â”€â”€ VRAM Cycling â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Prevents OOM by unloading models when not in use.
# NEVER disable in production on 4GB cards.
VRAM_CYCLE_ENABLED = True

# VRAM budget reference (RTX 3050):
#   Windows display overhead : ~800 MB  (always present, not controllable)
#   Safe usable VRAM         : ~3,200 MB
#   CrisperWhisper loaded    : ~1,800 MB  â†’ total ~2,600 MB  âœ…
#   Qwen3 4B loaded          : ~2,500 MB  â†’ total ~3,300 MB  âœ…
#   Both loaded simultaneously: ~5,100 MB âŒ OOM â€” NEVER do this

# â”€â”€ Voice Activity Detection (Silero VAD) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# VAD runs on CPU only â€” does NOT use VRAM
VAD_THRESHOLD           = 0.3    # Lowered from 0.5 â€” laptop mics need more sensitivity
VAD_SILENCE_DURATION_MS = 2000   # ms of silence = speech ended
VAD_MIN_SPEECH_DURATION_MS = 500 # Min 0.5s of speech before sending to Whisper (prevents micro-bursts)
SAMPLE_RATE             = 16000  # Hz
# Silero VAD v5.x accepts EXACTLY ONE chunk size at 16kHz: 512 samples.
# Formula: 512 / 16000 = 0.032s = 32ms. Do NOT change this value.
# 30ms = 480 samples âŒ  |  64ms = 1024 samples âŒ  |  32ms = 512 samples âœ…
AUDIO_CHUNK_MS          = 32    # Must be exactly 32ms at 16kHz for Silero VAD
VAD_CHUNK_SAMPLES       = 512   # Hard constant â€” Silero VAD exact requirement

# â”€â”€ LLM (Ollama) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
OLLAMA_BASE_URL   = "http://localhost:11434"
OLLAMA_HEALTH_URL = f"{OLLAMA_BASE_URL}/api/tags"
OLLAMA_CHAT_URL   = f"{OLLAMA_BASE_URL}/api/chat"
OLLAMA_MODEL      = "llama3.2"
OLLAMA_ANALYZER_MODEL = "llama3.2"
OLLAMA_VRAM_MB    = 2500          # Approx VRAM when loaded

LLM_TEMPERATURE   = 0.8
LLM_MAX_TOKENS    = 2048
LLM_NUM_CTX       = 4096

# â”€â”€ Pipelined TTS Streaming â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# stream2sentence fires TTS the moment LLM generates a complete sentence.
# This cuts perceived latency from ~3.7s to ~1.5s.
STREAM2SENTENCE_MIN_CHARS  = 40   # Min chars before chunk triggers TTS
STREAM2SENTENCE_SPLIT_ON   = [".", "!", "?", ","]  # Clause boundaries

# â”€â”€ Text-to-Speech (Kokoro) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Kokoro runs on CPU â€” uses ZERO VRAM
KOKORO_VOICE  = "af_heart"
KOKORO_SPEED  = 1.15
KOKORO_SAMPLE_RATE = 24000        # Hz

# â”€â”€ Stop Keyword Detection (Fuzzy Matching) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Exact phrases still work. Fuzzy matching catches natural variations.
# e.g. "can we end the session please" â†’ similarity 0.82 â†’ triggers end
#
# âš ï¸ IMPORTANT: Do NOT add single words like 'quit', 'stop', 'exit' here.
# Single words are dangerous â€” they appear as substrings in normal speech.
# Example: 'quit' matches inside 'quite', 'stop' matches inside 'stopwatch'.
# Only use FULL PHRASES that a user would clearly and intentionally say.
STOP_KEYWORDS = [
    "end session",
    "end the session",
    "stop session",
    "stop the session",
    "i'm done",
    "im done",
    "that's enough",
    "thats enough",
    "i want to stop",
    "i want to end",
    "let's stop",
    "lets stop",
]
STOP_KEYWORD_FUZZY_THRESHOLD = 0.80   # 0.0â€“1.0. 0.80 = 80% similar â†’ end
MAX_SESSION_TURNS = 50

# â”€â”€ Post-Processing (Filler Detection) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
FILLER_WORDS = [
    "uh", "um", "like", "you know", "basically", "actually",
    "literally", "kind of", "sort of", "right", "i mean",
    "okay so", "so basically", "anyways"
]
LONG_PAUSE_THRESHOLD_SEC = 2.0

# â”€â”€ CEFR Feedback â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Common European Framework of Reference for Languages
# International standard used by IELTS, Cambridge, etc.
CEFR_ENABLED = True
CEFR_LEVELS  = ["A1", "A2", "B1", "B2", "C1", "C2"]
CEFR_DESCRIPTIONS = {
    "A1": "Beginner â€” basic phrases and expressions",
    "A2": "Elementary â€” simple everyday exchanges",
    "B1": "Intermediate â€” most travel and work situations",
    "B2": "Upper-Intermediate â€” fluent interaction with native speakers",
    "C1": "Advanced â€” flexible and effective language use",
    "C2": "Mastery â€” complete precision and spontaneity",
}

