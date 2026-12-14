/**
 * script.js â€” AI English Coach Frontend Logic
 * Design System: Creative Score Dashboard UI (Behance Inspiration)
 * Colours: #8539A5 purple | #04C080 cyan | #F17000 orange | #C0D03F yellow
 */

'use strict';

// â”€â”€â”€ Colour Tokens (mirrors CSS variables) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const C = {
    bg:        '#596267',
    surface:   '#283036',
    surfaceHi: '#323B42',
    border:    'rgba(255,255,255,0.14)',
    purple:    '#EEFF00',
    purpleDeep:'#283036',
    cyan:      '#BEE07E',
    orange:    '#FF6B4A',
    yellow:    '#EEFF00',
    white:     '#FFFFFF',
    muted:     '#8A9499',
    dim:       'rgba(27,34,38,0.18)',
};

// â”€â”€â”€ DOM References â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const $ = id => document.getElementById(id);

const tabDashboard   = $('tab-dashboard');
const tabLive        = $('tab-live');
const dashboardPanel = $('dashboard-content');
const livePanel      = $('live-content');
const newSessionBtn  = $('new-session-btn');

// Dashboard
const mainScore      = $('main-score');
const mainCEFR       = $('main-cefr');
const metricsGrid    = $('metrics-grid');
const sessionList    = $('session-list');
const loadingState   = $('loading-state');
const statsGrid      = $('stats-grid');
const recommendations = $('recommendations');

// Live Coach
const arenaSetup     = $('arena-setup');
const arenaActive    = $('arena-active');
const startBtn       = $('start-btn');
const stateIndicator = $('ai-state-indicator');
const transcriptBox  = $('transcript-box');
const pulseRing1     = $('pulse-ring-1');
const pulseRing2     = $('pulse-ring-2');

// Modal
const modal          = $('feedback-modal');
const modalBody      = $('modal-body-container');
const modalCloseBtn  = $('modal-close-btn');

// Transcript Controls
const autosendToggle = $('autosend-toggle');
const manualSendBtn  = $('manual-send-btn');
const endSessionBtn  = $('end-session-btn');

// â”€â”€â”€ TAB ROUTING â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async function refreshAIModeBadge() {
    await MobileCoach.probeServer();
    const cfg = MobileCoach.getConfig();
    let label = '';
    let isOffline = false;
    if (MobileCoach.isServerless()) {
        const hasKey = !!(cfg.geminiKey || cfg.groqKey);
        label = hasKey
            ? `📱 MOBILE SERVERLESS (${cfg.mode.toUpperCase()})`
            : '⚠️ ADD API KEY (Tap API Keys)';
        isOffline = !hasKey;
    } else {
        try {
            const res = await fetch('/api/ai_mode');
            const data = await res.json();
            const mode = (data.mode || 'hybrid').toLowerCase();
            isOffline = mode === 'offline';
            label = isOffline ? '🔒 OFFLINE (PC Ollama)' : `🟢 ONLINE (${mode.toUpperCase()})`;
        } catch (e) {
            label = '📱 MOBILE SERVERLESS';
        }
    }
    ['ai-mode-badge', 'live-ai-mode-badge'].forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        el.textContent = label;
        el.style.color = isOffline ? 'var(--orange)' : 'var(--yellow)';
        el.style.borderColor = isOffline ? 'rgba(255,107,74,0.4)' : 'rgba(238,255,0,0.4)';
        el.style.background = isOffline ? 'rgba(255,107,74,0.14)' : 'rgba(238,255,0,0.12)';
    });
}
if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('./static/sw.js').catch(() => {});
}

// Mobile / Browser Web Speech API helper (used on Android/iOS phones & Serverless Mode)
const IS_MOBILE_DEVICE = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
let browserSessionId = null;
let browserHistory = [];
let browserUtterances = [];

let activePhoneRec = null;
function setMobileOrbState(state) {
    try { aiState = state; } catch (e) {}
    const ind = document.getElementById('ai-state-indicator');
    if (ind) {
        ind.textContent = state;
        ind.style.color = state === 'LISTENING' ? '#243311' : state === 'THINKING' ? '#1B2226' : state === 'SPEAKING' ? '#1B2226' : '#505B61';
        ind.style.background = state === 'LISTENING' ? '#CDE39B' : state === 'SPEAKING' ? '#EEFF00' : '#D6DBDC';
    }
}

function speakBrowserTTS(text, onDone) {
    setMobileOrbState('SPEAKING');
    if (!('speechSynthesis' in window)) { if (onDone) onDone(); return; }
    let called = false;
    const finish = () => { if (!called) { called = true; if (onDone) onDone(); } };
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.05;
    utter.onend = finish;
    utter.onerror = finish;
    window.speechSynthesis.speak(utter);
    setTimeout(finish, Math.max(2500, text.length * 75));
}

async function sendBrowserTurn(userText, onAfterSpeak) {
    setMobileOrbState('THINKING');
    appendBubble(userText, 'user');
    const diff = document.getElementById('difficulty-select')?.value || 'intermediate';
    const genre = document.getElementById('genre-select')?.value || 'Philosophy';

    if (MobileCoach.isServerless()) {
        try {
            if (!browserSessionId) {
                browserSessionId = 'mob_' + Date.now();
                browserUtterances = [];
                MobileCoach.logEvent(browserSessionId, 'SESSION', `Started Mobile Serverless (${genre}, ${diff})`);
            }
            const t0 = performance.now();
            const fillers = MobileCoach.detectFillers(userText);
            const turnNum = Math.floor(browserHistory.length / 2) + 1;
            MobileCoach.logEvent(browserSessionId, 'SPEECH', `Turn ${turnNum} user (${userText.split(/\s+/).length} words, ${fillers.words.length} fillers)`);

            const goals = MobileCoach.getGoals().filter(g => g.status === 'active').map(g => g.grammar_rule);
            const goalNote = goals.length ? ` Subtly test user on: ${goals.slice(0, 3).join('; ')}.` : '';
            const sysPrompt = `You are an elite communication coach for Impromptu Speaking (${genre}, ${diff}). Challenge the speaker using Socratic pressure and the PREP+ framework.${goalNote} Do not use markdown asterisks.`;
            const messages = [{ role: 'system', content: sysPrompt }, ...browserHistory, { role: 'user', content: userText }];

            const rawReply = await MobileCoach.callLLM(messages, 'chat', 0.8, 900);
            const cleanReply = rawReply.replace(/\*\*/g, '').replace(/\*/g, '').trim();
            const spokenReply = cleanReply.length > 280 ? cleanReply.slice(0, 280).replace(/\s+\S*$/, '') + '.' : cleanReply;

            browserHistory.push({ role: 'user', content: userText }, { role: 'assistant', content: cleanReply });
            browserUtterances.push(
                { speaker: 'user', turn_number: turnNum, raw_text: userText, duration_sec: Math.max(3, userText.split(/\s+/).length * 0.45), cognitive_fillers: fillers.cognitive, structural_fillers: fillers.structural },
                { speaker: 'ai', turn_number: turnNum, raw_text: cleanReply }
            );
            MobileCoach.saveSession({
                session_id: browserSessionId,
                scenario_name: 'impromptu_speaking',
                difficulty: diff,
                started_at: new Date().toISOString(),
                total_turns: browserUtterances.length,
                user_turns: browserUtterances.filter(u => u.speaker === 'user').length,
                utterances: browserUtterances
            });
            MobileCoach.logEvent(browserSessionId, 'AI_REPLY', `Turn ${turnNum} replied in ${((performance.now() - t0) / 1000).toFixed(2)}s`);
            appendBubble(cleanReply, 'ai');
            speakBrowserTTS(spokenReply, onAfterSpeak);
        } catch (err) {
            appendSysMsg('Error: ' + err.message);
            setMobileOrbState('IDLE');
        }
        return;
    }

    const res = await fetch('/api/chat_turn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: browserSessionId, user_text: userText, difficulty: diff, genre, history: browserHistory })
    });
    const data = await res.json();
    if (data.status === 'success') {
        browserSessionId = data.session_id;
        browserHistory.push({ role: 'user', content: userText }, { role: 'assistant', content: data.ai_reply });
        appendBubble(data.ai_reply, 'ai');
        speakBrowserTTS(data.spoken_reply || data.ai_reply, onAfterSpeak);
    } else {
        setMobileOrbState('IDLE');
    }
}

document.addEventListener('DOMContentLoaded', () => {
    refreshAIModeBadge();

    const apiBtn = document.getElementById('apikeys-btn');
    const apiModal = document.getElementById('apikeys-modal');
    const exportBtn = document.getElementById('export-data-btn');
    const cfgSaveBtn = document.getElementById('cfg-save-btn');
    const cfgTestBtn = document.getElementById('cfg-test-btn');
    const sendTextBtn = document.getElementById('mobile-send-text-btn');
    const textInput = document.getElementById('mobile-text-input');

    if (apiBtn && apiModal) {
        apiBtn.addEventListener('click', () => {
            const cfg = MobileCoach.getConfig();
            if ($('cfg-ai-mode')) $('cfg-ai-mode').value = cfg.mode;
            if ($('cfg-gemini-key')) $('cfg-gemini-key').value = cfg.geminiKey || '';
            if ($('cfg-groq-key')) $('cfg-groq-key').value = cfg.groqKey || '';
            if ($('cfg-force-serverless')) $('cfg-force-serverless').checked = !!cfg.forceServerless;
            if ($('cfg-status-msg')) $('cfg-status-msg').textContent = '';
            apiModal.classList.remove('hidden');
        });
    }
    if (exportBtn) {
        exportBtn.addEventListener('click', () => MobileCoach.exportAllData());
    }
    if (cfgSaveBtn) {
        cfgSaveBtn.addEventListener('click', async () => {
            const saved = MobileCoach.saveConfig({
                mode: $('cfg-ai-mode')?.value || 'hybrid',
                geminiKey: $('cfg-gemini-key')?.value.trim() || '',
                groqKey: $('cfg-groq-key')?.value.trim() || '',
                forceServerless: !!$('cfg-force-serverless')?.checked
            });
            if (!MobileCoach.isServerless()) {
                fetch('/api/ai_mode', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ mode: saved.mode, gemini_key: saved.geminiKey, groq_key: saved.groqKey })
                }).catch(() => {});
            }
            if ($('cfg-status-msg')) $('cfg-status-msg').textContent = '✅ Saved locally on your device!';
            await refreshAIModeBadge();
            loadDashboard();
        });
    }
    if (cfgTestBtn) {
        cfgTestBtn.addEventListener('click', async () => {
            const msgEl = $('cfg-status-msg');
            if (msgEl) msgEl.textContent = '⏳ Testing API keys...';
            try {
                MobileCoach.saveConfig({
                    mode: $('cfg-ai-mode')?.value || 'hybrid',
                    geminiKey: $('cfg-gemini-key')?.value.trim() || '',
                    groqKey: $('cfg-groq-key')?.value.trim() || '',
                    forceServerless: !!$('cfg-force-serverless')?.checked
                });
                const reply = await MobileCoach.callLLM([{ role: 'user', content: 'Reply with just: API_OK' }], 'chat', 0.1, 40);
                if (msgEl) msgEl.textContent = '✅ Working! Response: ' + reply;
            } catch (e) {
                if (msgEl) msgEl.textContent = '❌ ' + e.message;
            }
        });
    }
    if (sendTextBtn && textInput) {
        const submitText = () => {
            const val = textInput.value.trim();
            if (!val) return;
            textInput.value = '';
            sendBrowserTurn(val);
        };
        sendTextBtn.addEventListener('click', submitText);
        textInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') submitText(); });
    }
});

