"""
database.py – SQLite persistence layer for Honeybadger.

Tables
------
sessions  : one row per SSH connection
commands  : one row per command typed by an attacker
"""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from config import DB_PATH

# Thread-local storage so each thread gets its own connection
_local = threading.local()


def _get_conn() -> sqlite3.Connection:
    """Return a thread-local SQLite connection, creating it if needed."""
    if not hasattr(_local, "conn") or _local.conn is None:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")   # Allow concurrent readers
        conn.execute("PRAGMA foreign_keys=ON")
        _local.conn = conn
    return _local.conn


@contextmanager
def _cursor():
    conn = _get_conn()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


# ── Schema ────────────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create tables if they do not already exist."""
    with _cursor() as cur:
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                ip              TEXT    NOT NULL,
                port            INTEGER,
                username        TEXT,
                password        TEXT,
                connected_at    TEXT    NOT NULL,
                disconnected_at TEXT
            );

            CREATE TABLE IF NOT EXISTS commands (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  INTEGER NOT NULL REFERENCES sessions(id),
                command     TEXT    NOT NULL,
                response    TEXT,
                timestamp   TEXT    NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_commands_session
                ON commands(session_id);
        """)


# ── Write helpers ─────────────────────────────────────────────────────────────

def create_session(ip: str, port: int, username: str, password: str) -> int:
    """Insert a new session row and return its id."""
    now = datetime.now(timezone.utc).isoformat()
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO sessions (ip, port, username, password, connected_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (ip, port, username, password, now),
        )
        return cur.lastrowid


def close_session(session_id: int) -> None:
    """Record the disconnection timestamp for a session."""
    now = datetime.now(timezone.utc).isoformat()
    with _cursor() as cur:
        cur.execute(
            "UPDATE sessions SET disconnected_at = ? WHERE id = ?",
            (now, session_id),
        )


def log_command(session_id: int, command: str, response: str) -> None:
    """Log a single command + its AI-generated response."""
    now = datetime.now(timezone.utc).isoformat()
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO commands (session_id, command, response, timestamp) "
            "VALUES (?, ?, ?, ?)",
            (session_id, command, response, now),
        )


# ── Read helpers (used by the dashboard) ─────────────────────────────────────

def get_all_sessions():
    """Return all sessions as a list of dicts, newest first."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT id, ip, port, username, password, connected_at, disconnected_at "
        "FROM sessions ORDER BY id DESC"
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_commands():
    """Return all commands joined with session IP, newest first."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT c.id, s.ip, s.username, c.command, c.response, c.timestamp
        FROM commands c
        JOIN sessions s ON s.id = c.session_id
        ORDER BY c.id DESC
        """
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_stats():
    """Return aggregate stats for the dashboard sidebar."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn.cursor()
    total_sessions = cur.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    unique_ips = cur.execute(
        "SELECT COUNT(DISTINCT ip) FROM sessions"
    ).fetchone()[0]
    total_commands = cur.execute("SELECT COUNT(*) FROM commands").fetchone()[0]
    conn.close()
    return {
        "total_sessions": total_sessions,
        "unique_ips": unique_ips,
        "total_commands": total_commands,
    }
