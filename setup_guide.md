# AI English Coach — Setup Guide v2.0
**Hardware:** RTX 3050 (4GB VRAM) · Ryzen 5 · Windows 11 · 16GB RAM

---

## Step 1 — Verify Python Version

```powershell
python --version
```

✅ Need: Python **3.9, 3.10, 3.11, or 3.12** — NOT 3.13+

→ If wrong version: https://www.python.org/downloads/release/python-3119/
→ During install: ✅ check **"Add Python to PATH"**

---

## Step 2 — Verify CUDA (GPU Driver)

```powershell
nvidia-smi
```

✅ If you see your GPU name + driver version → CUDA is ready
❌ If error → download CUDA 12.x: https://developer.nvidia.com/cuda-downloads

---

## Step 3 — Install Ollama (AI Brain Runner)

1. Download from: https://ollama.ai/download → click **"Download for Windows"**
2. Run the installer
3. Ollama appears in your taskbar (near the clock) when running

Verify:
```powershell
ollama --version
```

---

## Step 4 — Download the AI Model (~2.6 GB)

```powershell
ollama pull qwen3:4b
```

Wait for the progress bar to complete.

---

## Step 5 — Install Python Libraries (~600MB + CrisperWhisper ~3GB)

```powershell
cd "C:\Users\dhruv\OneDrive\Documents\AntiGravity\AI Coach(English)"
pip install -r requirements.txt
```

> ⚠️ This downloads CrisperWhisper (~3GB model) + all libraries. Allow 10-20 minutes.

### If CrisperWhisper fails to install:
Open `config.py` and change:
```python
STT_ENGINE = "crisper"   →   STT_ENGINE = "whisper"
```
This activates the faster-whisper fallback automatically.

---

## Step 6 — Run Tests

Make sure Ollama is running first, then:

```powershell
python -m pytest tests/ -v
```

All tests should pass ✅

---

## Step 7 — Start Your First Session

```powershell
# See all scenarios
python main.py --list

# Beginner: coffee shop
python main.py --scenario coffee_shop

# Intermediate: job interview
python main.py --scenario job_interview --difficulty intermediate

# Advanced: technology debate
python main.py --scenario tech_debate
```

---

## How It Works

1. Engines load (~20-30 seconds first time)
2. AI speaks the opening line in voice
3. 🎤 icon appears — speak your response
4. AI responds (starts speaking within ~1.5 seconds)
5. Continue naturally
6. Say *"end session"* or *"I'm done"* to stop
7. **CEFR feedback report** appears automatically

---

## VRAM Safety (v2.0)

| Phase | VRAM Used | What's Loaded |
|---|---|---|
| Listening | ~2,600 MB | CrisperWhisper + Windows |
| Thinking | ~3,300 MB | Qwen3 4B + Windows |
| Speaking | ~800 MB | Nothing (Kokoro on CPU) |

Models are **never loaded simultaneously** — peak stays safely under 4GB.

---

## Stop Phrases (any of these ends the session)

Natural speech works — you don't have to say it exactly:
- *"end session"*, *"I'm done"*, *"let's stop"*, *"that's enough"*

---

## View Past Sessions + CEFR History

```powershell
python main.py --history
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `❌ Ollama is not running` | Open Ollama from taskbar or run `ollama serve` |
| `❌ Model 'qwen3:4b' not found` | Run `ollama pull qwen3:4b` |
| CrisperWhisper import error | Set `STT_ENGINE = "whisper"` in `config.py` |
| Microphone not found | Windows Settings → Privacy → Microphone → Allow |
| Audio distorted | Windows Settings → Sound → check Output device |
| VRAM out-of-memory crash | Ensure `VRAM_CYCLE_ENABLED = True` in `config.py` |
| Python version error | Use Python 3.9–3.12 (never 3.13+) |
| Tests fail (LLM test) | Start Ollama first, then retry |

---

*AI English Coach v2.0 · March 2026 · RTX 3050 validated*
