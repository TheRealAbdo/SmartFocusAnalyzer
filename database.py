"""DatabaseManager: the only class that talks to SQLite. All queries are parameterised (SR-05)."""
import os
import sqlite3
from typing import List, Optional

from flask import current_app, g

from models import ActivityLog, Report, StudySession, User


class DatabaseManager:
    """Saves and loads users, sessions, activity logs and reports."""

    def __init__(self, path: str):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def init_schema(self) -> None:
        """Create the tables if they do not exist yet."""
        schema = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")
        with open(schema, encoding="utf-8") as f:
            self.conn.executescript(f.read())
        self.conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        self.conn.close()

    def save_user(self, user: User) -> int:
        """Insert a new user and return its ID."""
        cur = self.conn.execute(
            "INSERT INTO user (username, email, password_hash, created_at, consent_at) VALUES (?, ?, ?, ?, ?)",
            (user.username, user.email, user.password_hash, user.created_at, user.consent_at))
        self.conn.commit()
        return cur.lastrowid

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Return the user with this email, or None."""
        row = self.conn.execute("SELECT * FROM user WHERE email = ?", (email,)).fetchone()
        return User(**dict(row)) if row else None

    def get_user(self, user_id: int) -> Optional[User]:
        """Return the user with this ID, or None."""
        row = self.conn.execute("SELECT * FROM user WHERE user_id = ?", (user_id,)).fetchone()
        return User(**dict(row)) if row else None

    def username_or_email_exists(self, username: str, email: str) -> bool:
        """Return True if the username or the email is already registered."""
        row = self.conn.execute("SELECT 1 FROM user WHERE username = ? OR email = ?", (username, email)).fetchone()
        return row is not None

    def save_session(self, session: StudySession) -> int:
        """Insert a new study session and return its ID (FR-03)."""
        cur = self.conn.execute(
            "INSERT INTO session (user_id, start_time, status) VALUES (?, ?, 'active')",
            (session.user_id, session.start_time))
        self.conn.commit()
        return cur.lastrowid

    def get_session(self, session_id: int) -> Optional[StudySession]:
        """Return the study session with this ID, or None."""
        row = self.conn.execute("SELECT * FROM session WHERE session_id = ?", (session_id,)).fetchone()
        return StudySession(**dict(row)) if row else None

    def get_active_session(self, user_id: int) -> Optional[StudySession]:
        """Return the user's currently active session, if any."""
        row = self.conn.execute(
            "SELECT * FROM session WHERE user_id = ? AND status = 'active' ORDER BY session_id DESC LIMIT 1",
            (user_id,)).fetchone()
        return StudySession(**dict(row)) if row else None

    def end_session(self, session_id: int, end_time: str, focus_score: float) -> None:
        """Mark a session as ended and store its Focus Score."""
        self.conn.execute(
            "UPDATE session SET end_time = ?, status = 'ended', focus_score = ? WHERE session_id = ?",
            (end_time, focus_score, session_id))
        self.conn.commit()

    def get_sessions(self, user_id: int) -> List[dict]:
        """Return all ended sessions of a user with their report figures, newest first."""
        rows = self.conn.execute(
            """SELECT s.session_id, s.start_time, s.end_time, s.focus_score,
                      r.total_minutes, r.distraction_count
               FROM session s LEFT JOIN report r ON r.session_id = s.session_id
               WHERE s.user_id = ? AND s.status = 'ended'
               ORDER BY s.start_time DESC""", (user_id,)).fetchall()
        return [dict(r) for r in rows]

    def save_activity_log(self, events: List[ActivityLog]) -> None:
        """Insert a batch of activity events (FR-05)."""
        self.conn.executemany(
            "INSERT INTO activity_log (session_id, event_type, event_count, timestamp) VALUES (?, ?, ?, ?)",
            [(e.session_id, e.event_type, e.event_count, e.timestamp) for e in events])
        self.conn.commit()

    def get_activity_log(self, session_id: int) -> List[ActivityLog]:
        """Return all events of a session in time order."""
        rows = self.conn.execute(
            "SELECT * FROM activity_log WHERE session_id = ? ORDER BY timestamp", (session_id,)).fetchall()
        return [ActivityLog(**dict(r)) for r in rows]

    def save_report(self, report: Report) -> int:
        """Insert the report of a session and return its ID."""
        cur = self.conn.execute(
            """INSERT INTO report (session_id, summary, recommendations, total_minutes, focused_minutes,
                                   distraction_count, minute_labels, generated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (report.session_id, report.summary, report.recommendations, report.total_minutes,
             report.focused_minutes, report.distraction_count, report.minute_labels, report.generated_at))
        self.conn.commit()
        return cur.lastrowid

    def get_report(self, session_id: int) -> Optional[Report]:
        """Return the report of a session, or None."""
        row = self.conn.execute("SELECT * FROM report WHERE session_id = ?", (session_id,)).fetchone()
        return Report(**dict(row)) if row else None

    def delete_user_data(self, user_id: int) -> int:
        """Delete all sessions, activity logs and reports of a user. Returns the number of sessions removed."""
        cur = self.conn.execute("DELETE FROM session WHERE user_id = ?", (user_id,))
        self.conn.commit()
        return cur.rowcount


def get_db() -> DatabaseManager:
    """Return one DatabaseManager per request (stored in Flask's g object)."""
    if "db" not in g:
        g.db = DatabaseManager(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    """Close the request's database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()
