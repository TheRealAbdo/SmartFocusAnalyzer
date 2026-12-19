"""Application settings. Values can be overridden with environment variables."""
import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    """Default configuration used by create_app()."""
    SECRET_KEY = os.environ.get("SFA_SECRET_KEY", "change-this-secret-key-before-deployment")
    DATABASE = os.environ.get("SFA_DATABASE", os.path.join(BASE_DIR, "instance", "smart_focus.db"))
    MODEL_PATH = os.environ.get("SFA_MODEL", os.path.join(BASE_DIR, "ai", "model.joblib"))
    LOG_FILE = os.path.join(BASE_DIR, "instance", "security.log")
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    INACTIVITY_MINUTES = 30
    SESSION_COOKIE_SECURE = os.environ.get("SFA_HTTPS") == "1"
    SEND_INTERVAL_SECONDS = 10