// Pause all processes & speech when app/tab goes to background
document.addEventListener('visibilitychange', () => {
    if (document.hidden && document.getElementById('arena-active') && !document.getElementById('arena-active').classList.contains('hidden')) {
        fetch('/api/pause', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ paused: true }),
            keepalive: true
        }).catch(() => {});
    }
});

// Cancel & free all resources when browser/app is closed
window.addEventListener('pagehide', () => {
    if (document.getElementById('arena-active') && !document.getElementById('arena-active').classList.contains('hidden')) {
        navigator.sendBeacon('/api/end_session', new Blob([JSON.stringify({})], { type: 'application/json' }));
    }
});

function showTab(tab) {
    if (tab === 'dashboard') {
        tabDashboard.classList.add('active');
        tabLive.classList.remove('active');
        tabDashboard.setAttribute('aria-selected', 'true');
        tabLive.setAttribute('aria-selected', 'false');
        dashboardPanel.classList.remove('hidden');
        livePanel.classList.add('hidden');
    } else {
        tabLive.classList.add('active');
        tabDashboard.classList.remove('active');
        tabLive.setAttribute('aria-selected', 'true');
        tabDashboard.setAttribute('aria-selected', 'false');
        livePanel.classList.remove('hidden');
        dashboardPanel.classList.add('hidden');
    }
}

tabDashboard.addEventListener('click', () => showTab('dashboard'));
tabLive.addEventListener('click', () => showTab('live'));
newSessionBtn.addEventListener('click', () => showTab('live'));

// â”€â”€â”€ ARC GAUGE (Fluency Score) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
/**
 * Draws a semicircular arc gauge on a <canvas>.
 * Looks like the "Credit Report 680" arc in the inspiration.
 * @param {number} value  0â€“100 score
 * @param {string} label  e.g. "B2"
 */
