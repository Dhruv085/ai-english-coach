from profiler import profile_func
import threading
import sqlite3
import json
from flask import Flask, jsonify, render_template, Response, request
import config
import event_bus

app = Flask(__name__)

def get_db_connection():
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/sessions')
@profile_func('API')
def get_sessions():
    try:
        conn = get_db_connection()
        sessions = conn.execute('SELECT * FROM sessions ORDER BY started_at DESC').fetchall()
        
        session_data = []
        for s in sessions:
            s_dict = dict(s)
            
            utterances = conn.execute(
                'SELECT speaker, raw_text, duration_sec, pause_before_sec, filler_count FROM utterances WHERE session_id = ? ORDER BY turn_number ASC',
                (s['session_id'],)
            ).fetchall()
            
            user_utterances = [u for u in utterances if u['speaker'] == 'user']
            
            s_dict['total_turns'] = len(utterances)
            s_dict['user_turns'] = len(user_utterances)
            
            feedback = s_dict.get('feedback_json')
            if feedback:
                try:
                    s_dict['feedback'] = json.loads(feedback)
                except json.JSONDecodeError:
                    s_dict['feedback'] = None
            else:
                s_dict['feedback'] = None
                
            session_data.append(s_dict)
            
        conn.close()
        return jsonify({"status": "success", "sessions": session_data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/ai_mode', methods=['GET', 'POST'])
def api_ai_mode():
    import ai_router
    if request.method == 'GET':
        return jsonify({
            "status": "success",
            "mode": ai_router.get_mode(),
            "has_gemini_key": bool(ai_router._get_gemini_key()),
            "has_groq_key": bool(ai_router._get_groq_key()),
        })
    data = request.json or {}
    mode = data.get('mode', 'hybrid')
    gemini_key = data.get('gemini_key')
    groq_key = data.get('groq_key')
    ai_router.set_mode(mode, gemini_key=gemini_key, groq_key=groq_key)
    return jsonify({"status": "success", "mode": ai_router.get_mode()})

@app.route('/api/chat_turn', methods=['POST'])
@profile_func('API')
def chat_turn():
    """Stateless/lightweight turn endpoint for Mobile / Browser Web Speech API mode."""
    import ai_router, time
    from session_manager import SessionManager
    from profiler import SessionTimelineLogger
    t0 = time.perf_counter()
    data = request.json or {}
    user_text = (data.get('user_text') or '').strip()
    if not user_text:
        return jsonify({"status": "error", "message": "empty user_text"}), 400

    session_id = data.get('session_id')
    difficulty = data.get('difficulty', 'intermediate')
    genre = data.get('genre', 'Philosophy')
    history = data.get('history', [])

    sm = SessionManager()
    if not session_id:
        session_id = sm.start_session("impromptu_speaking", difficulty)
        SessionTimelineLogger.start(session_id, mode=ai_router.get_mode(), device="Mobile")
    SessionTimelineLogger.log("MOBILE", f"User spoke: {user_text[:80]}")
    print(f"[{time.strftime('%H:%M:%S')}] [MOBILE] User: {user_text}", flush=True)

    system_prompt = (
        f"You are an elite communication coach for Impromptu Speaking ({genre}, {difficulty}). "
        "Challenge the speaker using Socratic pressure and the PREP+ framework. "
        "Do not use markdown asterisks."
    )
    messages = [{"role": "system", "content": system_prompt}] + history + [{"role": "user", "content": user_text}]

    ai_reply = ai_router.generate_text(messages, task_type="chat", temperature=0.8, max_tokens=1024)
    clean_reply = ai_reply.replace("**", "").replace("*", "").strip()
    spoken_reply = clean_reply[:280].rsplit(" ", 1)[0] + "." if len(clean_reply) > 280 else clean_reply

    turn_num = (len(history) // 2) + 1
    sm.log_utterance(session_id, "user", turn_num, user_text, [], 0.0, [])
    sm.log_utterance(session_id, "ai", turn_num, clean_reply, [], 0.0, [])
    sm.close()

    return jsonify({
        "status": "success",
        "session_id": session_id,
        "ai_reply": clean_reply,
        "spoken_reply": spoken_reply,
    })

@app.route('/api/start_session', methods=['POST'])
@profile_func('API')
def start_session():
    data = request.json or {}
    scenario = data.get('scenario', 'coffee_shop')
    difficulty = data.get('difficulty', 'intermediate')
    genre = data.get('genre', '')
    custom_genre = data.get('custom_genre', '')
    topic_keywords = data.get('topic_keywords', '')
    
    # Broadcast UI transition to LIVE mode
    event_bus.bus.publish("system", "STARTING_ENGINES")
    
    # Run the main blocking loop in a background thread so Flask doesn't freeze
    from main import run_session
    t = threading.Thread(target=run_session, args=(scenario, difficulty, genre, custom_genre, topic_keywords), daemon=True)
    t.start()
    
    return jsonify({"status": "started", "scenario": scenario})

@app.route('/api/factcheck/extract', methods=['POST'])
@profile_func('API')
def factcheck_extract():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
    try:
        from fact_checker import FactChecker
        fc = FactChecker()
        claims = fc.extract_candidate_claims(session_id)
        return jsonify({"status": "ok", "session_id": session_id, "claims": claims})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/factcheck/verify', methods=['POST'])
@profile_func('API')
def factcheck_verify():
    data = request.json or {}
    session_id = data.get('session_id')
    claims = data.get('claims', [])
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
    
    from fact_checker import FactChecker
    t = threading.Thread(target=FactChecker().verify_claims, args=(session_id, claims), daemon=True)
    t.start()
    return jsonify({"status": "started", "session_id": session_id, "claim_count": len(claims)})

@app.route('/api/start_factcheck', methods=['POST'])
@profile_func('API')
def start_factcheck():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
        
    from fact_checker import FactChecker
    t = threading.Thread(target=FactChecker().run_fact_check, args=(session_id,), daemon=True)
    t.start()
    
    return jsonify({"status": "started"})

@app.route('/api/toggle_autosend', methods=['POST'])
def toggle_autosend():
    import stt_engine
    data = request.json or {}
    stt_engine.AUTOSEND_ENABLED = data.get('enabled', True)
    return jsonify({"status": "success", "autosend": stt_engine.AUTOSEND_ENABLED})

@app.route('/api/manual_send', methods=['POST'])
def manual_send():
    import stt_engine
    stt_engine.MANUAL_SEND_TRIGGERED = True
    return jsonify({"status": "success"})

@app.route('/api/end_session', methods=['POST'])
@profile_func('API')
def end_session():
    import stt_engine, sounddevice as sd
    stt_engine.END_SESSION_TRIGGERED = True
    try:
        sd.stop()
    except Exception:
        pass
    return jsonify({"status": "success", "message": "Termination signal sent and audio stopped"})

@app.route('/api/pause', methods=['POST'])
def pause_session():
    import stt_engine, sounddevice as sd
    data = request.json or {}
    is_paused = data.get('paused', False)
    stt_engine.SESSION_PAUSED = is_paused
    if is_paused:
        try:
            sd.stop()
        except Exception:
            pass
    return jsonify({"status": "success", "paused": is_paused})

@app.route('/api/stream')
def stream_events():
    def event_stream():
        q = event_bus.bus.subscribe()
        try:
            while True:
                msg = q.get()
                yield msg
        except GeneratorExit:
            pass
        finally:
            event_bus.bus.unsubscribe(q)
    return Response(event_stream(), content_type='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


active_mentors = {}

@app.route('/api/mentor_init', methods=['POST'])
@profile_func('API')
def mentor_init():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error"}), 400
    
    from llm_engine import MentorEngine
    from session_manager import SessionManager
    sm = SessionManager()
    mentor = MentorEngine(session_id, sm)
    sm.close()
    
    active_mentors[session_id] = mentor
    return jsonify({"status": "initialized"})

@app.route('/api/mentor_stream')
def mentor_stream():
    session_id = request.args.get('session_id')
    msg = request.args.get('msg', '')
    
    if session_id not in active_mentors:
        return Response("event: error\ndata: Mentor not found\n\n", mimetype="text/event-stream")
        
    mentor = active_mentors[session_id]
    
    def generator():
        if msg == "__INIT__":
            stream = mentor.get_first_strike()
        else:
            stream = mentor.chat(msg)
            
        for chunk in stream:
            payload = json.dumps({"text": chunk})
            yield f"data: {payload}\n\n"
            
        yield "data: [DONE]\n\n"
            
    return Response(generator(), mimetype="text/event-stream")

@app.route('/api/reanalyze', methods=['POST'])
@profile_func('API')
def reanalyze():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
    
    def run():
        from analyzer import Analyzer
        from session_manager import SessionManager
        sm = SessionManager()
        Analyzer().analyze_session(session_id, sm)
        sm.close()
        
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return jsonify({"status": "started", "message": "Re-analysis running in background. Refresh in ~60s."})

# â”€â”€ TEMP DEV TOOL â€” delete after fact-checker testing done â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@app.route('/api/reset_factcheck', methods=['POST'])
def reset_factcheck():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
    conn = get_db_connection()
    conn.execute("UPDATE sessions SET fact_check_json = NULL WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "reset"})
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.route('/api/goals', methods=['GET'])
def get_goals():

    try:
        from session_manager import SessionManager
        sm = SessionManager()
        goals = sm.get_all_curriculum_goals()
        sm.close()
        return jsonify({"status": "success", "goals": goals})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/goals/toggle', methods=['POST'])
def toggle_goal():
    data = request.json or {}
    goal_id = data.get('goal_id')
    if goal_id is None:
        return jsonify({"status": "error", "message": "missing goal_id"}), 400
    try:
        from session_manager import SessionManager
        sm = SessionManager()
        sm.toggle_curriculum_goal(goal_id)
        sm.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/goals/delete', methods=['POST'])
def delete_goal():
    data = request.json or {}
    goal_id = data.get('goal_id')
    if goal_id is None:
        return jsonify({"status": "error", "message": "missing goal_id"}), 400
    try:
        from session_manager import SessionManager
        sm = SessionManager()
        sm.delete_curriculum_goal(goal_id)
        sm.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/update_score', methods=['POST'])
def update_score():
    data = request.json or {}
    session_id = data.get('session_id')
    score = data.get('score')
    if not session_id or score is None:
        return jsonify({"status": "error"}), 400
        
    try:
        from session_manager import SessionManager
        sm = SessionManager()
        cursor = sm.conn.cursor()
        cursor.execute("UPDATE sessions SET fluency_score = ? WHERE session_id = ?", (float(score), session_id))
        sm.conn.commit()
        sm.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/sessions/delete', methods=['POST'])
def delete_session():
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"status": "error", "message": "missing session_id"}), 400
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM utterances WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/sessions/bulk_delete', methods=['POST'])
def bulk_delete_sessions():
    data = request.json or {}
    action = data.get('action')
    try:
        conn = get_db_connection()
        if action == 'all':
            conn.execute("DELETE FROM utterances")
            conn.execute("DELETE FROM sessions")
        elif action == 'old':
            conn.execute("DELETE FROM utterances WHERE session_id IN (SELECT session_id FROM sessions WHERE datetime(started_at) < datetime('now', '-3 days'))")
            conn.execute("DELETE FROM sessions WHERE datetime(started_at) < datetime('now', '-3 days')")
        elif action == 'no_analysis':
            # Missing 5 block analysis usually means feedback_json is null or doesn't contain block_A_diagnosis
            conn.execute("DELETE FROM utterances WHERE session_id IN (SELECT session_id FROM sessions WHERE feedback_json IS NULL OR feedback_json NOT LIKE '%block_A_diagnosis%')")
            conn.execute("DELETE FROM sessions WHERE feedback_json IS NULL OR feedback_json NOT LIKE '%block_A_diagnosis%'")
        else:
            conn.close()
            return jsonify({"status": "error", "message": "invalid action"}), 400
        
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    print("ðŸš€ Starting Live AI Coach Server on http://localhost:5000")
    # Using threaded=True allows background streaming properly
    app.run(host='0.0.0.0', port=5000, threaded=True, debug=False)

