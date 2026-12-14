# Manually Starting & Managing the AI Workflow

This guide comprehensively details how to manually run the AI English Coach dashboard utilizing your own local terminal, and what to do if the AI processes freeze.

## 1. Starting the Application
The application uses a Flask web-server heavily intertwined heavily with your Python virtual environment. Because of this, it requires the explicit environmental `python.exe` to run.

**Terminal Command:**
Open Windows PowerShell inside your main project directory (`c:\Users\dhruv\OneDrive\Documents\AntiGravity\AI Coach(English)`) and execute the following line:

```powershell
.\env\Scripts\python.exe web_app.py
```

## 2. Accessing the Dashboard
Once the terminal outputs that the server is active (and displays `* Serving Flask app`), open any modern web browser (Chrome, Edge, Brave) and proceed to your localized host link:

**Local Network Link:** [http://localhost:5000](http://localhost:5000)

## 3. The Emergency Kill Switch (Troubleshooting)
Because the application simultaneously runs multiple independent asynchronous worker threads (The Text-to-Speech playback loop, the continuous VAD Microphone loop, and the LLM generation loop), simply pressing standard keyboard shortcuts on the terminal sometimes fails to cleanly pull the plug entirely. 

If the AI becomes locked in a "speaking" feedback loop, or the microphone refuses to turn off:
.\env\Scripts\python.exe web_app.py
**The Standard Stop:**
In the terminal where the server is currently running:
- Press `CTRL + C` on your keyboard (You may need to hit it rapidly twice in a row).

**The Aggressive Kill Switch:**
If the standard keybind fails and the AI keeps operating, you must forcefully flush your active system memory. 
Open a *new* separate PowerShell window and execute this command:

```powershell
taskkill /F /IM python.exe
```

*Why this works:* This acts as an immediate Operating System override. It instantly destroys all Python processes currently eating up background memory without waiting for safe-shutdown procedures. Use this if the text-to-voice engine begins skipping continuously or goes totally rogue.