function drawArcGauge(canvasId, value = 0, maxValue = 100) {
    const canvas = $(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    const cx = W / 2, cy = H - 16;
    const r = W * 0.42;
    const startA = Math.PI;          // 180Â° (left)
    const endA   = 0;                // 0Â° (right)
    const pct    = Math.min(Math.max(value / maxValue, 0), 1);
    const fillA  = Math.PI + pct * Math.PI;

    // Tick marks (like the 580, 640, 700 numbers in the inspiration)
    const ticks = [0, 25, 50, 75, 100];
    ticks.forEach(t => {
        const a = Math.PI + (t / 100) * Math.PI;
        const innerR = r - 14, outerR = r + 2;
        ctx.beginPath();
        ctx.moveTo(cx + innerR * Math.cos(a), cy + innerR * Math.sin(a));
        ctx.lineTo(cx + outerR * Math.cos(a), cy + outerR * Math.sin(a));
        ctx.strokeStyle = C.dim;
        ctx.lineWidth = 1.5;
        ctx.stroke();
    });

    // Background arc (dark charcoal track like mockup)
    ctx.beginPath();
    ctx.arc(cx, cy, r, Math.PI, 0, false);
    ctx.strokeStyle = '#283036';
    ctx.lineWidth = 22;
    ctx.lineCap = 'butt';
    ctx.stroke();

    // Filled arc (electric neon yellow like mockup)
    if (pct > 0) {
        ctx.beginPath();
        ctx.arc(cx, cy, r, Math.PI, fillA, false);
        ctx.strokeStyle = '#EEFF00';
        ctx.lineWidth = 22;
        ctx.lineCap = 'butt';
        ctx.stroke();
    }
}

// â”€â”€â”€ RADAR / SPIDER CHART â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
/**
 * Draws a radar chart for skill dimensions.
 * Replicates the "Overview" spider chart in the inspiration.
 * @param {string[]} labels   Skill names
 * @param {number[]} values   0â€“1 normalised scores
 */
function drawRadar(labels, values) {
    const canvas = $('radar-chart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    const cx = W / 2, cy = H / 2;
    const r  = Math.min(W, H) * 0.38;
    const n  = labels.length;
    if (n === 0) return;

    const angle = i => (Math.PI * 2 * i / n) - Math.PI / 2;

    // Concentric rings
    [0.25, 0.5, 0.75, 1].forEach(scale => {
        ctx.beginPath();
        for (let i = 0; i < n; i++) {
            const a = angle(i);
            const x = cx + r * scale * Math.cos(a);
            const y = cy + r * scale * Math.sin(a);
            i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.closePath();
        ctx.strokeStyle = C.border;
        ctx.lineWidth = 1;
        ctx.stroke();
    });

    // Spoke lines
    for (let i = 0; i < n; i++) {
        const a = angle(i);
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(cx + r * Math.cos(a), cy + r * Math.sin(a));
        ctx.strokeStyle = C.border;
        ctx.lineWidth = 1;
        ctx.stroke();
    }

    // Data polygon (purple fill, like the inspiration)
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
        const a = angle(i);
        const v = Math.min(Math.max(values[i] || 0, 0), 1);
        const x = cx + r * v * Math.cos(a);
        const y = cy + r * v * Math.sin(a);
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.closePath();
    ctx.fillStyle = 'rgba(133,57,165,0.25)';
    ctx.fill();
    ctx.strokeStyle = C.purple;
    ctx.lineWidth = 2;
    ctx.stroke();

    // Data dots
    for (let i = 0; i < n; i++) {
        const a = angle(i);
        const v = Math.min(Math.max(values[i] || 0, 0), 1);
        const x = cx + r * v * Math.cos(a);
        const y = cy + r * v * Math.sin(a);
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fillStyle = C.white;
        ctx.fill();
    }

    // Labels
    ctx.font = '500 11px Roboto, sans-serif';
    ctx.fillStyle = C.muted;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (let i = 0; i < n; i++) {
        const a = angle(i);
        const lx = cx + (r + 22) * Math.cos(a);
        const ly = cy + (r + 22) * Math.sin(a);
        ctx.fillText(labels[i], lx, ly);
    }
}

const CONSISTENCY_QUOTES = [
    "Consistency is what transforms average into excellence.",
    "Success isn't always about greatness. It's about consistency.",
    "Small disciplines repeated with consistency everyday lead to great achievements.",
    "It's not what we do once in a while that shapes our lives. It's what we do consistently.",
    "Consistency is the true foundation of trust.",
    "Motivation gets you going, but discipline keeps you growing.",
    "You don't have to be extreme, just consistent.",
    "Discipline is choosing between what you want now and what you want most.",
    "The hallmark of excellence, the test of greatness, is consistency.",
    "Through consistency, the drops of water hollow out the hardest rock.",
    "Without consistency, there is no moral strength.",
    "Consistency is the belt that fastens excellence in position.",
    "Success is the sum of small efforts, repeated day in and day out.",
    "Energy and persistence conquer all things.",
    "Continuous improvement is better than delayed perfection.",
    "A river cuts through rock not because of its power, but because of its persistence.",
    "Champion the right to be your best self, consistently.",
    "Greatness is a lot of small things done well every day.",
    "Practice isn't the thing you do once you're good. It's the thing you do that makes you good.",
    "Every action you take is a vote for the type of person you wish to become."
];

function getConsistencyQuote() {
    let recent = JSON.parse(localStorage.getItem('recentQuotes') || '[]');
    let available = CONSISTENCY_QUOTES.filter(q => !recent.includes(q));
    if (available.length === 0) {
        recent = [];
        available = CONSISTENCY_QUOTES;
    }
    const selected = available[Math.floor(Math.random() * available.length)];
    recent.push(selected);
    if (recent.length >= 20) recent.shift();
    localStorage.setItem('recentQuotes', JSON.stringify(recent));
    return `"${selected}"`;
}

// â”€â”€â”€ LOAD DASHBOARD DATA â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async function loadDashboard() {
    try {
        let data;
        if (MobileCoach.isServerless()) {
            data = { status: 'success', sessions: MobileCoach.getSessions() };
        } else {
            const res = await fetch('/api/sessions');
            data = await res.json();
        }

        if (loadingState) loadingState.style.display = 'none';

        if (!data.sessions || data.sessions.length === 0) {
            sessionList.innerHTML = '<p class="empty-text">No sessions yet â€” start your first live session!</p>';
            drawArcGauge('score-arc', 0, 100);
            drawRadar(
                ['Fluency','Pronunciation','Grammar','Vocabulary','Confidence','Pace'],
                [0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
            );
            return data.sessions;
        }

        const sessions = data.sessions;
        window.allSessions = sessions;

        // Fetch curriculum goals simultaneously
        fetchCurriculumGoals();

        let currentAvgMode = 3; // default

        function updateAverages(range) {
            let targetSessions = sessions;
            if (range === 3) targetSessions = sessions.slice(0, 3);
            if (range === 5) targetSessions = sessions.slice(0, 5);

            const withScore = targetSessions.filter(s => s.fluency_score);
            const count = withScore.length || 1; // avoid / 0

            const avgScore = withScore.reduce((a, s) => a + s.fluency_score, 0) / count;
            const avgGrammar = withScore.reduce((a, s) => a + (s.feedback?.grammar_score || 60), 0) / count;
            const avgVocab = withScore.reduce((a, s) => a + (s.feedback?.vocabulary_score || 60), 0) / count;
            const avgConf = withScore.reduce((a, s) => a + (s.feedback?.confidence || 55), 0) / count;

            // Advanced Gen-UI Tips dynamically
            const tipFluency = avgScore < 50 ? "Focus on continuous speech blocks; reduce inter-word hesitations." : 
                               avgScore < 75 ? "Utilize transitional discourse markers for fluid sentence linking." : 
                               "Excellent cohesive flow. Focus on intonation variance for emphasis.";

            const tipGrammar = avgGrammar < 50 ? "Review active/passive voice distinctions and complex conditionals." : 
                               avgGrammar < 75 ? "Eliminate fossilized errors in tense agreement and collocations." : 
                               "Strong grammatical range. Push for inverted structures for rhetorical effect.";

            const tipVocab = avgVocab < 50 ? "Prioritize B2+ phrasal verbs and situational idiomatic expressions." : 
                             avgVocab < 75 ? "Replace repetitive adjectives with precise descriptors (e.g., 'exquisite')." : 
                             "Maintaining sophisticated lexical resource and context-appropriate idioms.";

            const tipConf = avgConf < 50 ? "Project clearly; avoid upward inflection at sentence ends." : 
                            avgConf < 75 ? "Anchor your delivery; replace fillers with intentional pauses." : 
                            "Authoritative and natural pacing. Excellent executive presence.";

            const generalTips = [];
            targetSessions.forEach(s => {
                if (s.feedback?.improvement_tips && Array.isArray(s.feedback.improvement_tips)) {
                    s.feedback.improvement_tips.forEach(t => {
                        if (!t.toLowerCase().includes('error') && !t.toLowerCase().includes('http')) {
                            generalTips.push(t);
                        }
                    });
                }
            });
            const mainTip = generalTips.length ? generalTips[Math.floor(Math.random() * generalTips.length)] : null;

            const qElem = document.getElementById('consistency-quote');
            if (qElem && !qElem.dataset.set) {
                qElem.textContent = getConsistencyQuote();
                qElem.dataset.set = "1";
            }

            if (mainTip) {
                document.getElementById('avg-general-tip').innerHTML = mainTip;
            } else {
                document.getElementById('avg-general-tip').innerHTML = '<div style="display:flex; align-items:center; gap:8px;"><div class="spinner" style="width:14px; height:14px; border-width:2px; border-top-color:var(--cyan); animation: spin 1s linear infinite;"></div><span style="color:var(--muted); font-size:12px;">Awaiting session cross-analysis...</span></div>';
            }

            function getCEFRMap(score) {
                if (score >= 82) return 'C1/C2';
                if (score >= 62) return 'B2';
                if (score >= 45) return 'B1';
                if (score >= 22) return 'A2';
                return 'A1';
            }
            
            mainScore.textContent = getCEFRMap(avgScore);
            mainCEFR.textContent = `Avg: ${Math.round(avgScore)} (${range === 'all' ? 'Overall' : 'Last ' + range})`;
            drawArcGauge('score-arc', avgScore, 100);

            let meaningTxt = "";
            if (avgScore >= 82) {
                meaningTxt = "At C1/C2, you express yourself fluently and spontaneously without much obvious searching for expressions. You use language flexibly and effectively for professional purposes. You have achieved mastery in conversational English.";
            } else if (avgScore >= 62) {
                meaningTxt = "At B2, you understand the main ideas of complex text. You interact with a degree of fluency that makes regular conversation with native speakers quite natural. Consistency is key to reaching C1.";
            } else if (avgScore >= 45) {
                meaningTxt = "At B1, you deal with most conversational situations easily and produce connected phrases on familiar topics. To break into B2, you must expand upon advanced vocabulary and phrasal verbs.";
            } else {
                meaningTxt = "At A1/A2, you can understand and use familiar everyday expressions and very basic phrases. This is foundational. You need extensive daily practice to start formulating complex thoughts.";
            }
            const meaningEl = document.getElementById('score-meaning-txt');
            if (meaningEl) meaningEl.textContent = meaningTxt;

            const allStrengths = [];
            let paceScore = 0;
            targetSessions.forEach(s => {
                if (s.feedback?.strengths && Array.isArray(s.feedback.strengths)) {
                    allStrengths.push(...s.feedback.strengths);
                } else if (s.feedback?.strengths && typeof s.feedback.strengths === 'string') {
                    allStrengths.push(s.feedback.strengths);
                }
                paceScore += (s.feedback?.pace_score || 50);
            });
            paceScore /= count;
            
            const uniqueStr = [...new Set(allStrengths)].slice(0, 2);
            let aboutYou = "";
            
            if (uniqueStr.length > 0) {
                aboutYou += `Your core strength lies in ${uniqueStr[0].toLowerCase()}`;
                if (uniqueStr[1]) aboutYou += ` and ${uniqueStr[1].toLowerCase()}`;
                aboutYou += `.`;
            } else {
                aboutYou += `You are establishing baseline fluency markers.`;
            }
            
            if (avgConf > 70) {
                aboutYou += ` You exhibit incredible conversational presence and confident projection.`;
            } else {
                aboutYou += ` You demonstrate a slightly hesitant conversational presence, though this will stabilize with practice.`;
            }
            
            if (paceScore > 75) {
                aboutYou += ` Your speaking rhythm is native-like, taking pauses intentionally rather than reactively.`;
            } else if (paceScore > 50) {
                aboutYou += ` Your rhythm is adequate, but your pace drops noticeably when searching for complex vocabulary.`;
            } else {
                aboutYou += ` You tend to rush or hesitate randomly during complex sentences. Try to breathe more!`;
            }
            
            const aboutEl = document.getElementById('about-you-txt');
            if (aboutEl) aboutEl.innerHTML = `<strong>Speaking Profile:</strong> ` + aboutYou;

            // Horizontal Bars
            const metrics = [
                { name: 'Vocabulary', pct: Math.round(avgVocab), col: C.orange, tip: tipVocab },
                { name: 'Fluency',    pct: Math.round(avgScore),   col: '#8539A5', tip: tipFluency },
                { name: 'Grammar',    pct: Math.round(avgGrammar), col: C.cyan,   tip: tipGrammar },
                { name: 'Confidence', pct: Math.round(avgConf),    col: C.yellow, tip: tipConf },
            ];
            
            metricsGrid.innerHTML = metrics.map(m => `
                <div style="margin-bottom: 12px; width: 100%;">
                   <div style="width:100%; display:flex; justify-content:space-between; font-size:12px; font-weight:500; margin-bottom:6px;">
                       <span style="color:var(--muted);">${m.name}</span>
                       <span style="color:white; font-weight:bold;">${m.pct}/100</span>
                   </div>
                   <div style="width: 100%; height: 8px; background: rgba(255,255,255,0.05); border-radius: 4px; position: relative; overflow: hidden; margin-bottom:6px;">
                       <div style="position:absolute; left:0; top:0; height:100%; width:${m.pct}%; background:${m.col}; border-radius:4px; transition: width 0.5s ease;"></div>
                   </div>
                   <p style="font-size: 11px; color: var(--muted); line-height: 1.3; margin:0;">
                       ${m.tip}
                   </p>
                </div>
            `).join('');
        }

        // Initialize tabs
        document.querySelectorAll('.avg-tab').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.avg-tab').forEach(b => {
                    b.classList.remove('active');
                    b.style.background = 'transparent';
                    b.style.border = '1px solid var(--border)';
                });
                e.target.classList.add('active');
                e.target.style.background = 'var(--purple)';
                e.target.style.border = 'none';
                
                const range = e.target.dataset.range === 'all' ? 'all' : parseInt(e.target.dataset.range);
                updateAverages(range);
            });
        });

        // initial execution
        updateAverages(3);

        const latest = sessions[0];
        const fb = latest?.feedback || {};
        const cefrLabel = fb.cefr_level || 'â€”';
        const avgScore = sessions.filter(s => s.fluency_score).map(s => s.fluency_score).reduce((a,c,i,arr) => a + c/arr.length, 0);

        const totalSessions = sessions.length;
        const totalTurns = sessions.reduce((a, s) => a + (s.user_turns || 0), 0);

        // Radar Chart (last session metrics)
        const radarLabels = ['Fluency', 'Grammar', 'Vocab', 'Confidence', 'Pace', 'Clarity'];
        const radarVals   = [
            (fb.fluency_score   || avgScore) / 100,
            (fb.grammar_score   || 60) / 100,
            (fb.vocabulary_score|| 60) / 100,
            (fb.confidence      || 55) / 100,
            (fb.pace_score      || 65) / 100,
            (fb.clarity_score   || 60) / 100,
        ];
        drawRadar(radarLabels, radarVals);

        statsGrid.innerHTML = `
            <div class="stat-card">
                <div class="stat-card-label">Total Sessions</div>
                <div class="stat-card-value">${totalSessions}</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-label">Avg Fluency</div>
                <div class="stat-card-value cyan">${Math.round(avgScore || 0)}</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-label">Total Turns</div>
                <div class="stat-card-value orange">${totalTurns}</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-label">Current CEFR</div>
                <div class="stat-card-value">${cefrLabel}</div>
            </div>`;

        // â”€â”€ Recommendations â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        const recs = fb.recommendations || fb.improvement_areas || [];
        if (recs.length > 0) {
            recommendations.innerHTML = recs.slice(0, 3).map(r => `
                <div class="rec-card">
                    <div class="rec-icon">💡</div>
                    <span class="rec-text">${r}</span>
                </div>`).join('');
        }

        // â”€â”€ Session Cards â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        sessionList.innerHTML = sessions.slice(0, 6).map(s => {
            const score   = s.fluency_score ? Math.round(s.fluency_score) : null;
            const date    = s.started_at ? s.started_at.slice(0, 10) : 'â€”';
            const diff    = s.difficulty || 'beginner';
            const cefr    = s.feedback?.cefr_level || 'â€”';
            const pct     = score ? Math.min(score, 100) : 0;
            const gramPct = s.feedback?.grammar_score || 60;
            const vocPct  = s.feedback?.vocabulary_score || 60;
            const dataStr = JSON.stringify(s).replace(/'/g, '&#39;');

            return `
            <div class="session-card" onclick='openModal(${dataStr})'>
                <div class="session-card-top" style="align-items: center;">
                    <span class="session-scenario">${(s.scenario_name || 'Session').replace(/_/g,' ')}</span>
                    <div style="display:flex; align-items:center; gap:8px;">
                        <span class="session-date">${date}</span>
                        <button onclick="event.stopPropagation(); deleteSession('${s.session_id}')" class="icon-btn" title="Delete Session" style="padding:0; width:16px; height:16px; color:var(--text-muted); opacity:0.6;" onmouseover="this.style.color='var(--orange)'; this.style.opacity='1'" onmouseout="this.style.color='var(--text-muted)'; this.style.opacity='0.6'">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                        </button>
                    </div>
                </div>
                <div class="session-progress-row">
                    <span class="progress-label">Fluency</span>
                    <div class="progress-bar-wrap"><div class="progress-fill" style="width:${pct}%"></div></div>
                    <span class="progress-pct">${pct}%</span>
                </div>
                <div class="session-progress-row">
                    <span class="progress-label">Grammar</span>
                    <div class="progress-bar-wrap"><div class="progress-fill orange" style="width:${gramPct}%"></div></div>
                    <span class="progress-pct">${gramPct}%</span>
                </div>
                <div class="session-progress-row">
                    <span class="progress-label">Vocab</span>
                    <div class="progress-bar-wrap"><div class="progress-fill purple" style="width:${vocPct}%"></div></div>
                    <span class="progress-pct">${vocPct}%</span>
                </div>
                <div class="session-tags">
                    <span class="tag tag-${diff}">${diff}</span>
                    ${cefr !== 'â€”' ? `<span class="tag tag-cefr">${cefr}</span>` : ''}
                    ${score ? `<span class="tag tag-cefr">Score: ${score}</span>` : ''}
                </div>
            </div>`;
        }).join('');

    } catch (err) {
        console.error('Dashboard load error:', err);
        if (loadingState) loadingState.innerHTML = '<span style="color:#F17000">Could not load session data.</span>';
    }
    return null;
}

