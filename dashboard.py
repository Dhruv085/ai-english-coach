import sqlite3
import json
from flask import Flask, jsonify, render_template
import config
from pathlib import Path

app = Flask(__name__)

def get_db_connection():
    # Enforce read-only if possible, or just normal connection
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/sessions')
def get_sessions():
    try:
        conn = get_db_connection()
        # Get all sessions
        sessions = conn.execute('''
            SELECT * FROM sessions 
            ORDER BY started_at DESC
        ''').fetchall()
        
        session_data = []
        for s in sessions:
            s_dict = dict(s)
            
            # Fetch utterances for this session to get more detailed metrics if needed
            utterances = conn.execute('''
                SELECT speaker, raw_text, duration_sec, pause_before_sec, filler_count 
                FROM utterances 
                WHERE session_id = ? 
                ORDER BY turn_number ASC
            ''', (s['session_id'],)).fetchall()
            
            user_utterances = [u for u in utterances if u['speaker'] == 'user']
            
            s_dict['total_turns'] = len(utterances)
            s_dict['user_turns'] = len(user_utterances)
            
            # Parse feedback if available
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

if __name__ == '__main__':
    print("🚀 Starting AI Coach Dashboard on http://localhost:5000")
    app.run(debug=True, port=5000)
