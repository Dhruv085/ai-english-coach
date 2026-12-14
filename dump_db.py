import sqlite3

conn = sqlite3.connect('sessions.db')
cursor = conn.execute("SELECT session_id, started_at, fact_check_json FROM sessions ORDER BY started_at DESC")
rows = cursor.fetchall()
conn.close()

with open('dump_all.txt', 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(f"ID: {r[0]} | Time: {r[1]} | FC: {str(r[2])[:100]}\n")
print("Dumped to dump_all.txt")