// â”€â”€â”€ MODAL â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function openModal(session) {
    window.__currentModalSessionId = session.session_id;
    window.__currentModalSession = session;
    const fb   = session.feedback || {};
    const date = session.started_at ? session.started_at.slice(0, 16).replace('T',' ') : 'â€”';
    const recs = fb.improvement_tips || fb.recommendations || fb.improvement_areas || ['No specific recommendations recorded.'];
    const strengths = fb.strengths || ['â€”'];

    // Deep Analysis fields 
    const justification = fb.cefr_justification ? `<div class="modal-section" style="background: rgba(133,57,165,0.05); padding: 15px; border-radius: 8px;"><h4>Analysis</h4><p style="font-size: 14px; line-height: 1.5; margin: 0; color: var(--muted);">${fb.cefr_justification}</p></div>` : '';
    const nextLevel = fb.next_level_target ? `<div class="modal-section"><h4>Target: ${fb.next_level_target}</h4><ul style="color: var(--orange);">${(Array.isArray(fb.next_level_gaps) ? fb.next_level_gaps : []).map(g => `<li>${g}</li>`).join('')}</ul></div>` : '';
    
    let grammarHtml = '';
    if (fb.grammar_issues && fb.grammar_issues.length > 0) {
        grammarHtml = '<div class="modal-section"><h4>Grammar Corrections</h4>';
        fb.grammar_issues.forEach(iss => {
            if (typeof iss === 'object') {
                grammarHtml += `<div style="background:rgba(255,255,255,0.03); padding:10px; border-left:3px solid var(--cyan); margin-bottom:10px; border-radius:4px;">
                    <p style="margin:0; font-size: 13px; color:var(--muted);"><del>${iss.original}</del></p>
                    <p style="margin: 5px 0 0 0; font-size: 14px; font-weight: 500;">${iss.corrected}</p>
                    <p style="margin: 5px 0 0 0; font-size: 12px; color:var(--purple);">${iss.rule}</p>
                </div>`;
            } else {
                grammarHtml += `<li>${iss}</li>`; // Fallback for old string format
            }
        });
        grammarHtml += '</div>';
    } else if (fb.grammar_feedback) {
        grammarHtml = `<div class="modal-section"><h4>Grammar Notes</h4><p>${fb.grammar_feedback}</p></div>`;
    }

    let vocabHtml = '';
    if (fb.vocabulary_used && fb.vocabulary_used.length > 0) {
         vocabHtml += `<div class="modal-section"><h4>Great Vocabulary Used</h4><div style="display:flex; flex-wrap:wrap; gap:5px;">${fb.vocabulary_used.map(v => `<span class="tag" style="border-color:var(--cyan); color:var(--cyan);">${v}</span>`).join('')}</div></div>`;
    }
    if (fb.vocabulary_missed && fb.vocabulary_missed.length > 0) {
         vocabHtml += `<div class="modal-section"><h4>Missed Opportunities</h4><div style="display:flex; flex-wrap:wrap; gap:5px;">${fb.vocabulary_missed.map(v => `<span class="tag" style="border-color:var(--orange); color:var(--orange);">${v}</span>`).join('')}</div></div>`;
    }

    modalBody.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom: 20px; flex-wrap: wrap; gap: 15px;">
            <div>
                <h2 class="modal-title" style="margin:0;">${(session.scenario_name || 'Session').replace(/_/g,' ')}</h2>
                <span class="modal-cefr">${fb.cefr_level || 'â€”'} Â· ${date}</span>
                <div style="margin-top: 5px; font-size: 12px; color: var(--muted);">Score: ${session.fluency_score ? Math.round(session.fluency_score) + ' / 100' : 'Not yet scored'}</div>
            </div>
            <div style="background:#040103; border:1px solid rgba(133,57,165,0.2); padding: 4px; border-radius: 8px; display:flex; gap: 5px;">
                <button id="mtab-1" class="tag tag-cefr" onclick="switchModalTab('report')" style="border:none; cursor:pointer;">Analysis</button>
                <button id="mtab-2" class="tag" onclick="switchModalTab('factcheck')" style="border:none; cursor:pointer; background:transparent;">Factual Checking</button>
                <button id="mtab-3" class="tag" onclick="switchModalTab('mentor')" style="border:none; cursor:pointer; background:transparent;">Socratic Mentor</button>
            </div>
        </div>

        <div id="mview-report" style="display:flex; flex-direction:column; gap:10px;">
        ${fb.block_A_diagnosis ? (fb.verdict_line && fb.verdict_line.toLowerCase().includes('parsing failed') ? `
            <div style="background:rgba(241,112,0,0.06); border:1px solid rgba(241,112,0,0.25); border-radius:10px; padding:20px; text-align:center; margin-bottom:10px;">
                <p style="color:var(--orange); font-weight:700; font-size:13px; margin-bottom:6px;">&#x26A0; Previous analysis failed to parse</p>
                <p style="color:var(--muted); font-size:12px; margin-bottom:16px;">The AI returned malformed JSON. The cleaner has been upgraded &#8212; click below to re-run.</p>
                <button class="cta-btn" id="reanalyze-btn" onclick="triggerReanalyze('${session.session_id}', this)" style="background:transparent; border:1px solid var(--orange); color:var(--orange);">&#x1F504; Re-run 5-Block Analysis</button>
            </div>
        ` : `
            <div class="stat-card" style="border-left: 3px solid var(--purple); background:rgba(255,255,255,0.03); padding:15px; margin-bottom:10px;">
                <span style="color:var(--purple); font-weight:bold; font-size:11px; letter-spacing:1px; text-transform:uppercase; margin-bottom:5px; display:block;">Verdict</span>
                <h4 style="margin: 0; font-size: 15px; color:white;">&ldquo;${fb.verdict_line}&rdquo;</h4>
            </div>
            
            <div class="modal-section">
                <h4 style="color:white; margin-bottom:8px;">Structural Diagnosis</h4>
                <p style="color:var(--muted); font-size:14px; line-height:1.6; margin:0;">${fb.block_A_diagnosis}</p>
            </div>
            
            <div style="display:flex; gap: 15px; flex-wrap:wrap;">
                <div class="modal-section" style="flex:1; min-width:200px;">
                    <h4 style="color:var(--orange); margin-bottom:8px;">Priority Fix</h4>
                    <p style="color:var(--muted); font-size:13.5px; line-height:1.5; margin:0;">${fb.block_D_priority}</p>
                </div>
                <div class="modal-section" style="flex:1; min-width:200px;">
                    <h4 style="color:var(--cyan); margin-bottom:8px;">Filler Audit</h4>
                    <p style="color:var(--muted); font-size:13.5px; line-height:1.5; margin:0;">${fb.block_B_filler_audit}</p>
                </div>
            </div>

            <div class="modal-section">
                <h4 style="color:white; margin-bottom:8px;">Recommended Framework</h4>
                <p style="color:var(--muted); font-size:14px; line-height:1.6; margin:0;">${fb.block_C_framework}</p>
            </div>

            <div class="modal-section">
                <h4 style="color:white; margin-bottom:8px;">Strengths</h4>
                <p style="color:var(--muted); font-size:14px; line-height:1.6; margin:0;">${fb.block_E_strengths}</p>
            </div>
        `) : session.scenario_name === 'impromptu_speaking' ? `
            <div style="text-align:center; padding:40px 20px; background:rgba(133,57,165,0.04); border-radius:12px; border:1px dashed rgba(133,57,165,0.25);">
                <h3 style="color:var(--purple); margin-bottom:10px;">Analysis Pending or Outdated</h3>
                <p style="color:var(--muted); font-size:13px; margin-bottom:20px;">The 5-Block evaluation is still being generated, or this session has an older schema. Click below to regenerate.</p>
                <button class="cta-btn" id="reanalyze-btn" onclick="triggerReanalyze('${session.session_id}', this)" style="background:transparent; border:1px solid var(--purple); color:var(--purple);">&#x1F504; Generate 5-Block Analysis</button>
            </div>
        ` : `
            ${justification}
            
            <div class="modal-section">
                <h4>Strengths</h4>
                <ul>${(Array.isArray(strengths) ? strengths : [strengths]).map(s => `<li>${s}</li>`).join('')}</ul>
            </div>
            
            ${nextLevel}
            
            <div class="modal-section">
                <h4>Recommendations</h4>
                <ul>${(Array.isArray(recs) ? recs : [recs]).map(r => `<li>${r}</li>`).join('')}</ul>
            </div>
            
            ${vocabHtml}
            ${grammarHtml}
        `}
        </div>

        <div id="mview-factcheck" style="display:none; transition: opacity 0.3s ease;">
            <!-- TEMP DEV RESET BUTTON â€” remove after testing -->
            <div style="display:flex; justify-content:flex-end; margin-bottom:8px;">
                <button onclick="resetFactCheck('${session.session_id}', this)" style="background:rgba(241,112,0,0.08); border:1px solid rgba(241,112,0,0.35); color:var(--orange); font-size:10px; font-weight:700; padding:3px 10px; border-radius:20px; cursor:pointer; letter-spacing:0.5px;">🗑️ RESET [DEV]</button>
            </div>
            <!-- END TEMP -->
            <div id="fc-setup" class="modal-section" style="text-align: center; padding: 30px 10px; background: rgba(133,57,165,0.05); border-radius: 12px; border: 1px dashed rgba(133,57,165,0.3);">
                <p style="color:var(--muted); margin-bottom:20px; font-size: 14px; line-height: 1.6;">Extract statements made during your conversation, review them, and verify their accuracy against live web sources.</p>
                <button class="cta-btn" onclick="startFactCheck('${session.session_id}', this)">🔍 Extract & Review Claims</button>
            </div>

            <!-- PRE-SEARCH REVIEW PANEL -->
            <div id="fc-review" class="modal-section" style="display:none; background: rgba(133,57,165,0.06); border: 1px solid rgba(133,57,165,0.25); border-radius: 12px; padding: 18px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 12px; flex-wrap:wrap; gap:8px;">
                    <div>
                        <h4 style="margin:0; font-size: 15px; color: var(--white); font-weight: 700;">📋 Review Claims Before Web Search</h4>
                        <span style="font-size: 12px; color: var(--muted);">Edit text, uncheck items you don't want to check, or add your own.</span>
                    </div>
                    <span id="fc-claim-counter" style="font-size: 11px; font-weight: 700; color: var(--cyan); background: rgba(4,192,128,0.12); border: 1px solid rgba(4,192,128,0.3); padding: 4px 10px; border-radius: 20px;">0 Selected</span>
                </div>
                <div id="fc-claim-list" style="display:flex; flex-direction:column; gap:10px; margin-bottom:16px;"></div>
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; padding-top:10px; border-top: 1px solid rgba(255,255,255,0.06);">
                    <button type="button" class="tag" onclick="addCustomClaimRow()" style="background:rgba(255,255,255,0.04); color:var(--white); border:1px dashed rgba(255,255,255,0.2); cursor:pointer; padding:6px 14px; font-size:12px;">+ Add Custom Claim</button>
                    <div style="display:flex; gap:10px;">
                        <button type="button" class="tag" onclick="cancelFactCheckReview()" style="background:transparent; color:var(--muted); border:1px solid rgba(255,255,255,0.1); cursor:pointer; padding:6px 14px; font-size:12px;">Cancel</button>
                        <button type="button" class="cta-btn" id="fc-verify-btn" onclick="executeFactCheckVerify('${session.session_id}')" style="padding:7px 18px; font-size:12.5px;">🌐 Search & Verify Selected Claims</button>
                    </div>
                </div>
            </div>
            <div id="fc-progress" class="modal-section" style="display:none; text-align: center; padding: 20px 10px;">
                <h4 id="fc-status-txt" style="color:var(--cyan); margin-bottom:12px; font-size: 15px;">Starting up crawler...</h4>
                <div class="progress-bar-wrap" style="width:100%; height: 6px; background: rgba(255,255,255,0.05); border-radius: 5px; overflow:hidden; margin-bottom:14px;">
                    <div id="fc-progress-bar" class="progress-fill cyan" style="width: 0%; height: 100%; transition: width 0.5s ease;"></div>
                </div>
                <!-- LIVE DEBUG TERMINAL -->
                <div id="fc-log-box" style="text-align:left; background:#0a060e; border:1px solid rgba(133,57,165,0.2); border-radius:8px; padding:10px 14px; max-height:180px; overflow-y:auto; font-family:monospace; font-size:11.5px; color:#7a9f7a; line-height:1.7;"></div>
            </div>
            <div id="fc-results" style="display:none; flex-direction:column; gap:15px;"></div>
        </div>

        <div id="mview-mentor" style="display:none; flex-direction:column; gap:10px; height:450px;">
            <div id="mentor-chat-box" style="flex-grow:1; background:rgba(0,0,0,0.5); border:1px solid rgba(133,57,165,0.1); border-radius:8px; padding:15px; overflow-y:auto; display:flex; flex-direction:column; gap:12px;">
                <div id="mentor-setup" style="text-align:center; padding: 40px 10px; color:var(--muted);">
                    <h3 style="color:var(--purple); letter-spacing:1px; margin-bottom:10px; font-weight:600;">The Crucible</h3>
                    <p style="margin-bottom:20px; font-size:13px; line-height:1.6;">The Socratic Mentor will mercilessly interrogate your structural failures from this session without validation. Defend your argument to potentially overwrite your score.</p>
                    <button class="cta-btn" onclick="startMentor('${session.session_id}')" style="background:transparent; border:1px solid var(--purple); color:var(--purple);">Initiate Interrogation</button>
                </div>
            </div>
            <div style="display:none; gap:10px;" id="mentor-controls">
                <textarea id="mentor-input" style="flex-grow:1; background:#0B070E; border:1px solid rgba(133,57,165,0.3); color:white; padding:10px; border-radius:6px; font-size:13px; font-family:'Inter', sans-serif; resize:vertical; min-height:40px;" placeholder="Defend yourself... Use **bold**, *italic*, __underline__"></textarea>
                <button class="cta-btn" onclick="sendMentorMsg('${session.session_id}')" style="padding:10px 15px; height:fit-content; align-self:flex-end;">Submit</button>
            </div>
        </div>
    `;

    if (session.fact_check_json) {
        window.renderFactCheckResults(session.fact_check_json);
    }

    modal.classList.remove('hidden');
}

window.triggerReanalyze = async function(sessionId, btn) {
    btn.disabled = true;
    btn.textContent = '⏳ Running analysis...';
    if (MobileCoach.isServerless()) {
        try {
            const updated = await MobileCoach.analyzeSessionLocal(sessionId);
            loadDashboard();
            window.openModal(updated);
        } catch (e) {
            btn.disabled = false;
            btn.textContent = '❌ ' + e.message;
        }
        return;
    }
    const res = await fetch('/api/reanalyze', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({session_id: sessionId})
    });
    const data = await res.json();
    btn.textContent = '⚡ Running in background... will auto-refresh when ready!';
    btn.style.color = 'var(--cyan)';
    btn.style.borderColor = 'var(--cyan)';
};

window.startFactCheck = async function(sessionId, btn) {
    window.__currentFactCheckSessionId = sessionId;
    const setup = document.getElementById('fc-setup');
    const startBtn = btn || (setup ? setup.querySelector('.cta-btn') : null);
    if (startBtn) {
        startBtn.disabled = true;
        startBtn.textContent = '🔎 Extracting candidate claims...';
    }

    try {
        let claims = [];
        if (MobileCoach.isServerless()) {
            claims = await MobileCoach.extractClaimsLocal(sessionId);
        } else {
            const res = await fetch('/api/factcheck/extract', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({session_id: sessionId})
            });
            const data = await res.json();
            claims = (data && data.claims) ? data.claims : [];
        }
        
        if (setup) setup.style.display = 'none';
        const review = document.getElementById('fc-review');
        if (review) review.style.display = 'block';

        renderClaimRows(claims);
    } catch(err) {
        console.error('Error extracting claims:', err);
        if (startBtn) {
            startBtn.disabled = false;
            startBtn.textContent = '🔍 Retry Fact-Check';
        }
    }
};

window.renderClaimRows = function(claims) {
    const list = document.getElementById('fc-claim-list');
    if (!list) return;
    list.innerHTML = '';
    
    if (!claims || claims.length === 0) {
        list.innerHTML = '<p style="color:var(--orange); font-size:13px; margin:0 0 10px 0;">No testable claims detected automatically. Click "+ Add Custom Claim" below to type a statement to verify.</p>';
        addCustomClaimRow();
        return;
    }

    claims.forEach(c => addCustomClaimRow(c));
    updateClaimCounter();
};

window.addCustomClaimRow = function(initialText = '') {
    const list = document.getElementById('fc-claim-list');
    if (!list) return;

    // Remove empty warning if present
    const warning = list.querySelector('p');
    if (warning && list.children.length === 1) warning.remove();

    const row = document.createElement('div');
    row.className = 'fc-claim-row';
    const escaped = (initialText || '').replace(/"/g, '&quot;');
    row.innerHTML = `
        <input type="checkbox" class="fc-claim-cb" checked onchange="updateClaimCounter()">
        <input type="text" class="fc-claim-input" placeholder="Type a factual claim to verify on the web..." value="${escaped}" oninput="updateClaimCounter()">
        <button type="button" class="fc-claim-del" title="Remove claim" onclick="this.closest('.fc-claim-row').remove(); updateClaimCounter();">&times;</button>
    `;
    list.appendChild(row);
    if (!initialText) {
        const input = row.querySelector('.fc-claim-input');
        if (input) input.focus();
    }
    updateClaimCounter();
};

window.updateClaimCounter = function() {
    const rows = document.querySelectorAll('.fc-claim-row');
    let count = 0;
    rows.forEach(r => {
        const cb = r.querySelector('.fc-claim-cb');
        const inp = r.querySelector('.fc-claim-input');
        if (cb && cb.checked && inp && inp.value.trim().length > 0) {
            count++;
        }
    });
    const counter = document.getElementById('fc-claim-counter');
    if (counter) counter.textContent = `${count} Selected`;

    const btn = document.getElementById('fc-verify-btn');
    if (btn) {
        btn.disabled = count === 0;
        btn.style.opacity = count === 0 ? '0.5' : '1';
    }
};

window.cancelFactCheckReview = function() {
    const setup = document.getElementById('fc-setup');
    const review = document.getElementById('fc-review');
    if (review) review.style.display = 'none';
    if (setup) {
        setup.style.display = 'block';
        const btn = setup.querySelector('.cta-btn');
        if (btn) {
            btn.disabled = false;
            btn.textContent = '🔍 Extract & Review Claims';
        }
    }
};

window.executeFactCheckVerify = function(sessionId) {
    const rows = document.querySelectorAll('.fc-claim-row');
    const claims = [];
    rows.forEach(r => {
        const cb = r.querySelector('.fc-claim-cb');
        const inp = r.querySelector('.fc-claim-input');
        if (cb && cb.checked && inp && inp.value.trim().length > 0) {
            claims.push(inp.value.trim());
        }
    });

    if (claims.length === 0) {
        alert('Please select or add at least one claim to verify.');
        return;
    }

    const review = document.getElementById('fc-review');
    const prog = document.getElementById('fc-progress');
    if (review) review.style.display = 'none';
    if (prog) prog.style.display = 'block';

    const logBox = document.getElementById('fc-log-box');
    if (logBox) logBox.innerHTML = '';
    const bar = document.getElementById('fc-progress-bar');
    if (bar) bar.style.width = '5%';
    const txt = document.getElementById('fc-status-txt');
    if (txt) txt.textContent = 'Connecting crawler...';

    if (MobileCoach.isServerless()) {
        if (txt) txt.textContent = 'Verifying claims on device...';
        if (bar) bar.style.width = '50%';
        MobileCoach.verifyClaimsLocal(sessionId, claims).then(data => {
            if (bar) bar.style.width = '100%';
            if (window.renderFactCheckResults) window.renderFactCheckResults(data);
            loadDashboard();
        }).catch(err => {
            if (txt) txt.textContent = 'Error: ' + err.message;
        });
        return;
    }

    connectSSE();

    fetch('/api/factcheck/verify', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({session_id: sessionId, claims: claims})
    }).catch(err => console.error(err));
};

window.switchModalTab = function(tab) {
    const rTab = document.getElementById('mtab-1');
    const fTab = document.getElementById('mtab-2');
    const mTab = document.getElementById('mtab-3');
    const rView = document.getElementById('mview-report');
    const fView = document.getElementById('mview-factcheck');
    const mView = document.getElementById('mview-mentor');
    if (!rTab) return;

    [rTab, fTab, mTab].forEach(t => {
        if (t) {
            t.style.background = 'transparent';
            t.style.color = '#7a7085';
            t.style.border = 'none';
        }
    });
    [rView, fView, mView].forEach(v => { if(v) v.style.display = 'none'; });

    const activeStyle = (el) => {
        el.style.background = 'rgba(133,57,165,0.25)';
        el.style.color = '#a855cc';
        el.style.border = '1px solid rgba(133,57,165,0.4)';
    };

    if (tab === 'report') {
        activeStyle(rTab);
        rView.style.display = 'block';
    } else if (tab === 'factcheck') {
        activeStyle(fTab);
        fView.style.display = 'block';
    } else if (tab === 'mentor') {
        activeStyle(mTab);
        mView.style.display = 'flex';
    }
};


// Removed legacy duplicate triggerReanalyze & startFactCheck

// â”€â”€â”€ MENTOR INTERFACE â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function parseMarkdown(text) {
    return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/__(.*?)__/g, '<u>$1</u>')
        .replace(/\n/g, '<br>');
}

let mentorSource = null;

window.appendMentorNode = function(text, role) {
    const box = document.getElementById('mentor-chat-box');
    if (!box) return null;
    const div = document.createElement('div');
    if (role === 'ai') {
        div.style.cssText = "align-self:flex-start; background:rgba(133,57,165,0.15); border:1px solid rgba(133,57,165,0.3); padding:10px 14px; border-radius:8px; max-width:85%; color:white; font-size:15px; font-family:'Inter', 'Segoe UI', sans-serif; line-height:1.6;";
    } else {
        div.style.cssText = "align-self:flex-end; background:var(--surface); border:1px solid rgba(255,255,255,0.1); padding:10px 14px; border-radius:8px; max-width:85%; color:white; font-size:15px; font-family:'Inter', 'Segoe UI', sans-serif; line-height:1.6;";
    }
    div.dataset.raw = text;
    div.innerHTML = parseMarkdown(text);
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
};

window.startMentor = async function(sessionId) {
    document.getElementById('mentor-setup').style.display = 'none';
    
    if (MobileCoach.isServerless()) {
        await MobileCoach.mentorInitLocal(sessionId);
        document.getElementById('mentor-controls').style.display = 'flex';
        requestMentorStream(sessionId, '__INIT__');
        return;
    }

    // Init backend
    await fetch('/api/mentor_init', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId })
    });

    document.getElementById('mentor-controls').style.display = 'flex';
    requestMentorStream(sessionId, '__INIT__');
};

window.sendMentorMsg = function(sessionId) {
    const input = document.getElementById('mentor-input');
    const msg = input.value.trim();
    if(!msg) return;
    
    appendMentorNode(msg, 'user');
    input.value = '';
    
    requestMentorStream(sessionId, msg);
};

window.requestMentorStream = function(sessionId, msg) {
    if (MobileCoach.isServerless()) {
        const node = appendMentorNode('⏳ Thinking...', 'ai');
        MobileCoach.mentorChatLocal(sessionId, msg).then(reply => {
            node.dataset.raw = reply;
            const match = node.dataset.raw.match(/<CHANGE_SCORE:\s*(\d+)>/);
            if (match) {
                const newScore = match[1];
                node.dataset.raw = node.dataset.raw.replace(/<CHANGE_SCORE:\s*\d+>/, '').trim();
                MobileCoach.updateScore(sessionId, parseInt(newScore));
                node.innerHTML = parseMarkdown(node.dataset.raw) + `<br><br><span style="color:var(--cyan); font-weight:bold;">[ SCORE OFFICIALLY UPGRADED TO ${newScore} ]</span>`;
                loadDashboard();
            } else {
                node.innerHTML = parseMarkdown(reply);
            }
        }).catch(err => {
            node.innerHTML = 'Error: ' + err.message;
        });
        return;
    }

    if (mentorSource) mentorSource.close();
    
    mentorSource = new EventSource(`/api/mentor_stream?session_id=${sessionId}&msg=${encodeURIComponent(msg)}`);
    const node = appendMentorNode('', 'ai');
    
    mentorSource.onmessage = function(e) {
        if (e.data === '[DONE]') {
            mentorSource.close();
            mentorSource = null;
            
            // Check for score logic
            const match = node.dataset.raw.match(/<CHANGE_SCORE:\s*(\d+)>/);
            if (match) {
                const newScore = match[1];
                node.dataset.raw = node.dataset.raw.replace(/<CHANGE_SCORE:\s*\d+>/, '').trim();
                node.innerHTML = parseMarkdown(node.dataset.raw);
                fetch('/api/update_score', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ session_id: sessionId, score: parseInt(newScore) })
                });
                // Small pulse or notification
                node.style.border = "1px solid var(--cyan)";
                node.innerHTML += `<br><br><span style="color:var(--cyan); font-weight:bold;">[ SCORE OFFICIALLY UPGRADED TO ${newScore} ]</span>`;
            }
            return;
        }
        const data = JSON.parse(e.data);
        node.dataset.raw += data.text;
        node.innerHTML = parseMarkdown(node.dataset.raw);
        const box = document.getElementById('mentor-chat-box');
        box.scrollTop = box.scrollHeight;
    };
    
    mentorSource.onerror = function(e) {
        mentorSource.close();
        mentorSource = null;
    };
};


window.renderFactCheckResults = function(data) {
    const setup = document.getElementById('fc-setup');
    const review = document.getElementById('fc-review');
    const prog  = document.getElementById('fc-progress');
    const res   = document.getElementById('fc-results');
    if (setup) setup.style.display = 'none';
    if (review) review.style.display = 'none';
    if (prog)  prog.style.display  = 'none';
    if (!res)  return;

    res.style.display = 'flex';
    
    // In case the data is still a string (e.g., from double-stringified DB or SSE), parse it
    if (typeof data === 'string') {
        try { data = JSON.parse(data); } catch(e) { }
    }

    if (!data || !data.results || data.results.length === 0) {
        res.innerHTML = '<p class="empty-text">No claims could be extracted from this session.</p>';
        return;
    }


    // â”€â”€ TEMP DEV RESET BUTTON â€” remove after testing â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    const sessionIdForReset = window.__currentFactCheckSessionId || '';
    const resetBar = `<div style="display:flex; justify-content:flex-end; width:100%; margin-bottom:8px;">
        <button onclick="resetFactCheck('${sessionIdForReset}', this)" style="background:rgba(241,112,0,0.1); border:1px solid rgba(241,112,0,0.4); color:var(--orange); font-size:11px; font-weight:700; padding:4px 12px; border-radius:20px; cursor:pointer; letter-spacing:0.5px;">🗑️ RESET & RE-RUN [DEV]</button>
    </div>`;
    // â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


    const verdictColor = (v) => {
        v = (v || '').toLowerCase();
        if (v.includes('true'))    return 'var(--cyan)';
        if (v.includes('false'))   return '#F13030';
        if (v.includes('partial')) return 'var(--orange)';
        return '#7a7085';
    };

    res.innerHTML = resetBar + data.results.map((r, idx) => {
        const col = verdictColor(r.verdict);
        return `
        <div style="background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.07); border-radius:12px; padding:18px; width:100%; box-sizing:border-box;">

            <!-- Header -->
            <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:14px; flex-wrap:wrap; gap:8px;">
                <div style="display:flex; align-items:center; gap:10px;">
                    <span style="background:rgba(133,57,165,0.2); color:var(--purple); font-weight:700; font-size:11px; padding:3px 9px; border-radius:20px;">CLAIM ${idx + 1}</span>
                    <span style="background:rgba(255,255,255,0.05); color:${col}; font-weight:700; font-size:11px; padding:3px 9px; border-radius:20px; border:1px solid ${col};">${r.verdict || 'Unverifiable'}</span>
                </div>
                ${r.citation_url ? `<a href="${r.citation_url}" target="_blank" style="font-size:11px; color:var(--cyan); text-decoration:underline; white-space:nowrap;">🔗 Source</a>` : ''}
            </div>

            <!-- What Was Said -->
            <div style="margin-bottom:12px; padding:10px 12px; background:rgba(133,57,165,0.06); border-left:3px solid rgba(133,57,165,0.4); border-radius:6px;">
                <span style="font-size:10px; font-weight:700; color:var(--purple); text-transform:uppercase; letter-spacing:1px; display:block; margin-bottom:4px;">What You Said</span>
                <p style="font-size:13.5px; color:var(--text); margin:0; line-height:1.5;">"${r.what_was_said || r.claim}"</p>
            </div>

            <!-- What Is Real -->
            <div style="margin-bottom:12px; padding:10px 12px; background:rgba(4,192,128,0.04); border-left:3px solid rgba(4,192,128,0.4); border-radius:6px;">
                <span style="font-size:10px; font-weight:700; color:var(--cyan); text-transform:uppercase; letter-spacing:1px; display:block; margin-bottom:4px;">What Is Real</span>
                <p style="font-size:13px; color:var(--muted); margin:0; line-height:1.55;">${r.what_is_real || r.explanation || 'â€”'}</p>
            </div>

            <!-- Correct Perspective -->
            <div style="margin-bottom:12px; padding:10px 12px; background:rgba(255,255,255,0.02); border-left:3px solid rgba(255,255,255,0.12); border-radius:6px;">
                <span style="font-size:10px; font-weight:700; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px; display:block; margin-bottom:4px;">Correct Perspective</span>
                <p style="font-size:13px; color:var(--muted); margin:0; line-height:1.55;">${r.correct_perspective || 'â€”'}</p>
            </div>

            <!-- Improvement Tip -->
            <div style="padding:10px 12px; background:rgba(241,112,0,0.05); border-left:3px solid rgba(241,112,0,0.35); border-radius:6px;">
                <span style="font-size:10px; font-weight:700; color:var(--orange); text-transform:uppercase; letter-spacing:1px; display:block; margin-bottom:4px;">Improvement Tip</span>
                <p style="font-size:13px; color:var(--muted); margin:0; line-height:1.55;">${r.improvement_tip || 'â€”'}</p>
            </div>

        </div>`;
    }).join('');
};

// â”€â”€ TEMP DEV â€” Reset factcheck for re-testing â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
window.resetFactCheck = async function(sessionId, btn) {
    if (!sessionId) { alert('No session ID found.'); return; }
    btn.textContent = 'Resetting...';
    btn.disabled = true;
    await fetch('/api/reset_factcheck', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({session_id: sessionId})
    });
    // Reset UI to default initiate state
    const setup = document.getElementById('fc-setup');
    const review = document.getElementById('fc-review');
    const prog  = document.getElementById('fc-progress');
    const res   = document.getElementById('fc-results');
    if (setup) {
        setup.style.display = 'block';
        const startBtn = setup.querySelector('.cta-btn');
        if (startBtn) {
            startBtn.disabled = false;
            startBtn.textContent = '🔍 Extract & Review Claims';
        }
    }
    if (review) review.style.display = 'none';
    if (prog)  prog.style.display  = 'none';
    if (res)   { res.style.display = 'none'; res.innerHTML = ''; }
};
// â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


window.openModal = openModal;

if (modalCloseBtn) {
    modalCloseBtn.addEventListener('click', () => modal.classList.add('hidden'));
}
modal?.querySelector('.modal-backdrop')?.addEventListener('click', () => modal.classList.add('hidden'));

window.switchGuideTab = function(tab) {
    const btnOverview = document.getElementById('guide-tab-btn-overview');
    const btnPrep = document.getElementById('guide-tab-btn-prep');
    const viewOverview = document.getElementById('guide-view-overview');
    const viewPrep = document.getElementById('guide-view-prep');

    if (!btnOverview || !btnPrep) return;

    if (tab === 'overview') {
        btnOverview.style.background = 'var(--purple)';
        btnOverview.style.color = '#fff';
        btnPrep.style.background = 'transparent';
        btnPrep.style.color = 'var(--text-muted)';
        if (viewOverview) viewOverview.style.display = 'block';
        if (viewPrep) viewPrep.style.display = 'none';
    } else if (tab === 'prep') {
        btnPrep.style.background = 'var(--purple)';
        btnPrep.style.color = '#fff';
        btnOverview.style.background = 'transparent';
        btnOverview.style.color = 'var(--text-muted)';
        if (viewOverview) viewOverview.style.display = 'none';
        if (viewPrep) viewPrep.style.display = 'flex';
    }
};

// Guide Modal Events
const guideBtn = $('guide-btn');
const guideModal = $('guide-modal');
const guideCloseBtn = $('guide-close-btn');

if (guideBtn && guideModal) {
    guideBtn.addEventListener('click', () => guideModal.classList.remove('hidden'));
}
if (guideCloseBtn && guideModal) {
    guideCloseBtn.addEventListener('click', () => guideModal.classList.add('hidden'));
}
guideModal?.querySelector('.modal-backdrop')?.addEventListener('click', () => guideModal.classList.add('hidden'));


// â”€â”€â”€ VOICE ORB (Canvas animation) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const orbCanvas = $('voice-orb-canvas');
const orbCtx    = orbCanvas ? orbCanvas.getContext('2d') : null;
let   orbVolume = 0;
let   orbState  = 'IDLE'; // LISTENING | THINKING | SPEAKING | IDLE

function renderOrb() {
    if (!orbCtx) return;
    const W = orbCanvas.width, H = orbCanvas.height;
    orbCtx.clearRect(0, 0, W, H);

    const cx = W / 2, cy = H / 2;
    const baseR = 45;
    const volBump = orbState === 'LISTENING' ? orbVolume * 120 : 0;
    const r = baseR + volBump;

    // Pulse colour based on state
    const colMap = {
        LISTENING: C.cyan,
        THINKING:  C.purple,
        SPEAKING:  C.yellow,
        IDLE:      C.muted,
    };
    const col = colMap[orbState] || C.muted;

    // Glow
    const glow = orbCtx.createRadialGradient(cx, cy, 0, cx, cy, r * 2.5);
    glow.addColorStop(0, col + '44');
    glow.addColorStop(1, 'transparent');
    orbCtx.beginPath();
    orbCtx.arc(cx, cy, r * 2.5, 0, Math.PI * 2);
    orbCtx.fillStyle = glow;
    orbCtx.fill();

    // Core orb
    const grad = orbCtx.createRadialGradient(cx - r * 0.25, cy - r * 0.25, 0, cx, cy, r);
    grad.addColorStop(0, '#ffffff');
    grad.addColorStop(0.4, col);
    grad.addColorStop(1, C.purpleDeep);
    orbCtx.beginPath();
    orbCtx.arc(cx, cy, r, 0, Math.PI * 2);
    orbCtx.fillStyle = grad;
    orbCtx.fill();

    requestAnimationFrame(renderOrb);
}
if (orbCtx) renderOrb();

// â”€â”€â”€ SSE LIVE STREAMING â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
let eventSource = null;

function connectSSE() {
    if (MobileCoach.isServerless()) return;
    if (eventSource) return;
    eventSource = new EventSource('/api/stream');

    eventSource.addEventListener('factcheck_status', e => {
        const data = JSON.parse(e.data);
        const txt = document.getElementById('fc-status-txt');
        const bar = document.getElementById('fc-progress-bar');
        if (txt) txt.textContent = data.state;
        if (bar) bar.style.width = data.progress + '%';
    });

    eventSource.addEventListener('factcheck_complete', e => {
        try {
            const data = JSON.parse(e.data);
            if (window.renderFactCheckResults) window.renderFactCheckResults(data);
            if (window.__currentModalSession) {
                window.__currentModalSession.fact_check_json = JSON.stringify(data);
            }
            loadDashboard();
        } catch(err) {
            console.error('Error handling factcheck_complete:', err);
        }
    });

    eventSource.addEventListener('analysis_complete', e => {
        try {
            const data = JSON.parse(e.data);
            const sid = data.session_id;
            const fb = data.feedback;
            console.log('⚡ SSE: analysis_complete received for session:', sid);
            
            // Silently reload dashboard cards & metrics
            loadDashboard();
            
            // If the user currently has this session open in the modal, update it live!
            if (window.__currentModalSessionId === sid) {
                const updatedSession = Object.assign({}, window.__currentModalSession || {}, {
                    feedback: fb,
                    feedback_json: JSON.stringify(fb),
                    fluency_score: fb.fluency_score || fb.metrics?.fluency_score
                });
                window.openModal(updatedSession);
            }
        } catch(err) {
            console.error('Error handling analysis_complete:', err);
        }
    });

    eventSource.addEventListener('factcheck_log', e => {
        const data = JSON.parse(e.data);
        const box = document.getElementById('fc-log-box');
        if (box) {
            const line = document.createElement('div');
            const ts = new Date().toLocaleTimeString('en-GB', {hour:'2-digit', minute:'2-digit', second:'2-digit'});
            const color = data.msg.includes('[ERROR]') ? '#c0504d' :
                          data.msg.includes('[VERDICT]') ? '#a855cc' :
                          data.msg.includes('[WEB]') ? '#04C080' :
                          data.msg.includes('[LLM]') ? '#F17000' :
                          data.msg.includes('[DONE]') ? '#c0d03f' : '#7a9f7a';
            line.style.color = color;
            line.textContent = `[${ts}] ${data.msg}`;
            box.appendChild(line);
            box.scrollTop = box.scrollHeight;
        }
    });

    eventSource.addEventListener('setup_progress', e => {
        const data = JSON.parse(e.data);
        const txt = document.getElementById('live-setup-txt');
        const bar = document.getElementById('live-setup-bar');
        const overlay = document.getElementById('live-setup-overlay');
        
        if (txt) txt.textContent = data.message;
        if (bar) bar.style.width = data.progress + '%';
        
        if (data.progress >= 100) {
            setTimeout(() => {
                if (overlay) overlay.style.display = 'none';
            }, 600);
        }
    });

    eventSource.addEventListener('state', e => {
        const state = JSON.parse(e.data);
        orbState = state;

        // Badge text + class
        stateIndicator.textContent = state;
        stateIndicator.className   = `state-badge ${state}`;

        // Pulse rings active only when LISTENING
        if (state === 'LISTENING') {
            pulseRing1.classList.add('active');
            pulseRing2.classList.add('active');
        } else {
            pulseRing1.classList.remove('active');
            pulseRing2.classList.remove('active');
        }
    });

    eventSource.addEventListener('volume', e => {
        if (orbState !== 'LISTENING') { orbVolume = 0; return; }
        const d = JSON.parse(e.data);
        // Smooth RMS volume into 0â€“1
        orbVolume = Math.min(d.vo * 15, 1);
    });

    eventSource.addEventListener('transcript_user', e => {
        const { text } = JSON.parse(e.data);
        appendBubble(text, 'bubble-user');
    });

    eventSource.addEventListener('transcript_ai', e => {
        const { text } = JSON.parse(e.data);
        appendBubble(text, 'bubble-ai');
    });

    eventSource.addEventListener('transcript_sys', e => {
        const { text } = JSON.parse(e.data);
        appendSysMsg(text);
    });

    eventSource.addEventListener('session_complete', e => {
        const { session_id } = JSON.parse(e.data);
        showTab('dashboard');
        
        loadDashboard().then((sessions) => {
            if (sessions) {
                const session = sessions.find(s => s.session_id === session_id);
                if (session) {
                    openModal(session);
                }
            }
        });
    });

    eventSource.onerror = () => {
        if (eventSource) {
            eventSource.close();
            eventSource = null;
        }
        setTimeout(connectSSE, 3000);
    };
}

function appendBubble(text, cls) {
    const div = document.createElement('div');
    div.className = `bubble ${cls}`;
    div.textContent = text;
    transcriptBox.appendChild(div);
    transcriptBox.scrollTop = transcriptBox.scrollHeight;
}

function appendSysMsg(msg) {
    const div = document.createElement('div');
    div.className = 'sys-msg';
    div.textContent = msg;
    transcriptBox.appendChild(div);
    transcriptBox.scrollTop = transcriptBox.scrollHeight;
}

// â”€â”€â”€ START SESSION BUTTON â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
startBtn.addEventListener('click', () => {
    const scenario   = $('scenario-select').value;
    const difficulty = $('difficulty-select').value;
    
    const genre = $('genre-select') ? $('genre-select').value : '';
    const custom_genre = $('custom-genre') ? $('custom-genre').value : '';
    const topic_keywords = $('topic-keywords') ? $('topic-keywords').value : '';

    arenaSetup.classList.add('hidden');
    arenaActive.classList.remove('hidden');
    arenaActive.style.display = 'grid'; // override hidden
    
    const overlay = document.getElementById('live-setup-overlay');
    if (IS_MOBILE_DEVICE || MobileCoach.isServerless()) {
        if (overlay) overlay.style.display = 'none';
        browserSessionId = 'mob_' + Date.now();
        browserHistory = [];
        browserUtterances = [];
        MobileCoach.logEvent(browserSessionId, 'SESSION', `Started (${genre}, ${difficulty})`);
        appendSysMsg('Mobile Serverless Voice Mode active (stored on device).');
        const opening = `Welcome! Let's debate ${genre}${topic_keywords ? ' (' + topic_keywords + ')' : ''}. State your core Point, Reason, Example, and Point+.`;
        appendBubble(opening, 'ai');
        browserHistory.push({ role: 'assistant', content: opening });
        browserUtterances.push({ speaker: 'ai', turn_number: 0, raw_text: opening });
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        const startPhoneMic = () => {
            if (!SpeechRec) { appendSysMsg('SpeechRecognition unavailable — type your answer below!'); setMobileOrbState('IDLE'); return; }
            setMobileOrbState('LISTENING');
            const rec = new SpeechRec();
            activePhoneRec = rec;
            rec.lang = 'en-US';
            rec.interimResults = false;
            rec.onresult = async (ev) => {
                activePhoneRec = null;
                const txt = ev.results[0][0].transcript;
                await sendBrowserTurn(txt, startPhoneMic);
            };
            rec.onerror = (e) => {
                activePhoneRec = null;
                appendSysMsg('Mic note: ' + e.error + ' (you can also type below)');
                setMobileOrbState('IDLE');
            };
            try { rec.start(); } catch (e) { appendSysMsg('Mic start err: ' + e.message); }
        };
        speakBrowserTTS(opening, startPhoneMic);
        return;
    }

    if (overlay) overlay.style.display = 'flex';

    appendSysMsg('Initializing AI Agents...');

    let payload = { scenario, difficulty };
    if (scenario === 'impromptu_speaking') {
        payload.genre = genre;
        payload.custom_genre = custom_genre;
        payload.topic_keywords = topic_keywords;
    }

    fetch('/api/start_session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    })
    .then(r => r.json())
    .then(() => {
        appendSysMsg('All engines active. Speak now!');
        if (MobileCoach.isServerless()) {
        if (txt) txt.textContent = 'Verifying claims on device...';
        if (bar) bar.style.width = '50%';
        MobileCoach.verifyClaimsLocal(sessionId, claims).then(data => {
            if (bar) bar.style.width = '100%';
            if (window.renderFactCheckResults) window.renderFactCheckResults(data);
            loadDashboard();
        }).catch(err => {
            if (txt) txt.textContent = 'Error: ' + err.message;
        });
        return;
    }

    connectSSE();
    })
    .catch(err => {
        console.error(err);
        appendSysMsg('ERROR: Could not start session. Is web_app.py running?');
    });
});

