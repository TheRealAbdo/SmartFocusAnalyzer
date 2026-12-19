"""ReportGenerator: builds the final report of a session (FR-04, FR-07, FR-08)."""
import json
from datetime import datetime

from ai.detector import DISTRACTED, FOCUSED, DistractionDetector
from ai.features import FeatureExtractor
from ai.score import FocusScoreCalculator
from models import Report, StudySession, now_str


class ReportGenerator:
    """Coordinates feature extraction, classification and scoring."""

    def __init__(self, db, detector: DistractionDetector):
        self.db = db
        self.detector = detector
        self.extractor = FeatureExtractor()
        self.calculator = FocusScoreCalculator()

    def generate_report(self, session: StudySession, end: datetime):
        """Classify every full minute of the session. Returns (Report, focus_score); the report is not saved yet."""
        events = self.db.get_activity_log(session.session_id)
        features = self.extractor.extract(events, session.start_time, until=end)
        labels = self.detector.analyze_activity(features)
        score = self.calculator.calculate_focus_score(labels)
        distractions = sum(1 for e in events if e.event_type == "visibility_hidden")
        focused = labels.count(FOCUSED)
        return Report(
            report_id=None,
            session_id=session.session_id,
            summary=self._summary(len(labels), focused, distractions, score),
            recommendations=self.build_recommendations(labels, features, distractions),
            total_minutes=len(labels),
            focused_minutes=focused,
            distraction_count=distractions,
            minute_labels=json.dumps(labels),
            generated_at=now_str(),
        ), score

    @staticmethod
    def _summary(total: int, focused: int, distractions: int, score) -> str:
        """Return a one-sentence summary of the session."""
        if total == 0:
            return "The session was shorter than one minute, so there was not enough data to analyse."
        return (f"You studied for {total} minute(s) and were focused for {focused} of them "
                f"(Focus Score {score:.0f}%). You left the study tab {distractions} time(s).")

    @staticmethod
    def build_recommendations(labels, features, distractions: int) -> str:
        """Return simple, rule-based advice based on the pattern of the session."""
        if not labels:
            return "Try a longer session (at least a few minutes) to get a useful report."
        tips = []
        n = len(labels)
        third = max(1, n // 3)
        early = labels[:third].count(DISTRACTED)
        late = labels[-third:].count(DISTRACTED)
        if distractions >= 5:
            tips.append("You left the tab often. Close other tabs and silence notifications before you start.")
        if n >= 6 and early > late and early > 0:
            tips.append("Most distractions happened at the start. Prepare everything you need before starting.")
        if n >= 6 and late > early and late > 0:
            tips.append("Your focus dropped near the end. Try shorter sessions with short breaks.")
        idle = sum(1 for f in features if f.longest_idle >= 50 and f.hidden_seconds < 20)
        if idle >= max(2, n // 4):
            tips.append("There were long periods with no activity. Make sure you are actively working on the material.")
        if not tips and labels.count(DISTRACTED) > len(labels) / 2:
            tips.append("Most of this session was distracted. Stay in the study tab and remove distractions before you start.")
        if not tips:
            tips.append("Good work. Keep the same routine in your next session.")
        return " ".join(tips)
