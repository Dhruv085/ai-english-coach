# 📱 AI English Coach — Mobile Installation Guide (Zero Server Needed!)

Your app now runs **100% inside your phone** (`docs/` folder), storing your **API keys, sessions, dashboard stats, curriculum lessons, and second-by-second logs** directly on your phone (`localStorage`), and calling **Gemini / Groq** straight from your phone!

---

## Method 1: Instant Mobile App via GitHub Pages (~1.5 MB, 30 Seconds — Recommended!)

1. Open your GitHub repo: **`https://github.com/Dhruv085/ai-english-coach`**
2. Click **Settings → Pages** (left sidebar).
3. Under **Source**, choose **Deploy from a branch**.
4. Set **Branch** to **`main`** and **Folder** to **`/docs`**, then click **Save**.
5. Wait ~1 minute—GitHub will give you your live `https://` link:
   **`https://dhruv085.github.io/ai-english-coach/`**
6. Open that link in **Android Chrome**, tap the **⋮ menu → Install app / Add to Home screen**.
7. Open **AI Coach** from your home screen, tap **⚙️ API Keys**, paste your free **Gemini** and/or **Groq** key, tap **Save Keys & Mode**, and start speaking!

---

## Method 2: Installable `.apk` File (Built Free in GitHub Cloud — No Android Studio Needed!)

If you want a standalone **`.apk`** file to share or install directly:
1. After pushing to GitHub, open **`https://github.com/Dhruv085/ai-english-coach/actions`**.
2. Click the latest **Build Android APK** workflow run (or click **Run workflow**).
3. Once it finishes (~3 minutes), scroll down to **Artifacts** and download **`AI-English-Coach-APK`**.
4. Unzip it on your phone, tap **`app-debug.apk`**, allow *Install from unknown sources* if asked, and open **AI Coach**!
5. Tap **⚙️ API Keys** inside the app to add your Gemini/Groq key (saved privately on your phone).

---

## Backup & Logs on Phone
* Tap **⬇️ Export** in the top bar anytime to download a `.json` backup containing all your sessions, 5-Block reports, curriculum goals, and second-by-second session logs!