if (autosendToggle) {
    autosendToggle.addEventListener('change', (e) => {
        const enabled = e.target.checked;
        if (manualSendBtn) manualSendBtn.style.display = enabled ? 'none' : 'block';
        fetch('/api/toggle_autosend', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled })
        }).catch(err => console.error(err));
    });
}

if (manualSendBtn) {
    manualSendBtn.addEventListener('click', () => {
        if (IS_MOBILE_DEVICE && activePhoneRec) {
            try { activePhoneRec.stop(); } catch (e) {}
            return;
        }
        fetch('/api/manual_send', { method: 'POST' }).catch(err => console.error(err));
    });
}

if (endSessionBtn) {
    endSessionBtn.addEventListener('click', async () => {
        if (IS_MOBILE_DEVICE || MobileCoach.isServerless()) {
            if (activePhoneRec) { try { activePhoneRec.stop(); } catch (e) {} activePhoneRec = null; }
            if ('speechSynthesis' in window) window.speechSynthesis.cancel();
            setMobileOrbState('IDLE');
            endSessionBtn.innerText = "Analyzing...";
            endSessionBtn.style.opacity = "0.5";
            if (browserSessionId && MobileCoach.isServerless()) {
                try {
                    await MobileCoach.analyzeSessionLocal(browserSessionId);
                } catch (e) {
                    console.warn('Local analysis skipped:', e.message);
                }
            }
            if ($('arena-active')) $('arena-active').classList.add('hidden');
            if ($('arena-setup')) $('arena-setup').classList.remove('hidden');
            endSessionBtn.innerText = "End Session";
            endSessionBtn.style.opacity = "1";
            loadDashboard();
            showTab('dashboard');
            return;
        }
        fetch('/api/end_session', { method: 'POST' }).catch(err => console.error(err));
        
        // Reset local UI immediately
        endSessionBtn.innerText = "Ending...";
        endSessionBtn.style.opacity = "0.5";
        endSessionBtn.style.pointerEvents = "none";
        
        // After 2.5s gracefully hide live arena and refresh dashboard
        setTimeout(() => {
            if ($('arena-active')) $('arena-active').classList.add('hidden');
            if ($('start-btn')) {
                $('start-btn').innerText = "Initialize Agents";
                $('start-btn').disabled = false;
            }
            endSessionBtn.innerText = "End Session";
            endSessionBtn.style.opacity = "1";
            endSessionBtn.style.pointerEvents = "auto";
            loadDashboard();
        }, 2500);
    });
}

