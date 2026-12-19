"""Security helpers: login check and logging of blocked actions (SR-03, SR-05)."""
import time
from datetime import datetime
from functools import wraps

from flask import abort, current_app, jsonify, redirect, request, session, url_for


def login_required(view):
    """Decorator: only logged-in users can open the page.

    After 30 minutes without real activity the login expires (SR-03).
    The automatic batches sent by the session page do not count as activity,
    so the timeout also works while a study session is open.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        last_active = session.get("last_active", time.time())
        too_long = time.time() - last_active > current_app.config["INACTIVITY_MINUTES"] * 60
        if "user_id" not in session or too_long:
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify(error="Your login has expired. Please log in again."), 401
            return redirect(url_for("auth.login"))
        if request.endpoint != "sessions.receive_activity_data":
            session["last_active"] = time.time()
        return view(*args, **kwargs)
    return wrapped


def mark_active() -> None:
    """Record that the user really used the keyboard or mouse just now."""
    session["last_active"] = time.time()


def write_security_log(message: str) -> None:
    """Add one line with the date and time to instance/security.log."""
    with open(current_app.config["LOG_FILE"], "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n")


def deny_access(user_id, resource: str):
    """Log an attempt to open another user's data and stop the request with error 403 (SR-05)."""
    write_security_log(f"Access denied: user {user_id} tried to open {resource}")
    abort(403)
