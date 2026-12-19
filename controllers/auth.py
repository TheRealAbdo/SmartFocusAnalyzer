"""AuthController: register, log in and log out (FR-01, FR-02, SR-01, SR-03)."""
import re
import time

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from controllers.security import write_security_log
from database import get_db
from models import User, now_str

bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Show the registration form and create the account when it is valid."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        errors = []
        if not 3 <= len(username) <= 30:
            errors.append("Username must be 3 to 30 characters.")
        if not EMAIL_RE.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if not request.form.get("consent"):
            errors.append("You must read the data notice and tick the consent box.")
        db = get_db()
        if not errors and db.username_or_email_exists(username, email):
            errors.append("This username or email is already registered.")
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", username=username, email=email), 400
        user = User(None, username, email, created_at=now_str(), consent_at=now_str())
        user.set_password(password)
        db.save_user(user)
        flash("Account created. You can now log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Log the user in with email and password."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().get_user_by_email(email)
        if user is None or not user.check_password(password):
            write_security_log(f"Failed login for {email}")
            flash("Incorrect email or password.", "error")
            return render_template("login.html", email=email), 401
        session.clear()
        session.permanent = True
        session["user_id"] = user.user_id
        session["username"] = user.username
        session["last_active"] = time.time()
        return redirect(url_for("dashboard.show_dashboard"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    """Log the user out."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