const pauseSessionBtn = document.getElementById('pause-session-btn');
let isSessionPaused = false;
let autoSendBeforePause = true;

if (pauseSessionBtn) {
    pauseSessionBtn.addEventListener('click', () => {
        isSessionPaused = !isSessionPaused;
        
        const autoSendCb = document.getElementById('autosend-toggle');
        const stateInd = document.getElementById('ai-state-indicator');
        const orbStage = document.getElementById('orb-stage');
        
        if (isSessionPaused) {
            // Morph to green play button
            pauseSessionBtn.innerHTML = `
                <svg width="14" height="14" viewBox="0 0 24 24" fill="#04C080">
                    <polygon points="5,3 19,12 5,21"/>
                </svg>
            `;
            pauseSessionBtn.style.borderColor = "#04C080";
            pauseSessionBtn.style.background = "rgba(4,192,128,0.1)";
            
            // UI Tweaks
            if (stateInd) {
                stateInd.innerText = "PAUSED";
                stateInd.style.color = "var(--orange)";
                stateInd.style.borderColor = "var(--orange)";
            }
            
            // Stop Visualizer 
            if (orbStage) {
                orbStage.style.transform = "scale(0.8)";
                orbStage.style.opacity = "0.5";
            }
            
            // Remember autosend state to restore it later
            if (autoSendCb) {
                autoSendBeforePause = autoSendCb.checked;
                autoSendCb.checked = false;
                autoSendCb.disabled = true;
            }
        } else {
            // Restore to grey pause button
            pauseSessionBtn.innerHTML = `
                <svg width="14" height="14" viewBox="0 0 24 24" fill="var(--muted)">
                    <rect x="6" y="4" width="4" height="16"/>
                    <rect x="14" y="4" width="4" height="16"/>
                </svg>
            `;
            pauseSessionBtn.style.borderColor = "var(--border)";
            pauseSessionBtn.style.background = "var(--surface-hi)";
            
            // UI Tweaks
            if (stateInd) {
                stateInd.innerText = "LISTENING";
                stateInd.style.color = "var(--white)";
                stateInd.style.borderColor = "rgba(255,255,255,0.2)";
            }
            
            // Restore Visualizer 
            if (orbStage) {
                orbStage.style.transform = "";
                orbStage.style.opacity = "1";
            }
            
            // Restore autosend state
            if (autoSendCb) {
                autoSendCb.disabled = false;
                autoSendCb.checked = autoSendBeforePause;
            }
        }
        
        // Hit backend endpoint
        fetch('/api/pause', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ paused: isSessionPaused })
        }).catch(err => console.error(err));
    });
}

