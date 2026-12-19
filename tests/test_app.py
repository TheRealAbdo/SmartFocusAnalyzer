"""Automated tests for the Smart Focus Analyzer. Run with:  python -m pytest -v
These tests use small hand-made inputs to check the code; they are NOT training data or results."""
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ai.detector import RuleBasedDetector
from ai.features import FeatureExtractor
from ai.score import FocusScoreCalculator
from app import create_app
from config import Config
from models import ActivityLog, TIME_FORMAT


@pytest.fixture()
def app():
    tmp = tempfile.mkdtemp()

    class TestConfig(Config):
        DATABASE = os.path.join(tmp, "test.db")
        LOG_FILE = os.path.join(tmp, "security.log")
        MODEL_PATH = os.path.join(tmp, "no-model.joblib")
        TESTING = True
    return create_app(TestConfig)


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, username="abdo", email="abdo@example.com", password="password123", consent=True):
    data = {"username": username, "email": email, "password": password}
    if consent:
        data["consent"] = "yes"
    return client.post("/register", data=data)


def login(client, email="abdo@example.com", password="password123"):
    return client.post("/login", data={"email": email, "password": password})


def start(client):
    r = client.post("/sessions/start", )
    return int(r.headers["Location"].rstrip("/").split("/")[-1])


def ms(dt):
    return dt.timestamp() * 1000


def test_register_and_password_is_hashed(client, app):
    assert register(client).status_code == 302
    row = sqlite3.connect(app.config["DATABASE"]).execute("SELECT password_hash, consent_at FROM user").fetchone()
    assert row[0].startswith("$2") and "password123" not in row[0]
    assert row[1]


def test_register_requires_consent(client):
    assert register(client, consent=False).status_code == 400


def test_duplicate_email_rejected(client):
    register(client)
    assert register(client, username="other").status_code == 400


def test_login_wrong_password(client):
    register(client)
    assert login(client, password="wrong-pass").status_code == 401
    assert login(client).status_code == 302


def test_pages_need_login(client):
    assert client.get("/dashboard").status_code == 302
    assert client.post("/api/sessions/1/activity", json={}).status_code == 401


def test_events_stored_as_counts_only(client, app):
    register(client); login(client)
    sid = start(client)
    now = datetime.now()
    events = [{"type": "visibility_hidden", "t": ms(now)}, {"type": "visibility_visible", "t": ms(now)},
              {"type": "key_batch", "t": ms(now), "count": 12, "key": "secret"},
              {"type": "screenshot", "t": ms(now)}]
    r = client.post(f"/api/sessions/{sid}/activity", json={"events": events})
    assert r.status_code == 200 and r.get_json()["saved"] == 3 and r.get_json()["distractions"] == 1
    rows = sqlite3.connect(app.config["DATABASE"]).execute("SELECT * FROM activity_log").fetchall()
    assert len(rows) == 3 and "secret" not in str(rows)


def test_other_user_cannot_access_session(client, app):
    register(client); login(client)
    sid = start(client)
    client.post("/logout", )
    register(client, username="eve", email="eve@example.com"); login(client, email="eve@example.com")
    assert client.get(f"/sessions/{sid}/report").status_code == 403
    with open(app.config["LOG_FILE"], encoding="utf-8") as f:
        assert "Access denied" in f.read()


