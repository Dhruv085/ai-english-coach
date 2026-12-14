"""
ai_router.py — Unified 4-Mode AI Router (Hybrid, Gemini, Groq, Offline)

Routes chat, analysis, fact-checking, and Socratic Mentor requests to:
  1. hybrid  : Groq for fast live chat (falls back to Gemini), Gemini for heavy analysis/mentor
  2. gemini  : Google Gemini Flash for everything
  3. groq    : Groq for everything (falls back to Gemini if key missing or token limit hit)
  4. offline : Local Ollama (PC-only mode)
"""

import json
import logging
import requests
import config

logger = logging.getLogger(__name__)

# Runtime overrides (updated via /api/ai_mode or BYOK settings)
CURRENT_MODE = config.AI_MODE
BYOK_GEMINI_KEY = ""
BYOK_GROQ_KEY = ""


def get_mode() -> str:
    return CURRENT_MODE


def set_mode(mode: str, gemini_key: str = "", groq_key: str = ""):
    global CURRENT_MODE, BYOK_GEMINI_KEY, BYOK_GROQ_KEY
    if mode in ("hybrid", "gemini", "groq", "offline"):
        CURRENT_MODE = mode
    if gemini_key is not None:
        BYOK_GEMINI_KEY = gemini_key.strip()
    if groq_key is not None:
        BYOK_GROQ_KEY = groq_key.strip()
    logger.info("[AI_ROUTER] Mode set to '%s'", CURRENT_MODE)


def _get_gemini_key() -> str:
    return BYOK_GEMINI_KEY or config.GEMINI_API_KEY


def _get_groq_key() -> str:
    return BYOK_GROQ_KEY or config.GROQ_API_KEY


def _call_gemini(messages: list[dict], temperature: float, max_tokens: int) -> str:
    key = _get_gemini_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    system_parts = []
    contents = []
    for m in messages:
        role = m.get("role", "user")
        text = m.get("content", "")
        if role == "system":
            system_parts.append({"text": text})
        else:
            gemini_role = "model" if role == "assistant" else "user"
            contents.append({"role": gemini_role, "parts": [{"text": text}]})

    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    if system_parts:
        payload["systemInstruction"] = {"parts": system_parts}

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent?key={key}"
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def _call_groq(messages: list[dict], temperature: float, max_tokens: int) -> str:
    key = _get_groq_key()
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    r = requests.post(url, headers=headers, json=payload, timeout=45)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def _call_ollama(messages: list[dict], model: str, temperature: float, max_tokens: int, num_ctx: int) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "keep_alive": "10m",
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            "num_ctx": num_ctx,
        },
    }
    r = requests.post(config.OLLAMA_CHAT_URL, json=payload, timeout=90)
    if r.status_code == 404 and model != config.OLLAMA_MODEL:
        payload["model"] = config.OLLAMA_MODEL
        r = requests.post(config.OLLAMA_CHAT_URL, json=payload, timeout=90)
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def generate_text(
    messages: list[dict],
    task_type: str = "chat",
    temperature: float = 0.7,
    max_tokens: int = 1024,
    num_ctx: int = 4096,
    ollama_model: str = None,
) -> str:
    """
    Unified non-streaming text generation across all 4 modes.
    task_type: 'chat' (fast turns) or 'analysis' (5-block, fact-check, mentor).
    """
    import time
    from profiler import SessionTimelineLogger
    t0 = time.perf_counter()
    mode = CURRENT_MODE
    model_name = ollama_model or config.OLLAMA_MODEL
    net_tag = "OFFLINE: OLLAMA" if mode == "offline" else f"ONLINE: {mode.upper()}"
    print(f"[{time.strftime('%H:%M:%S')}] [{net_tag}] task={task_type} -> sending request...", flush=True)
    SessionTimelineLogger.log(net_tag, f"task={task_type} -> sending request")

    try:
        if mode == "offline":
            res = _call_ollama(messages, model_name, temperature, max_tokens, num_ctx)
        elif mode == "gemini":
            res = _call_gemini(messages, temperature, max_tokens)
        elif mode == "groq":
            try:
                res = _call_groq(messages, temperature, max_tokens)
            except Exception as e:
                logger.warning("[AI_ROUTER] Groq failed (%s), falling back to Gemini...", e)
                res = _call_gemini(messages, temperature, max_tokens)
        else:
            # Default: hybrid
            if task_type == "chat":
                if _get_groq_key():
                    try:
                        res = _call_groq(messages, temperature, max_tokens)
                    except Exception as e:
                        logger.warning("[AI_ROUTER] Hybrid Groq chat failed (%s), falling back to Gemini...", e)
                        res = _call_gemini(messages, temperature, max_tokens)
                else:
                    res = _call_gemini(messages, temperature, max_tokens)
            else:
                if _get_gemini_key():
                    res = _call_gemini(messages, temperature, max_tokens)
                else:
                    res = _call_groq(messages, temperature, max_tokens)

        elapsed = time.perf_counter() - t0
        print(f"[{time.strftime('%H:%M:%S')}] [AI_ROUTER] Response received in {elapsed:.2f}s", flush=True)
        logger.info("[AI_ROUTER] %s (%s) completed in %.2fs", mode, task_type, elapsed)
        return res
    except Exception as e:
        elapsed = time.perf_counter() - t0
        print(f"[{time.strftime('%H:%M:%S')}] [AI_ROUTER] FAILED after {elapsed:.2f}s: {e}", flush=True)
        raise
