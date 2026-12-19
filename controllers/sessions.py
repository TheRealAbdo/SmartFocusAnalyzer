"""SessionController: start a session, receive activity data, end it and show the report."""
import json
from datetime import datetime

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

from ai.detector import DistractionDetector
from ai.features import FeatureExtractor
from ai.report import ReportGenerator
from ai.score import FocusScoreCalculator
from controllers.security import deny_access, login_required, mark_active
from database import get_db
from models import ActivityLog, StudySession, now_str, TIME_FORMAT

bp = Blueprint("sessions", __name__)
ALLOWED_EVENTS = {"visibility_hidden", "visibility_visible", "window_blur", "window_focus", "key_batch", "mouse_batch"}


def _detector() -> DistractionDetector:
    """Return the detector: the trained model if it exists, otherwise the rules."""
    return DistractionDetector(current_app.config["MODEL_PATH"])


def _owned_session(session_id: int) -> StudySession:
    """Return the session if it belongs to the logged-in user; otherwise 404/403 (SR-05)."""
    s = get_db().get_session(session_id)
    if s is None:
        abort(404)
    if not s.belongs_to(session["user_id"]):
        deny_access(session["user_id"], f"session {session_id}")
    return s


@bp.route("/sessions/start", methods=["POST"])
@login_required
def create_session():
    """Create a new study session and open the active session page (FR-03)."""
    db = get_db()
    active = db.get_active_session(session["user_id"])
    if active is None:
        new = StudySession(None, session["user_id"], now_str())
        new.session_id = db.save_session(new)
        active = new
    return redirect(url_for("sessions.active_session", session_id=active.session_id))


@bp.route("/sessions/<int:session_id>")
@login_required
def active_session(session_id):
    """Show the active session page, or the report if the session has ended."""
    s = _owned_session(session_id)
    if s.status == "ended":
        return redirect(url_for("sessions.get_report", session_id=session_id))
    return render_template("session.html", study=s, interval=current_app.config["SEND_INTERVAL_SECONDS"])


def _parse_events(session_id: int, payload) -> list:
    """Validate the events sent by the ActivityTracker. Only types, counts and times are accepted (SR-04)."""
    events = []
    if not payload:
        return events
    for item in payload.get("events", []):
        if item.get("type") not in ALLOWED_EVENTS:
            continue
        try:
            time = datetime.fromtimestamp(item["t"] / 1000).strftime(TIME_FORMAT)
            count = max(0, int(item.get("count", 1)))
        except (KeyError, TypeError, ValueError):
            continue
        events.append(ActivityLog(None, session_id, item["type"], count, time))
    return events


@bp.route("/api/sessions/<int:session_id>/activity", methods=["POST"])
@login_required
def receive_activity_data(session_id):
    """Store a batch of events and return the live focus and distraction count (FR-05, FR-06)."""
    s = _owned_session(session_id)
    if s.status != "active":
        return jsonify(error="This session has already ended."), 409
    db = get_db()
    events = _parse_events(session_id, request.get_json(silent=True))
    if events:
        db.save_activity_log(events)
    if any(e.event_type in ("key_batch", "mouse_batch") for e in events):
        mark_active()
    all_events = db.get_activity_log(session_id)
    features = FeatureExtractor().extract(all_events, s.start_time)
    labels = _detector().analyze_activity(features)
    return jsonify(
        saved=len(events),
        minutes=len(labels),
        current_focus=FocusScoreCalculator().calculate_focus_score(labels),
        last_minute=labels[-1] if labels else None,
        distractions=sum(1 for e in all_events if e.event_type == "visibility_hidden"),
    )


@bp.route("/api/sessions/<int:session_id>/end", methods=["POST"])
@login_required
def end_session(session_id):
    """End the session, generate and save the report, and return its address (FR-04, FR-08)."""
    s = _owned_session(session_id)
    if s.status == "ended":
        return jsonify(report_url=url_for("sessions.get_report", session_id=session_id))
    db = get_db()
    events = _parse_events(session_id, request.get_json(silent=True))
    if events:
        db.save_activity_log(events)
    end = datetime.now()
    report, score = ReportGenerator(db, _detector()).generate_report(s, end)
    db.end_session(session_id, end.strftime(TIME_FORMAT), score)
    db.save_report(report)
    return jsonify(report_url=url_for("sessions.get_report", session_id=session_id))


@bp.route("/sessions/<int:session_id>/report")
@login_required
def get_report(session_id):
    """Show the report of an ended session."""
    s = _owned_session(session_id)
    report = get_db().get_report(session_id)
    if report is None:
        return redirect(url_for("sessions.active_session", session_id=session_id))
    labels = json.loads(report.minute_labels or "[]")
    return render_template("report.html", study=s, report=report, labels=labels,
                           distracted=report.total_minutes - report.focused_minutes, method=_detector().method)
