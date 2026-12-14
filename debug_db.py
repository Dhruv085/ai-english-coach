import sqlite3, json
from config import DATABASE_PATH
conn = sqlite3.connect(str(DATABASE_PATH))
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT session_id, scenario_name, fluency_score, feedback_json FROM sessions ORDER BY started_at DESC LIMIT 5').fetchall()
for r in rows:
    fb = json.loads(r['feedback_json']) if r['feedback_json'] else {}
    keys = list(fb.keys()) if fb else []
    print(f"ID: {r['session_id'][:8]}... | scenario: {r['scenario_name']} | score: {r['fluency_score']} | keys: {keys}")
conn.close()
