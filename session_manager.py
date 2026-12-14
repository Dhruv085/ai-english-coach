"""
session_manager.py â€” SQLite database layer.

Handles all read/write operations for sessions and utterances.
No other file touches SQL â€” all database work goes through this class.
"""

import sqlite3
import uuid
import json
import logging
from datetime import datetime
from pathlib import Path
from config import DATABASE_PATH, LOGS_DIR
from profiler import profile_func

# Set up logging
LOGS_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    filename=LOGS_DIR / f"session_{datetime.now().strftime('%Y-%m-%d')}.log",
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


class SessionManager:
    """
    Manages all SQLite database operations.

    Think of this as the record keeper â€” it writes down every detail
    of every conversation so nothing is lost and everything can be analyzed.

    Usage:
        sm = SessionManager()
        session_id = sm.start_session("coffee_shop", "beginner")
        sm.log_utterance(session_id, "user", 1, "Hello", [...], 0.0, [])
        sm.save_feedback(session_id, 7.5, feedback_dict)
        sm.close()
    """

    def __init__(self):
        """Open database connection and create tables if they don't exist yet."""
        try:
            self.conn = sqlite3.connect(str(DATABASE_PATH))
            self.conn.row_factory = sqlite3.Row   # Rows behave like dicts
            self._create_tables()
            logger.info(f"Database opened: {DATABASE_PATH}")
        except Exception as e:
            logger.error(f"Failed to open database: {e}")
            raise

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Table Setup
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _create_tables(self):
        """Create tables if they don't already exist. Safe to call every launch."""
        cursor = self.conn.cursor()
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id      TEXT    PRIMARY KEY,
                scenario_name   TEXT    NOT NULL,
                difficulty      TEXT    NOT NULL,
                started_at      TEXT    NOT NULL,
                ended_at        TEXT,
                total_turns     INTEGER DEFAULT 0,
                fluency_score   REAL,
                feedback_json   TEXT
            );

            CREATE TABLE IF NOT EXISTS utterances (
                utterance_id    INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id      TEXT    NOT NULL,
                speaker         TEXT    NOT NULL,
                turn_number     INTEGER NOT NULL,
                raw_text        TEXT    NOT NULL,
                started_at      REAL,
                ended_at        REAL,
                duration_sec    REAL,
                pause_before_sec REAL   DEFAULT 0.0,
                word_timestamps TEXT    DEFAULT '[]',
                filler_words    TEXT    DEFAULT '[]',
                filler_count    INTEGER DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            );
        """)
        try:
            cursor.execute("ALTER TABLE utterances ADD COLUMN cognitive_fillers INTEGER DEFAULT 0")
            cursor.execute("ALTER TABLE utterances ADD COLUMN structural_fillers INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass # Columns already exist

        try:
            cursor.execute("ALTER TABLE utterances ADD COLUMN ttft_sec REAL DEFAULT 0.0")
            cursor.execute("ALTER TABLE utterances ADD COLUMN tts_duration_sec REAL DEFAULT 0.0")
        except sqlite3.OperationalError:
            pass

        try:
            cursor.execute("ALTER TABLE sessions ADD COLUMN fact_check_json TEXT")
        except sqlite3.OperationalError:
            pass

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS curriculum_goals (
                goal_id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id      TEXT    NOT NULL,
                grammar_rule    TEXT    NOT NULL,
                status          TEXT    DEFAULT 'active',
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            );
        """)

        self.conn.commit()
        logger.debug("Tables verified/created.")

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Session Operations
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def start_session(self, scenario_name: str, difficulty: str) -> str:
        """
        Create a new session record. Returns the session_id (UUID string).

        Args:
            scenario_name: e.g. "coffee_shop"
            difficulty:    e.g. "beginner"

        Returns:
            session_id: unique identifier string for this session
        """
        session_id = str(uuid.uuid4())
        started_at = datetime.now().isoformat()

        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO sessions (session_id, scenario_name, difficulty, started_at) "
            "VALUES (?, ?, ?, ?)",
            (session_id, scenario_name, difficulty, started_at)
        )
        self.conn.commit()
        logger.info(f"Session started: {session_id} | Scenario: {scenario_name} | Difficulty: {difficulty}")
        return session_id

    @profile_func('DATABASE')
    def end_session(self, session_id: str, total_turns: int):
        """
        Mark session as ended. Records the end timestamp and total turns.

        Args:
            session_id:   UUID string from start_session()
            total_turns:  How many exchanges happened
        """
        ended_at = datetime.now().isoformat()
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE sessions SET ended_at = ?, total_turns = ? WHERE session_id = ?",
            (ended_at, total_turns, session_id)
        )
        self.conn.commit()
        logger.info(f"Session ended: {session_id} | Turns: {total_turns}")

    def log_utterance(
        self,
        session_id: str,
        speaker: str,         # "user" or "ai"
        turn_number: int,
        text: str,
        word_timestamps: list,
        pause_before_sec: float,
        filler_words: list,
        cognitive_fillers: int = 0,
        structural_fillers: int = 0,
        started_at: float = 0.0,
        ended_at: float = 0.0,
        duration_sec: float = 0.0,
        ttft_sec: float = 0.0,
        tts_duration_sec: float = 0.0,
    ):
        """
        Save one spoken turn (utterance) to the database.

        Args:
            session_id:       Which session this belongs to
            speaker:          "user" or "ai"
            turn_number:      Which turn in the session (1, 2, 3...)
            text:             The full transcribed/generated text
            word_timestamps:  List of {word, start, end} dicts from Whisper
            pause_before_sec: Silence gap before this utterance started
            filler_words:     List of filler words found (e.g. ["uh", "um"])
            started_at:       Unix timestamp when utterance started
            ended_at:         Unix timestamp when utterance ended
            duration_sec:     How long the utterance lasted
        """
        cursor = self.conn.cursor()
        cursor.execute(
            """INSERT INTO utterances
               (session_id, speaker, turn_number, raw_text,
                started_at, ended_at, duration_sec,
                pause_before_sec, word_timestamps,
                filler_words, filler_count, cognitive_fillers, structural_fillers,
                ttft_sec, tts_duration_sec)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session_id, speaker, turn_number, text,
                started_at, ended_at, duration_sec,
                pause_before_sec,
                json.dumps(word_timestamps),
                json.dumps(filler_words),
                len(filler_words),
                cognitive_fillers,
                structural_fillers,
                ttft_sec,
                tts_duration_sec
            )
        )
        self.conn.commit()
        logger.debug(
            f"Utterance logged | Turn {turn_number} | {speaker}: "
            f'"{text[:60]}{"..." if len(text) > 60 else ""}"'
        )

    def save_feedback(self, session_id: str, fluency_score: float, feedback_dict: dict):
        """
        Save the post-session analysis feedback to the session record.

        Args:
            session_id:    UUID of the session
            fluency_score: Numeric score 0.0â€“10.0
            feedback_dict: Full structured feedback as a Python dict
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE sessions SET fluency_score = ?, feedback_json = ? WHERE session_id = ?",
            (fluency_score, json.dumps(feedback_dict), session_id)
        )
        self.conn.commit()
        logger.info(f"Feedback saved for session {session_id} | Score: {fluency_score}")

    def save_fact_check(self, session_id: str, fact_check_dict: dict):
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE sessions SET fact_check_json = ? WHERE session_id = ?",
            (json.dumps(fact_check_dict), session_id)
        )
        self.conn.commit()
        logger.info(f"Fact-check saved for session {session_id}")

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Curriculum Tracking Operations
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def add_curriculum_goals(self, session_id: str, grammar_rules: list[str]):
        """Persists extracted bad habits as new curriculum goals to practice."""
        if not grammar_rules:
            return
        cursor = self.conn.cursor()
        created_at = datetime.now().isoformat()
        
        for rule in grammar_rules:
            # Check if this active rule already exists to avoid duplicates
            cursor.execute("SELECT goal_id FROM curriculum_goals WHERE grammar_rule = ? AND status = 'active'", (rule,))
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO curriculum_goals (session_id, grammar_rule, status, created_at) VALUES (?, ?, 'active', ?)",
                    (session_id, rule, created_at)
                )
        self.conn.commit()
        logger.info(f"Added {len(grammar_rules)} curriculum goals for session {session_id}")

    def get_active_curriculum_goals(self) -> list[str]:
        """Retrieves all active curriculum goals that the user needs practice on."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT grammar_rule FROM curriculum_goals WHERE status = 'active'")
        return [row[0] for row in cursor.fetchall()]

    def mark_goal_mastered(self, grammar_rule: str):
        """Marks a curriculum goal as completed when the user successfully utilizes it properly."""
        cursor = self.conn.cursor()
        cursor.execute("UPDATE curriculum_goals SET status = 'mastered' WHERE grammar_rule = ?", (grammar_rule,))
        self.conn.commit()
        logger.info(f"Goal '{grammar_rule[:30]}...' marked as mastered.")

    def get_all_curriculum_goals(self) -> list[dict]:
        """Retrieves all curriculum goals including metadata."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT goal_id, session_id, grammar_rule, status, created_at FROM curriculum_goals ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]

    def toggle_curriculum_goal(self, goal_id: int):
        """Toggles a goal between active and ignored statuses."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT status FROM curriculum_goals WHERE goal_id = ?", (goal_id,))
        row = cursor.fetchone()
        if row:
            new_status = 'ignored' if row[0] == 'active' else 'active'
            cursor.execute("UPDATE curriculum_goals SET status = ? WHERE goal_id = ?", (new_status, goal_id))
            self.conn.commit()

    def delete_curriculum_goal(self, goal_id: int):
        """Permanently deletes a curriculum goal."""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM curriculum_goals WHERE goal_id = ?", (goal_id,))
        self.conn.commit()

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Retrieval Operations
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('DATABASE')
    def get_full_session(self, session_id: str) -> dict:
        """
        Retrieve everything about a session â€” metadata + all utterances.

        Returns:
            dict with keys: session (metadata dict) + utterances (list of dicts)
        """
        cursor = self.conn.cursor()

        # Session metadata
        cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
        session_row = cursor.fetchone()
        if not session_row:
            logger.warning(f"Session not found: {session_id}")
            return {}

        session_data = dict(session_row)
        if session_data.get("feedback_json"):
            session_data["feedback_json"] = json.loads(session_data["feedback_json"])
        if session_data.get("fact_check_json"):
            try:
                session_data["fact_check_json"] = json.loads(session_data["fact_check_json"])
            except json.JSONDecodeError:
                session_data["fact_check_json"] = None

        # All utterances for this session
        cursor.execute(
            "SELECT * FROM utterances WHERE session_id = ? ORDER BY turn_number ASC",
            (session_id,)
        )
        utterances = []
        for row in cursor.fetchall():
            utt = dict(row)
            utt["word_timestamps"] = json.loads(utt.get("word_timestamps", "[]"))
            utt["filler_words"]    = json.loads(utt.get("filler_words", "[]"))
            utterances.append(utt)

        return {"session": session_data, "utterances": utterances}

    def list_sessions(self) -> list:
        """
        Return a summary list of all past sessions (for a history view).

        Returns:
            List of dicts: session_id, scenario_name, difficulty,
                           started_at, ended_at, total_turns, fluency_score
        """
        cursor = self.conn.cursor()
        cursor.execute(
            """SELECT session_id, scenario_name, difficulty,
                      started_at, ended_at, total_turns, fluency_score
               FROM sessions ORDER BY started_at DESC"""
        )
        return [dict(row) for row in cursor.fetchall()]

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Cleanup
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def close(self):
        """Commit any pending changes and close the database connection."""
        if self.conn:
            self.conn.commit()
            self.conn.close()
            logger.info("Database connection closed.")

