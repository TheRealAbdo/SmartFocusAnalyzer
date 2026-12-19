PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS user (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE CHECK (length(username) BETWEEN 3 AND 30),
    email          TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    consent_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session (
    session_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES user(user_id) ON DELETE CASCADE,
    start_time   TEXT NOT NULL,
    end_time     TEXT,
    status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'ended')),
    focus_score  REAL CHECK (focus_score IS NULL OR (focus_score BETWEEN 0 AND 100))
);

CREATE TABLE IF NOT EXISTS activity_log (
    log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   INTEGER NOT NULL REFERENCES session(session_id) ON DELETE CASCADE,
    event_type   TEXT NOT NULL CHECK (event_type IN ('visibility_hidden', 'visibility_visible',
                     'window_blur', 'window_focus', 'key_batch', 'mouse_batch')),
    event_count  INTEGER NOT NULL DEFAULT 1 CHECK (event_count >= 0),
    timestamp    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_log_session ON activity_log(session_id, timestamp);

CREATE TABLE IF NOT EXISTS report (
    report_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id         INTEGER NOT NULL UNIQUE REFERENCES session(session_id) ON DELETE CASCADE,
    summary            TEXT,
    recommendations    TEXT,
    total_minutes      INTEGER NOT NULL CHECK (total_minutes >= 0),
    focused_minutes    INTEGER NOT NULL CHECK (focused_minutes >= 0),
    distraction_count  INTEGER NOT NULL CHECK (distraction_count >= 0),
    minute_labels      TEXT,
    generated_at       TEXT NOT NULL
);
