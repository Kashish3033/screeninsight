import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from screeninsight import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS captures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('video_segment', 'screenshot')),
    app_name TEXT,
    window_title TEXT,
    file_path TEXT NOT NULL,
    analyzed INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_captures_ts ON captures (ts);
CREATE INDEX IF NOT EXISTS idx_captures_analyzed ON captures (analyzed);

CREATE TABLE IF NOT EXISTS analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    capture_id INTEGER NOT NULL REFERENCES captures (id),
    category TEXT,
    summary TEXT,
    tags TEXT,
    model TEXT,
    ts TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_analysis_capture_id ON analysis (capture_id);
CREATE INDEX IF NOT EXISTS idx_analysis_ts ON analysis (ts);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def insert_capture(kind: str, app_name: str | None, window_title: str | None, file_path: str) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO captures (ts, kind, app_name, window_title, file_path) VALUES (?, ?, ?, ?, ?)",
            (now_iso(), kind, app_name, window_title, file_path),
        )
        return cur.lastrowid


def capture_file_paths(kind: str) -> set[str]:
    with connect() as conn:
        rows = conn.execute("SELECT file_path FROM captures WHERE kind = ?", (kind,)).fetchall()
        return {r["file_path"] for r in rows}


def unanalyzed_screenshots(limit: int = 50):
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM captures WHERE kind = 'screenshot' AND analyzed = 0 ORDER BY ts ASC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_analyzed(capture_id: int, category: str, summary: str, tags: str, model: str):
    with connect() as conn:
        conn.execute(
            "INSERT INTO analysis (capture_id, category, summary, tags, model, ts) VALUES (?, ?, ?, ?, ?, ?)",
            (capture_id, category, summary, tags, model, now_iso()),
        )
        conn.execute("UPDATE captures SET analyzed = 1 WHERE id = ?", (capture_id,))


def analysis_between(start_iso: str, end_iso: str):
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT a.*, c.ts as capture_ts, c.app_name, c.window_title
            FROM analysis a
            JOIN captures c ON c.id = a.capture_id
            WHERE a.ts BETWEEN ? AND ?
            ORDER BY a.ts ASC
            """,
            (start_iso, end_iso),
        ).fetchall()
        return [dict(r) for r in rows]


def captures_older_than(cutoff_iso: str, analyzed_only: bool = True):
    with connect() as conn:
        query = "SELECT * FROM captures WHERE ts < ?"
        params = [cutoff_iso]
        if analyzed_only:
            query += " AND (kind != 'screenshot' OR analyzed = 1)"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def delete_capture_file_record(capture_id: int):
    with connect() as conn:
        conn.execute("DELETE FROM captures WHERE id = ?", (capture_id,))
