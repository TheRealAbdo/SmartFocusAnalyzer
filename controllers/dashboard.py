"""DashboardController: dashboard, history and 'Delete my data' (FR-09, SR-05)."""
from datetime import datetime, timedelta

from flask import Blueprint, flash, redirect, render_template, session, url_for

from controllers.security import login_required
from database import get_db
from models import parse_time

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def index():
    """Send visitors to the dashboard or the login page."""
    return redirect(url_for("dashboard.show_dashboard" if "user_id" in session else "auth.login"))


@bp.route("/dashboard")
@login_required
def show_dashboard():
    """Show the last Focus Score and the average score for each of the last seven days."""
    db = get_db()
    sessions = db.get_sessions(session["user_id"])
    today = datetime.now().date()
    week = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        scores = [s["focus_score"] for s in sessions
                  if s["focus_score"] is not None and parse_time(s["start_time"]).date() == day]
        week.append({"label": day.strftime("%a"), "score": round(sum(scores) / len(scores)) if scores else None})
    return render_template("dashboard.html", last=sessions[0] if sessions else None, week=week,
                           active=db.get_active_session(session["user_id"]))


@bp.route("/history")
@login_required
def show_history():
    """List all of the user's previous sessions."""
    rows = []
    for s in get_db().get_sessions(session["user_id"]):
        start = parse_time(s["start_time"])
        rows.append({**s, "date": start.strftime("%d/%m/%Y"), "time": start.strftime("%H:%M")})
    return render_template("history.html", sessions=rows)


@bp.route("/account/delete-data", methods=["POST"])
@login_required
def delete_my_data():
    """Delete all sessions, activity logs and reports of the logged-in user."""
    removed = get_db().delete_user_data(session["user_id"])
    flash(f"All your study data has been deleted ({removed} session(s)).", "success")
    return redirect(url_for("dashboard.show_history"))