if ($('scenario-select')) {
    $('scenario-select').addEventListener('change', (e) => {
        const io = $('impromptu-options');
        if (io) {
            io.style.display = e.target.value === 'impromptu_speaking' ? 'flex' : 'none';
        }
    });
}
if ($('genre-select')) {
    $('genre-select').addEventListener('change', (e) => {
        const cg = $('custom-genre');
        if (cg) {
            cg.style.display = e.target.value === 'Custom' ? 'block' : 'none';
        }
    });
}

// â”€â”€â”€ CURRICULUM GOALS MECHANICS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async function fetchCurriculumGoals() {
    try {
        let data;
        if (MobileCoach.isServerless()) {
            data = { status: 'success', goals: MobileCoach.getGoals() };
        } else {
            const res = await fetch('/api/goals');
            data = await res.json();
        }
        const listDiv = $('curriculum-goals-list');
        if (!listDiv) return;

        if (!data.goals || data.goals.length === 0) {
            listDiv.innerHTML = '<p class="empty-text">No active goals. Complete a session to let the Mentor assign them.</p>';
            return;
        }

        listDiv.innerHTML = '';
        data.goals.forEach(g => {
            const isIgnored = g.status === 'ignored';
            const html = `
                <div id="goal-${g.goal_id}" style="background:var(--card-raised); padding:8px 12px; border-radius:6px; border-left: 2px solid ${isIgnored ? 'var(--muted)' : 'var(--purple)'}; display:flex; justify-content:space-between; align-items:center; opacity: ${isIgnored ? 0.6 : 1.0}; margin-bottom: 5px;">
                    <div style="font-size:13px; color:var(--white); flex-grow:1; cursor:pointer;" onclick="alert('Full Definition: ' + '${g.grammar_rule}')">${g.grammar_rule}</div>
                    <div style="display:flex; gap:8px;">
                        <button onclick="toggleGoal(${g.goal_id})" style="background:transparent; border:1px solid var(--muted); border-radius:4px; padding:2px 6px; cursor:pointer; color:var(--muted); font-size:10px;">${isIgnored ? 'Enable' : 'Ignore'}</button>
                        <button onclick="if(confirm('Delete rule?')) deleteGoal(${g.goal_id})" style="background:transparent; border:none; cursor:pointer; color:var(--orange); font-size:14px;" title="Delete">🗑️</button>
                    </div>
                </div>
            `;
            listDiv.insertAdjacentHTML('beforeend', html);
        });
    } catch (e) {
        console.error(e);
    }
}

