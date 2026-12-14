# AI English Coach — Step-by-Step Research & Launch Plan

> **Goal:** Launch cleanly on **GitHub** first (with full testing on multiple devices), then package and publish on **Google Play Store (India)** for a small, limited group of users—without scaling headaches or server bills.

---

## Part 1: AI Brain & Cost Research (BYOK vs. Your Free Key)

### 1. Comparing the Options for Limited Users
| Option | How It Works | Free Limits (2026) | How Many Users It Supports | Pros & Cons |
|---|---|---|---|---|
| **A. Your Free Gemini API Key** *(Hosted on a tiny backend)* | You put your own free Google AI Studio key on a free server (e.g., Render/Railway). | **15 RPM** (requests/min)<br>**1,500 RPD** (requests/day)<br>**1M TPM** | **~100–125 sessions/day** total (~12 requests per session), **3–5 users** chatting at the exact same minute. | ✅ Zero setup for testers/users.<br>❌ Never put your key inside app code (must sit on a backend). |
| **B. BYOK (Bring Your Own Key)** | Users paste their own free Gemini key in Settings. | Each user gets **their own** 1,500 RPD. | **Unlimited** users, ₹0 cost to you. | ✅ Zero server/API risk for you.<br>❌ Non-technical Play Store users may find getting an API key confusing. |
| **C. Hybrid (Recommended!)** | App works out-of-the-box with **your free key** (capped for small groups) + an optional **"Use My Own Key"** box in Settings. | 1,500 RPD shared + unlimited if they add their own. | Best for **12–50 Play Store testers & friends**. | ✅ Smooth first impression + safe fallback if your free quota fills up. |

### 2. Free Voice (STT & TTS) for Mobile/Web
- **Groq Whisper Free Tier** is capped at **100 requests/day** (~8–10 sessions/day), which is too small if 15 testers use it daily.
- **Best Free Solution for Mobile/Online Mode:** Use the browser/phone's built-in **Web Speech API** (or Android's native SpeechRecognizer) for **Speech-to-Text** and **Text-to-Speech**—both are **100% free, unlimited, and run on the user's phone**, saving your Gemini key *only* for the AI brain, 5-Block analysis, and Socratic Mentor.

---

## Part 2: Step-by-Step Task List (Phone-Ready GitHub → Play Store)

### Phase 1: GitHub Prep & Sanitization (PC)
- [x] **1.1** Audit `.gitignore` to ensure `sessions.db`, `sessions-Dhruv.db`, `env/`, `logs/`, `dump*.txt`, and `tmp_*.py` are never uploaded.
- [ ] **1.2** Remove hardcoded `C:\Users\dhruv\...` paths in `launch_coach.ps1` and replace with relative `$PSScriptRoot` paths.

### Phase 2: Make It 100% Phone-Ready (Before GitHub Upload)
- [x] **2.1** Build 4-Mode AI Router (`hybrid`, `gemini`, `groq`, `offline`) with `hybrid` as default Online Mode.
- [x] **2.2** Add Impromptu-only setup, PREP+ live tutorial, and Online/Offline status badge.
- [x] **2.3** Add **Browser Mic & Speaker (`Web Speech API`)** + `/api/chat_turn` so Android phones can speak and listen directly without PC `sounddevice` / `Kokoro`.
- [x] **2.4** Add **PWA support** (`manifest.json` + Service Worker) so Android Chrome can install it as an app.
- [ ] **2.5** Test end-to-end on **PC + Android phone** (over Wi-Fi `http://192.168.1.14:5000`).

### Phase 3: Push Phone-Ready App to GitHub
- [ ] **3.1** Initialize Git (`git init`), commit clean phone-ready code, and push to GitHub.
- [ ] **3.2** Deploy/host the backend (e.g., Render/Railway) so your Android phone can use it anywhere (not just home Wi-Fi).

### Phase 4: Google Play Store Launch (India)
- [ ] **4.1** Register **Google Play Console** Personal Account (~₹2,100–₹2,200 one-time) and complete Indian ID verification.
- [ ] **4.2** Add in-app **"Report / Flag AI Response"** button + host a free **Privacy Policy** URL + complete **Data Safety** form.
- [ ] **4.3** Package as **`.aab`** (~1.5–3 MB via PWA+TWA Bubblewrap, or ~8–15 MB via Capacitor) targeting **Android 16 (API level 36)**.
- [ ] **4.4** Run **Closed Testing** with **15–20 Android testers** (keeping ≥12 opted-in for **14 continuous days**), then **Apply for Production**.
