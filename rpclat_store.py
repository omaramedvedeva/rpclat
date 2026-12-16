"""SQLite storage for probe runs."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    url TEXT NOT NULL,
    samples INTEGER NOT NULL,
    ok INTEGER NOT NULL,
    errors INTEGER NOT NULL,
    min_ms REAL NOT NULL,
    p50_ms REAL NOT NULL,
    p95_ms REAL NOT NULL,
    head INTEGER,
    lag INTEGER
);
"""

COLUMNS = (
    "started_at",
    "endpoint",
    "url",
    "samples",
    "ok",
    "errors",
    "min_ms",
    "p50_ms",
    "p95_ms",
    "head",
    "lag",
)


def connect(path):
    """Open the database and make sure the schema exists."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def record_run(conn, started_at, name, summary, url="", samples=0):
    """Insert one endpoint summary and return its row id."""
    placeholders = ", ".join("?" for _ in COLUMNS)
    values = (
        started_at,
        name,
        url,
        samples,
        summary["ok"],
        summary["errors"],
        summary["min_ms"],
        summary["p50_ms"],
        summary["p95_ms"],
        summary["head"],
        summary["lag"],
    )
    cursor = conn.execute(
        "INSERT INTO runs ({0}) VALUES ({1})".format(", ".join(COLUMNS), placeholders),
        values,
    )
    conn.commit()
    return cursor.lastrowid


def recent_runs(conn, limit=10):
    """Return the newest rows, most recent first."""
    rows = conn.execute(
        "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]