async function toggleGoal(goalId) {
    if (MobileCoach.isServerless()) {
        MobileCoach.toggleGoal(goalId);
        fetchCurriculumGoals();
        return;
    }
    await fetch('/api/goals/toggle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({goal_id: goalId})
    });
    fetchCurriculumGoals();
}

async function deleteGoal(goalId) {
    if (MobileCoach.isServerless()) {
        MobileCoach.deleteGoal(goalId);
        fetchCurriculumGoals();
        return;
    }
    await fetch('/api/goals/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({goal_id: goalId})
    });
    fetchCurriculumGoals();
}

// ─── SESSION DELETION MECHANICS ─────────────────────────────────────────────
window.deleteSession = async function(sessionId) {
    if(!confirm('Are you sure you want to delete this session?')) return;
    if (MobileCoach.isServerless()) {
        MobileCoach.deleteSession(sessionId);
        loadDashboard();
        return;
    }
    try {
        const res = await fetch('/api/sessions/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({session_id: sessionId})
        });
        const data = await res.json();
        if(data.status === 'success') {
            loadDashboard();
        } else {
            alert('Failed to delete session: ' + data.message);
        }
    } catch (e) {
        console.error(e);
        alert('Error deleting session');
    }
};

window.bulkDeleteSessions = async function(action) {
    const msgs = {
        'all': 'Are you sure you want to delete ALL sessions? This cannot be undone.',
        'old': 'Delete all sessions older than 3 days?',
        'no_analysis': 'Delete all sessions that lack a 5-block analysis?'
    };
    if(!confirm(msgs[action])) return;
    
    // Hide the menu
    const menu = document.getElementById('session-settings-menu');
    if (menu) menu.style.display = 'none';
    
    if (MobileCoach.isServerless()) {
        MobileCoach.bulkDeleteSessions(action);
        loadDashboard();
        return;
    }
    
    try {
        const res = await fetch('/api/sessions/bulk_delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({action: action})
        });
        const data = await res.json();
        if(data.status === 'success') {
            loadDashboard();
        } else {
            alert('Failed to bulk delete sessions: ' + data.message);
        }
    } catch (e) {
        console.error(e);
        alert('Error bulk deleting sessions');
    }
};

// ─── BOOT ─────────────────────────────────────────────────────────
loadDashboard();
connectSSE();


