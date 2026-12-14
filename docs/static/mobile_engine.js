/**
 * mobile_engine.js — 100% Serverless On-Device Engine for AI English Coach
 * Runs directly on Android/iOS browsers, GitHub Pages, or Capacitor APK without any Python server.
 * Stores API keys, sessions, transcripts, curriculum goals, and second-by-second logs in localStorage.
 */

(function () {
    'use strict';

    const KEYS = {
        CONFIG:   'aicoach_config_v1',
        SESSIONS: 'aicoach_sessions_v1',
        GOALS:    'aicoach_goals_v1',
        LOGS:     'aicoach_logs_v1',
    };

    const FILLER_WORDS = [
        'uh', 'um', 'like', 'you know', 'basically', 'actually',
        'literally', 'kind of', 'sort of', 'right', 'i mean',
        'okay so', 'so basically', 'anyways'
    ];
    const STRUCTURAL_FILLERS = new Set([
        'basically', 'you know', 'kind of', 'sort of', 'actually',
        'literally', 'i mean', 'okay so', 'so basically', 'anyways'
    ]);

    let serverReachable = false;

    function loadJSON(key, fallback) {
        try {
            const raw = localStorage.getItem(key);
            return raw ? JSON.parse(raw) : fallback;
        } catch (e) {
            return fallback;
        }
    }

    function saveJSON(key, val) {
        try {
            localStorage.setItem(key, JSON.stringify(val));
        } catch (e) {
            console.warn('localStorage save error:', e);
        }
    }

    function getConfig() {
        return Object.assign({
            mode: 'hybrid',
            geminiKey: '',
            groqKey: '',
            geminiModel: 'gemini-flash-latest',
            groqModel: 'llama-3.3-70b-versatile',
            forceServerless: false
        }, loadJSON(KEYS.CONFIG, {}));
    }

    function saveConfig(partial) {
        const next = Object.assign(getConfig(), partial);
        saveJSON(KEYS.CONFIG, next);
        return next;
    }

    function isServerless() {
        const cfg = getConfig();
        if (cfg.forceServerless) return true;
        return !serverReachable;
    }

    async function probeServer() {
        if (location.protocol === 'file:' || location.protocol === 'capacitor:' || location.hostname.endsWith('github.io')) {
            serverReachable = false;
            return false;
        }
        try {
            const ctrl = new AbortController();
            const timer = setTimeout(() => ctrl.abort(), 1200);
            const res = await fetch('/api/ai_mode', { signal: ctrl.signal });
            clearTimeout(timer);
            serverReachable = res.ok;
        } catch (e) {
            serverReachable = false;
        }
        return serverReachable;
    }

    // ─── On-Device Timeline Logs ────────────────────────────────────────────
    const sessionTimers = {};

    function logEvent(sessionId, tag, message) {
        if (!sessionId) return;
        const now = Date.now();
        if (!sessionTimers[sessionId]) sessionTimers[sessionId] = now;
        const elapsed = ((now - sessionTimers[sessionId]) / 1000).toFixed(2);
        const clock = new Date().toTimeString().slice(0, 8);
        const line = `[${clock}] [+${elapsed.padStart(6)}s] [${tag}] ${message}`;

        const allLogs = loadJSON(KEYS.LOGS, {});
        if (!allLogs[sessionId]) allLogs[sessionId] = [];
        allLogs[sessionId].push(line);
        saveJSON(KEYS.LOGS, allLogs);
    }

    function getSessionLogs(sessionId) {
        const allLogs = loadJSON(KEYS.LOGS, {});
        return allLogs[sessionId] || [];
    }

    // ─── On-Device Sessions & Curriculum Goals ──────────────────────────────
    function getSessions() {
        return loadJSON(KEYS.SESSIONS, []);
    }

    function saveSession(sessionObj) {
        const list = getSessions();
        const idx = list.findIndex(s => s.session_id === sessionObj.session_id);
        if (idx >= 0) list[idx] = sessionObj;
        else list.unshift(sessionObj);
        saveJSON(KEYS.SESSIONS, list);
        return sessionObj;
    }

    function deleteSession(sessionId) {
        saveJSON(KEYS.SESSIONS, getSessions().filter(s => s.session_id !== sessionId));
        const logs = loadJSON(KEYS.LOGS, {});
        delete logs[sessionId];
        saveJSON(KEYS.LOGS, logs);
    }

    function bulkDeleteSessions(action) {
        let list = getSessions();
        if (action === 'all') {
            saveJSON(KEYS.SESSIONS, []);
            saveJSON(KEYS.LOGS, {});
            return;
        }
        if (action === 'old') {
            const cutoff = Date.now() - 3 * 86400000;
            list = list.filter(s => new Date(s.started_at).getTime() >= cutoff);
        } else if (action === 'no_analysis') {
            list = list.filter(s => s.feedback && s.feedback.block_A_diagnosis);
        }
        saveJSON(KEYS.SESSIONS, list);
    }

    function getGoals() {
        return loadJSON(KEYS.GOALS, []);
    }

    function addGoals(sessionId, rules) {
        const goals = getGoals();
        rules.forEach(rule => {
            if (!rule || goals.some(g => g.grammar_rule.toLowerCase() === rule.toLowerCase())) return;
            goals.unshift({
                goal_id: Date.now() + Math.floor(Math.random() * 1000),
                session_id: sessionId,
                grammar_rule: rule,
                status: 'active',
                created_at: new Date().toISOString()
            });
        });
        saveJSON(KEYS.GOALS, goals);
    }

    function toggleGoal(goalId) {
        const goals = getGoals().map(g => {
            if (g.goal_id === goalId) g.status = g.status === 'active' ? 'mastered' : 'active';
            return g;
        });
        saveJSON(KEYS.GOALS, goals);
    }

    function deleteGoal(goalId) {
        saveJSON(KEYS.GOALS, getGoals().filter(g => g.goal_id !== goalId));
    }

    function updateScore(sessionId, score) {
        const list = getSessions();
        const s = list.find(x => x.session_id === sessionId);
        if (s) {
            s.fluency_score = Number(score);
            if (s.feedback) s.feedback.fluency_score = Number(score);
            saveJSON(KEYS.SESSIONS, list);
        }
    }

    // ─── Direct Client-Side AI Calls (Gemini + Groq) ───────────────────────
    async function callGemini(messages, temperature = 0.7, maxTokens = 1024) {
        const cfg = getConfig();
        if (!cfg.geminiKey) throw new Error('Gemini API key is missing. Add it in API Keys Settings.');
        const systemParts = [];
        const contents = [];
        messages.forEach(m => {
            if (m.role === 'system') systemParts.push({ text: m.content });
            else contents.push({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: m.content }] });
        });
        const payload = {
            contents,
            generationConfig: { temperature, maxOutputTokens: maxTokens }
        };
        if (systemParts.length) payload.systemInstruction = { parts: systemParts };
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${cfg.geminiModel}:generateContent?key=${encodeURIComponent(cfg.geminiKey)}`;
        const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok) {
            const errTxt = await res.text();
            throw new Error(`Gemini error (${res.status}): ${errTxt.slice(0, 140)}`);
        }
        const data = await res.json();
        return data.candidates[0].content.parts[0].text.trim();
    }

    async function callGroq(messages, temperature = 0.7, maxTokens = 1024) {
        const cfg = getConfig();
        if (!cfg.groqKey) throw new Error('Groq API key is missing. Add it in API Keys Settings.');
        const res = await fetch('https://api.groq.com/openai/v1/chat/completions', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${cfg.groqKey}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                model: cfg.groqModel,
                messages,
                temperature,
                max_tokens: maxTokens
            })
        });
        if (!res.ok) {
            const errTxt = await res.text();
            throw new Error(`Groq error (${res.status}): ${errTxt.slice(0, 140)}`);
        }
        const data = await res.json();
        return data.choices[0].message.content.trim();
    }

    async function callLLM(messages, taskType = 'chat', temperature = 0.7, maxTokens = 1024) {
        const cfg = getConfig();
        if (cfg.mode === 'gemini') return await callGemini(messages, temperature, maxTokens);
        if (cfg.mode === 'groq') {
            try { return await callGroq(messages, temperature, maxTokens); }
            catch (e) { if (cfg.geminiKey) return await callGemini(messages, temperature, maxTokens); throw e; }
        }
        // hybrid
        if (taskType === 'chat' && cfg.groqKey) {
            try { return await callGroq(messages, temperature, maxTokens); }
            catch (e) { if (cfg.geminiKey) return await callGemini(messages, temperature, maxTokens); throw e; }
        }
        if (cfg.geminiKey) return await callGemini(messages, temperature, maxTokens);
        return await callGroq(messages, temperature, maxTokens);
    }

    // ─── Speech Metrics & 5-Block Local Analyzer ────────────────────────────
    function detectFillers(text) {
        const lower = (text || '').toLowerCase();
        const words = [];
        let cognitive = 0, structural = 0;
        FILLER_WORDS.forEach(f => {
            const re = new RegExp(`\\b${f.replace(/\s+/g, '\\s+')}\\b`, 'g');
            const matches = lower.match(re);
            if (matches) {
                matches.forEach(() => words.push(f));
                if (STRUCTURAL_FILLERS.has(f)) structural += matches.length;
                else cognitive += matches.length;
            }
        });
        return { words, cognitive, structural };
    }

    function parseRobustJSON(raw) {
        let s = (raw || '').replace(/```json|```/g, '').trim();
        const a = s.indexOf('{'), b = s.lastIndexOf('}');
        if (a !== -1 && b !== -1) s = s.slice(a, b + 1);
        s = s.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g, '').replace(/,\s*([}\]])/g, '$1');
        return JSON.parse(s);
    }

    async function analyzeSessionLocal(sessionId) {
        const session = getSessions().find(s => s.session_id === sessionId);
        if (!session) throw new Error('Session not found locally');
        const utts = session.utterances || [];
        const userUtts = utts.filter(u => u.speaker === 'user');
        if (!userUtts.length) throw new Error('No user speech recorded in this session.');

        logEvent(sessionId, 'ANALYSIS', 'Local 5-Block analysis STARTED');
        const t0 = performance.now();

        let totalWords = 0, totalTime = 0, cognitive = 0, structural = 0;
        userUtts.forEach(u => {
            totalWords += (u.raw_text || '').split(/\s+/).filter(Boolean).length;
            totalTime += (u.duration_sec || 6);
            cognitive += (u.cognitive_fillers || 0);
            structural += (u.structural_fillers || 0);
        });
        const wpm = totalTime > 0 ? Math.round((totalWords / totalTime) * 60) : 120;
        const transcript = utts.map(u => `${u.speaker === 'user' ? 'Learner' : 'AI Coach'}: ${u.raw_text}`).join('\n');

        const prompt = `You are an elite communication coach evaluating an Impromptu Speaking session (${session.difficulty}).
STATS: WPM=${wpm}, Cognitive Fillers=${cognitive}, Structural Fillers=${structural}.
TRANSCRIPT:
${transcript}

Return ONLY valid JSON with these exact keys:
{
  "fluency_score": <0-100 number>,
  "cefr_level": "<A1|A2|B1|B2|C1|C2>",
  "grammar_score": <0-100>,
  "vocabulary_score": <0-100>,
  "confidence": <0-100>,
  "pace_score": <0-100>,
  "clarity_score": <0-100>,
  "verdict_line": "One sharp summary sentence",
  "block_A_diagnosis": { "opening": "...", "cohesion": "...", "closure": "..." },
  "block_B_fillers": { "cognitive": ${cognitive}, "structural": ${structural}, "commentary": "..." },
  "block_C_framework": { "framework_name": "PREP+", "rewritten_example": "..." },
  "block_D_priority": "Single highest-impact fix for next session",
  "block_E_strengths": ["Strength 1", "Strength 2"],
  "grammar_issues": [{"original": "...", "corrected": "...", "rule": "..."}],
  "improvement_tips": ["Tip 1", "Tip 2"]
}`;
        const raw = await callLLM([{ role: 'user', content: prompt }], 'analysis', 0.1, 1400);
        const fb = parseRobustJSON(raw);
        fb.metrics = {
            words_per_minute: wpm,
            total_words_spoken: totalWords,
            total_speaking_time_sec: Math.round(totalTime),
            total_filler_words: cognitive + structural,
            cognitive_fillers: cognitive,
            structural_fillers: structural
        };

        session.fluency_score = fb.fluency_score || 65;
        session.feedback = fb;
        saveSession(session);

        if (Array.isArray(fb.grammar_issues)) {
            addGoals(sessionId, fb.grammar_issues.map(g => g.rule).filter(Boolean));
        }

        const sec = ((performance.now() - t0) / 1000).toFixed(2);
        logEvent(sessionId, 'ANALYSIS', `Local 5-Block analysis COMPLETED in ${sec}s`);
        return session;
    }

    // ─── Serverless Fact-Checker ────────────────────────────────────────────
    async function extractClaimsLocal(sessionId) {
        const session = getSessions().find(s => s.session_id === sessionId);
        const userText = (session?.utterances || []).filter(u => u.speaker === 'user').map(u => u.raw_text).join(' ');
        const prompt = `Extract 2 to 4 concrete factual claims or debatable assertions from this speaker's transcript (ignore greetings/small talk). Return ONLY a JSON object: {"claims": ["claim 1", "claim 2"]}\n\nTranscript:\n${userText}`;
        const raw = await callLLM([{ role: 'user', content: prompt }], 'analysis', 0.1, 500);
        const parsed = parseRobustJSON(raw);
        return parsed.claims || [];
    }

    async function verifyClaimsLocal(sessionId, claims) {
        const session = getSessions().find(s => s.session_id === sessionId);
        const prompt = `Verify each of these claims objectively. Return ONLY valid JSON:
{"results": [{"claim": "...", "verdict": "True|Partially True|False|Unverifiable", "what_was_said": "...", "what_is_real": "...", "correct_perspective": "...", "improvement_tip": "..."}]}
Claims: ${JSON.stringify(claims)}`;
        const raw = await callLLM([{ role: 'user', content: prompt }], 'analysis', 0.1, 1200);
        const parsed = parseRobustJSON(raw);
        if (session) {
            session.fact_check_json = JSON.stringify(parsed);
            saveSession(session);
        }
        return parsed;
    }

    // ─── Serverless Socratic Mentor ─────────────────────────────────────────
    const activeMentors = {};

    async function mentorInitLocal(sessionId) {
        const session = getSessions().find(s => s.session_id === sessionId);
        const utts = (session?.utterances || []).slice(-8);
        const compressed = utts.map(u => `[Turn ${u.turn_number} - ${u.speaker.toUpperCase()}] "${u.raw_text}"`).join('\n');
        const target = session?.feedback?.block_D_priority || 'Eliminate fillers and sharpen PREP+ structure.';
        activeMentors[sessionId] = [
            {
                role: 'system',
                content: `IDENTITY: Elite Socratic Coach. Rules: 1. No validation. 2. Challenge weak reasoning directly. 3. Keep under 3 sentences. 4. If user successfully defends their choices and grants permission to upgrade their score, append <CHANGE_SCORE:XX> at the end.\nPRIMARY TARGET: ${target}\nTRANSCRIPT:\n${compressed}`
            }
        ];
    }

    async function mentorChatLocal(sessionId, msg) {
        if (!activeMentors[sessionId]) await mentorInitLocal(sessionId);
        const hist = activeMentors[sessionId];
        const promptMsg = msg === '__INIT__'
            ? 'Deliver your opening Socratic challenge based on the PRIMARY TARGET. Do not greet me.'
            : msg;
        hist.push({ role: 'user', content: promptMsg });
        const reply = await callLLM(hist, 'analysis', 0.3, 400);
        hist.push({ role: 'assistant', content: reply });
        return reply;
    }

    // ─── Export Data & Logs ─────────────────────────────────────────────────
    function exportAllData() {
        const payload = {
            exported_at: new Date().toISOString(),
            sessions: getSessions(),
            curriculum_goals: getGoals(),
            logs: loadJSON(KEYS.LOGS, {})
        };
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `ai-coach-backup-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(a.href);
    }

    window.MobileCoach = {
        probeServer,
        isServerless,
        getConfig,
        saveConfig,
        logEvent,
        getSessionLogs,
        getSessions,
        saveSession,
        deleteSession,
        bulkDeleteSessions,
        getGoals,
        addGoals,
        toggleGoal,
        deleteGoal,
        updateScore,
        callLLM,
        detectFillers,
        analyzeSessionLocal,
        extractClaimsLocal,
        verifyClaimsLocal,
        mentorInitLocal,
        mentorChatLocal,
        exportAllData
    };
})();
