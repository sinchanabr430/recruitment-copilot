"""Schema upgrades for the moderator workspace and the ATS integration.

Every step is idempotent, so ``db.init_db()`` can call ``apply(conn)`` on every start-up. Existing data is
preserved: profiles that were in the database before moderation existed are marked *approved* once, so
recruiters do not suddenly lose their talent pool.
"""
from __future__ import annotations

import sqlite3
from typing import Set

REVIEW_STATUSES = ("pending", "approved", "rejected", "changes_requested")

_NEW_TABLES = """
CREATE TABLE IF NOT EXISTS interviews (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    scheduled_at   TEXT NOT NULL,
    mode           TEXT NOT NULL DEFAULT 'video',
    interviewer    TEXT,
    status         TEXT NOT NULL DEFAULT 'scheduled',
    notes          TEXT,
    created_by     TEXT,
    created_at     TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ats_sync_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    provider    TEXT NOT NULL,
    trigger     TEXT NOT NULL DEFAULT 'manual',
    started_at  TEXT DEFAULT CURRENT_TIMESTAMP,
    finished_at TEXT,
    status      TEXT NOT NULL DEFAULT 'running',
    summary     TEXT,
    error       TEXT
);
CREATE TABLE IF NOT EXISTS erased_external_ids (
    source      TEXT NOT NULL,
    external_id TEXT NOT NULL,
    erased_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source, external_id)
);
"""


def _cols(conn: sqlite3.Connection, table: str) -> Set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def _add(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> bool:
    if column in _cols(conn, table):
        return False
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    return True


def apply(conn: sqlite3.Connection) -> None:
    # ---- candidates: review workflow + origin
    if _add(conn, "candidates", "review_status", "TEXT NOT NULL DEFAULT 'pending'"):
        conn.execute("UPDATE candidates SET review_status='approved'")  # old records only, once
    # New candidates stay pending; only pre-moderation records are approved.
    _add(conn, "candidates", "review_note", "TEXT")
    _add(conn, "candidates", "reviewed_by", "TEXT")
    _add(conn, "candidates", "reviewed_at", "TEXT")
    _add(conn, "candidates", "source", "TEXT NOT NULL DEFAULT 'upload'")
    _add(conn, "candidates", "external_id", "TEXT")
    _add(conn, "candidates", "external_hash", "TEXT")
    # ---- jobs: approval + origin
    _add(conn, "jobs", "review_note", "TEXT")
    _add(conn, "jobs", "source", "TEXT NOT NULL DEFAULT 'local'")
    _add(conn, "jobs", "external_id", "TEXT")
    _add(conn, "jobs", "external_hash", "TEXT")
    # ---- applications: pipeline stage + origin
    _add(conn, "applications", "stage", "TEXT NOT NULL DEFAULT 'applied'")
    _add(conn, "applications", "source", "TEXT NOT NULL DEFAULT 'local'")
    _add(conn, "applications", "external_id", "TEXT")
    conn.executescript(_NEW_TABLES)
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_candidates_review ON candidates(review_status);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_candidates_ext ON candidates(source, external_id) WHERE external_id IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS ux_jobs_ext ON jobs(source, external_id) WHERE external_id IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS ux_apps_ext ON applications(source, external_id) WHERE external_id IS NOT NULL;
        CREATE INDEX IF NOT EXISTS idx_interviews_when ON interviews(scheduled_at);
    """)
