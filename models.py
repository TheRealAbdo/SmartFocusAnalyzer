"""Data models that map to the four database tables (Chapter 4, class diagram)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import bcrypt

TIME_FORMAT = "%Y-%m-%dT%H:%M:%S.%f"


def now_str() -> str:
    """Return the current local time as a string in the format stored in the database."""
    return datetime.now().strftime(TIME_FORMAT)


def parse_time(value: str) -> datetime:
    """Convert a stored time string back to a datetime object."""
    return datetime.strptime(value, TIME_FORMAT)


@dataclass
class User:
    """A registered student (USER table)."""
    user_id: Optional[int]
    username: str
    email: str
    password_hash: str = ""
    created_at: str = ""
    consent_at: str = ""

    def set_password(self, password: str) -> None:
        """Hash the password with bcrypt and a random salt (SR-01)."""
        self.password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    def check_password(self, password: str) -> bool:
        """Return True if the password matches the stored hash."""
        return bcrypt.checkpw(password.encode("utf-8"), self.password_hash.encode("utf-8"))


@dataclass
class StudySession:
    """One study session (SESSION table)."""
    session_id: Optional[int]
    user_id: int
    start_time: str
    end_time: Optional[str] = None
    status: str = "active"
    focus_score: Optional[float] = None

    def belongs_to(self, user_id: int) -> bool:
        """Return True if the session is owned by the given user (SR-05)."""
        return self.user_id == user_id

    def duration_minutes(self) -> int:
        """Return the length of the session in whole minutes."""
        end = parse_time(self.end_time) if self.end_time else datetime.now()
        return int((end - parse_time(self.start_time)).total_seconds() // 60)


@dataclass
class ActivityLog:
    """One stored browser event or event batch (ACTIVITY_LOG table)."""
    log_id: Optional[int]
    session_id: int
    event_type: str
    event_count: int
    timestamp: str


@dataclass
class Report:
    """The final report of a session (REPORT table)."""
    report_id: Optional[int]
    session_id: int
    summary: str
    recommendations: str
    total_minutes: int
    focused_minutes: int
    distraction_count: int
    minute_labels: str
    generated_at: str