def test_end_session_creates_report(client, app):
    register(client); login(client)
    sid = start(client)
    db = sqlite3.connect(app.config["DATABASE"])
    begin = datetime.now() - timedelta(minutes=3, seconds=5)
    db.execute("UPDATE session SET start_time = ? WHERE session_id = ?", (begin.strftime(TIME_FORMAT), sid)); db.commit()
    m1 = begin + timedelta(seconds=70)
    events = [{"type": "key_batch", "t": ms(begin + timedelta(seconds=20)), "count": 30},
              {"type": "visibility_hidden", "t": ms(m1)},
              {"type": "visibility_visible", "t": ms(m1 + timedelta(seconds=40))},
              {"type": "mouse_batch", "t": ms(begin + timedelta(seconds=150)), "count": 8}]
    r = client.post(f"/api/sessions/{sid}/end", json={"events": events})
    assert r.status_code == 200
    score, status = db.execute("SELECT focus_score, status FROM session WHERE session_id = ?", (sid,)).fetchone()
    total, focused, dist = db.execute("SELECT total_minutes, focused_minutes, distraction_count FROM report").fetchone()
    assert status == "ended" and total == 3 and focused == 2 and dist == 1
    assert score == round(focused / total * 100, 1)
    assert client.get(f"/sessions/{sid}/report").status_code == 200


def test_delete_my_data(client, app):
    register(client); login(client)
    start(client)
    client.post("/account/delete-data", )
    assert sqlite3.connect(app.config["DATABASE"]).execute("SELECT COUNT(*) FROM session").fetchone()[0] == 0


def test_feature_extraction_and_rules():
    begin = datetime(2026, 1, 1, 10, 0, 0)
    t = lambda s: (begin + timedelta(seconds=s)).strftime(TIME_FORMAT)
    events = [ActivityLog(None, 1, "key_batch", 5, t(10)), ActivityLog(None, 1, "visibility_hidden", 1, t(65)),
              ActivityLog(None, 1, "visibility_visible", 1, t(95))]
    f = FeatureExtractor().extract(events, begin.strftime(TIME_FORMAT), until=begin + timedelta(minutes=2))
    assert len(f) == 2
    assert f[0].key_count == 5 and f[0].longest_idle == 50.0
    assert f[1].hidden_seconds == 30.0 and f[1].tab_switches == 1
    assert RuleBasedDetector().analyze_activity(f) == ["focused", "distracted"]


def test_focus_score_formula():
    calc = FocusScoreCalculator()
    assert calc.calculate_focus_score(["focused"] * 35 + ["distracted"] * 10) == 77.8
    assert calc.calculate_focus_score([]) is None


def test_session_page_has_pdf_reader(client):
    register(client); login(client)
    sid = start(client)
    page = client.get(f"/sessions/{sid}").get_data(as_text=True)
    assert 'id="pdf-file"' in page and "pdfviewer.js" in page
    assert client.get("/static/vendor/pdfjs/pdf.min.js").status_code == 200


def test_timeout_works_on_session_page(client):
    """Automatic batches without keyboard or mouse must not keep the login alive (SR-03, TC-15)."""
    register(client); login(client)
    sid = start(client)
    with client.session_transaction() as s:
        s["last_active"] -= 31 * 60
    r = client.post(f"/api/sessions/{sid}/activity", json={"events": []})
    assert r.status_code == 401
    assert client.get("/dashboard").status_code == 302


def test_real_input_keeps_login_alive(client):
    register(client); login(client)
    sid = start(client)
    with client.session_transaction() as s:
        s["last_active"] -= 20 * 60
    now = ms(datetime.now())
    r = client.post(f"/api/sessions/{sid}/activity", json={"events": [{"type": "mouse_batch", "t": now, "count": 3}]})
    assert r.status_code == 200
    with client.session_transaction() as s:
        assert time_now() - s["last_active"] < 5


def time_now():
    import time
    return time.time()


def test_idle_rule_marks_long_inactive_runs():
    """Rule 4: 5+ minutes in a row with no input are distracted; shorter gaps stay focused."""
    from ai.features import MinuteFeatures
    busy = MinuteFeatures(0, 0, 0, 5, 10, 5)
    idle = MinuteFeatures(0, 0, 0, 0, 0, 60)
    labels = RuleBasedDetector().analyze_activity([busy] + [idle] * 4 + [busy] + [idle] * 6)
    assert labels[1:5] == ["focused"] * 4
    assert labels[6:] == ["distracted"] * 6
