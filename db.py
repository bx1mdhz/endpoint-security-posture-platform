"""SQLite storage: devices, remediation tasks, audit log."""
import os
import sqlite3
from datetime import datetime, timezone

DEFAULT_DB = os.environ.get(
    "ENDPOINT_POSTURE_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "endpoint_posture.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hostname TEXT NOT NULL UNIQUE,
    device_type TEXT NOT NULL DEFAULT 'laptop',
    os TEXT NOT NULL DEFAULT 'Windows',
    os_version TEXT DEFAULT '',
    department TEXT DEFAULT '',
    owner TEXT DEFAULT '',
    location TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    disk_encryption INTEGER NOT NULL DEFAULT 0,
    firewall INTEGER NOT NULL DEFAULT 0,
    antivirus INTEGER NOT NULL DEFAULT 0,
    patch_age_days INTEGER,
    screen_lock INTEGER NOT NULL DEFAULT 0,
    admin_users INTEGER,
    backup INTEGER NOT NULL DEFAULT 0,
    edr INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    check_key TEXT DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'open',
    assignee TEXT DEFAULT '',
    due_date TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT DEFAULT ''
);
"""


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_db(path=None):
    conn = sqlite3.connect(path or DEFAULT_DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def audit(conn, action, detail=""):
    conn.execute("INSERT INTO audit_log(ts, action, detail) VALUES (?,?,?)",
                 (now_iso(), action, detail))


def recent_audit(conn, limit=20):
    rows = conn.execute(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def clear_all(conn):
    for table in ("tasks", "devices", "audit_log"):
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
