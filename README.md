# 🎙️ AI English Coach — Voice-Interactive Role-Play Tutor

An enterprise-grade, voice-interactive AI application designed to practice spoken English in real-world role-play scenarios (Job Interviews, Doctor Visits, Tech Debates, Hotel Check-ins, Coffee Shop interactions). 

The system features real-time Speech-to-Text (STT), conversational LLM back-channeling ("Hmm", "Right", "I see"), Text-to-Speech (TTS), and turn-by-turn **CEFR Grammar & Fluency Assessment** with multi-day weakness persistence.

---

## 🌟 Key Features

* **🎙️ Low-Latency Audio Pipeline**: Speech recognition via `faster-whisper` paired with `Silero VAD` (Voice Activity Detection) for smart speech pause detection.
* **🧠 Human-like Dialogue Engine**: Powered by Ollama (`llama3.2`) with custom system prompts that ban robotic mini-essays and inject natural human fillers.
* **🔊 Natural Speech Synthesis**: High-clarity voice output using `Kokoro 82M` (CPU-optimized speech engine).
* **📊 CEFR Assessment & Weakness Memory**: Evaluates spoken responses turn-by-turn against international CEFR benchmarks (A1–C2) and persists weak grammar points across days (`curriculum_goals`).
* **🔎 Real-Time Web Fact-Checking**: Integrated DuckDuckGo fact-checker to verify user statements during debate scenarios.
* **⚡ VRAM Safety Cycling**: Dynamically cycles models in and out of memory to run safely under 4GB VRAM (NVIDIA RTX 3050).

---

## 🏗️ System Architecture

```text
[ Microphones Input ] 
       │
       ▼
 [ Silero VAD + faster-whisper STT ] ──► (Transcribes Speech to Text)
       │
       ▼
   [ Flask SSE Web Server ]
       │
       ├──► [ Ollama llama3.2 LLM ] ────► (Generates Human-like Dialogue)
       │
       ├──► [ Kokoro TTS Engine ] ─────► (Synthesizes Voice Playback)
       │
       └──► [ SQLite Database ] ────────► (Persists CEFR Metrics & Weakness Memory)
```

---

## 📱 Two Versions Included (PC & Mobile)

1. **PC Version (Offline + Online):**
   * Runs locally on Windows (`web_app.py` + `main.py`).
   * Supports **4 AI Modes**: `hybrid` (Groq + Gemini), `gemini`, `groq`, and `offline` (local Ollama `llama3.2` + Whisper + Kokoro).
2. **Mobile Serverless Version (Zero Server — Android/iOS PWA & APK):**
   * Runs **100% on your phone** via GitHub Pages (`/docs`) or the auto-built Android `.apk`.
   * Stores sessions, 5-Block reports, curriculum goals, second-by-second logs, and your **custom Gemini/Groq API keys** privately on-device (`localStorage`), using the phone's built-in **Web Speech API** (mic & speakers) and calling Gemini/Groq directly (~0.2 MB total!).
   * See [MOBILE_INSTALL_GUIDE.md](MOBILE_INSTALL_GUIDE.md) for 1-tap PWA install or `.apk` download instructions.

---

## 🚀 Getting Started

### 1. Prerequisites
* Python **3.9 – 3.12**
* NVIDIA GPU with CUDA drivers (or CPU mode)
* [Ollama](https://ollama.ai/) installed and running locally

### 2. Pull the AI Model
```bash
ollama pull llama3.2
```

### 3. Installation
```bash
# Clone the repository (Private or Public)
git clone https://github.com/yourusername/ai-english-coach.git
cd ai-english-coach

# Create a virtual environment
python -m venv env
source env/bin/activate  # On Windows: .\env\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Running the Dashboard
```bash
python web_app.py
```
Open your browser and navigate to: **`http://localhost:5000`**

---

## ⚖️ Legal & Privacy Disclaimer

> **Educational Disclaimer**: *AI English Coach is an independent educational practice tool. It is not an officially accredited language testing authority and does not issue certified IELTS or TOEFL qualifications.*

> **Privacy & Audio Processing**: *Voice audio is processed strictly in temporary memory for transcription and is not stored or resold to third parties.*

---

## 👤 Author

Developed as an AI Automation & IT Management project.

* **Tech Stack**: Python, Flask, PyTorch, faster-whisper, Ollama, Kokoro TTS, SQLite, JavaScript, HTML5/CSS3.
