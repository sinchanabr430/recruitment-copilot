"""SQLite schema and persistence helpers for Milestone 3.

This module extends the existing hiring.db database. It does not replace or
rewrite the existing users, candidates, jobs, or applications tables.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import DB_PATH

_MILESTONE3_SCHEMA = """
CREATE TABLE IF NOT EXISTS interview_sessions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_type        TEXT NOT NULL DEFAULT 'mock'
                        CHECK (session_type IN ('mock', 'recruiter_assisted')),
    candidate_id        INTEGER,
    job_id              INTEGER,
    recruiter_id        INTEGER,
    created_by_user_id  INTEGER,
    job_role            TEXT NOT NULL,
    interview_mode      TEXT NOT NULL DEFAULT 'text'
                        CHECK (interview_mode IN ('text', 'voice', 'mixed')),
    status              TEXT NOT NULL DEFAULT 'created'
                        CHECK (status IN ('created', 'in_progress', 'completed', 'cancelled')),
    started_at          TEXT,
    completed_at        TEXT,
    created_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL,
    FOREIGN KEY (recruiter_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_interview_sessions_candidate
    ON interview_sessions(candidate_id, created_at);
CREATE INDEX IF NOT EXISTS idx_interview_sessions_recruiter
    ON interview_sessions(recruiter_id, created_at);

CREATE TABLE IF NOT EXISTS interview_questions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER,
    job_id          INTEGER,
    candidate_id    INTEGER,
    recruiter_id    INTEGER,
    job_role        TEXT NOT NULL,
    question        TEXT NOT NULL,
    category        TEXT NOT NULL DEFAULT 'technical',
    difficulty      TEXT NOT NULL DEFAULT 'medium'
                    CHECK (difficulty IN ('easy', 'medium', 'hard')),
    sequence_no     INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL,
    FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE SET NULL,
    FOREIGN KEY (recruiter_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_interview_questions_session
    ON interview_questions(session_id, sequence_no);

CREATE TABLE IF NOT EXISTS interview_answers (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id          INTEGER NOT NULL,
    question_id         INTEGER NOT NULL,
    answer_text         TEXT,
    audio_transcript    TEXT,
    input_mode          TEXT NOT NULL DEFAULT 'text'
                        CHECK (input_mode IN ('text', 'voice')),
    score               REAL,
    feedback            TEXT,
    answered_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES interview_questions(id) ON DELETE CASCADE,
    UNIQUE (session_id, question_id)
);
CREATE INDEX IF NOT EXISTS idx_interview_answers_session
    ON interview_answers(session_id);

CREATE TABLE IF NOT EXISTS interview_reports (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id          INTEGER NOT NULL UNIQUE,
    overall_score       REAL,
    strengths_json      TEXT NOT NULL DEFAULT '[]',
    improvements_json   TEXT NOT NULL DEFAULT '[]',
    summary             TEXT,
    recommendation      TEXT,
    generated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
);

-- Store connection metadata only. Never store ATS API keys or OAuth secrets here.
CREATE TABLE IF NOT EXISTS ats_connections (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    provider        TEXT NOT NULL,
    account_label   TEXT,
    base_url        TEXT,
    auth_type       TEXT,
    is_active       INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider, account_label)
);

CREATE TABLE IF NOT EXISTS ats_candidates (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    provider                TEXT NOT NULL,
    external_candidate_id   TEXT NOT NULL,
    local_candidate_id      INTEGER,
    external_job_id         TEXT,
    application_status      TEXT,
    raw_json                TEXT NOT NULL DEFAULT '{}',
    synced_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (local_candidate_id) REFERENCES candidates(id) ON DELETE SET NULL,
    UNIQUE (provider, external_candidate_id)
);
CREATE INDEX IF NOT EXISTS idx_ats_candidates_local
    ON ats_candidates(local_candidate_id);

CREATE TABLE IF NOT EXISTS ats_sync_logs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    provider            TEXT NOT NULL,
    direction           TEXT NOT NULL CHECK (direction IN ('import', 'export', 'update')),
    status              TEXT NOT NULL CHECK (status IN ('success', 'partial', 'failed')),
    records_processed   INTEGER NOT NULL DEFAULT 0,
    message             TEXT,
    created_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def _connect(db_path: Optional[Path] = None):
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_milestone3_db(db_path: Optional[Path] = None) -> None:
    """Create Milestone 3 tables in the existing SQLite database, safely/idempotently."""
    with _connect(db_path) as conn:
        conn.executescript(_MILESTONE3_SCHEMA)


def create_interview_session(
    job_role: str,
    session_type: str = "mock",
    candidate_id: Optional[int] = None,
    job_id: Optional[int] = None,
    recruiter_id: Optional[int] = None,
    created_by_user_id: Optional[int] = None,
    interview_mode: str = "text",
    db_path: Optional[Path] = None,
) -> int:
    """Create an interview session and return its local ID."""
    if not job_role or not job_role.strip():
        raise ValueError("job_role is required")
    if session_type not in {"mock", "recruiter_assisted"}:
        raise ValueError("Invalid session_type")
    if interview_mode not in {"text", "voice", "mixed"}:
        raise ValueError("Invalid interview_mode")
    init_milestone3_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            """INSERT INTO interview_sessions
            (session_type, candidate_id, job_id, recruiter_id, created_by_user_id,
             job_role, interview_mode, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'created')""",
            (session_type, candidate_id, job_id, recruiter_id, created_by_user_id,
             job_role.strip(), interview_mode),
        )
        return int(cur.lastrowid)


def add_interview_questions(
    job_role: str,
    questions: List[Dict[str, Any]],
    session_id: Optional[int] = None,
    job_id: Optional[int] = None,
    candidate_id: Optional[int] = None,
    recruiter_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> List[int]:
    """Save generated questions and return their IDs."""
    if not questions:
        return []
    init_milestone3_db(db_path)
    saved_ids: List[int] = []
    with _connect(db_path) as conn:
        for position, item in enumerate(questions, start=1):
            question = str(item.get("question", "")).strip()
            if not question:
                continue
            difficulty = str(item.get("difficulty", "medium")).lower()
            if difficulty not in {"easy", "medium", "hard"}:
                difficulty = "medium"
            category = str(item.get("category", "technical")).strip().lower() or "technical"
            cur = conn.execute(
                """INSERT INTO interview_questions
                (session_id, job_id, candidate_id, recruiter_id, job_role,
                 question, category, difficulty, sequence_no)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (session_id, job_id, candidate_id, recruiter_id, job_role.strip(),
                 question, category, difficulty, position),
            )
            saved_ids.append(int(cur.lastrowid))
    return saved_ids


def list_interview_questions(session_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    init_milestone3_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM interview_questions WHERE session_id=? ORDER BY sequence_no, id",
            (session_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_interview_answer(
    session_id: int,
    question_id: int,
    answer_text: str = "",
    audio_transcript: str = "",
    input_mode: str = "text",
    score: Optional[float] = None,
    feedback: str = "",
    db_path: Optional[Path] = None,
) -> int:
    """Insert/update one answer. Audio is stored as transcript, not raw recording."""
    if input_mode not in {"text", "voice"}:
        raise ValueError("input_mode must be 'text' or 'voice'")
    init_milestone3_db(db_path)
    with _connect(db_path) as conn:
        conn.execute(
            """INSERT INTO interview_answers
            (session_id, question_id, answer_text, audio_transcript, input_mode, score, feedback)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, question_id) DO UPDATE SET
                answer_text=excluded.answer_text,
                audio_transcript=excluded.audio_transcript,
                input_mode=excluded.input_mode,
                score=excluded.score,
                feedback=excluded.feedback,
                answered_at=CURRENT_TIMESTAMP""",
            (session_id, question_id, answer_text, audio_transcript, input_mode, score, feedback),
        )
        row = conn.execute(
            "SELECT id FROM interview_answers WHERE session_id=? AND question_id=?",
            (session_id, question_id),
        ).fetchone()
        return int(row["id"])


def save_interview_report(
    session_id: int,
    overall_score: Optional[float],
    strengths: List[str],
    improvements: List[str],
    summary: str,
    recommendation: str = "Recruiter review required",
    db_path: Optional[Path] = None,
) -> int:
    """Insert/update a report. Recommendation is advisory, not an automated hiring decision."""
    init_milestone3_db(db_path)
    with _connect(db_path) as conn:
        conn.execute(
            """INSERT INTO interview_reports
            (session_id, overall_score, strengths_json, improvements_json, summary, recommendation)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                overall_score=excluded.overall_score,
                strengths_json=excluded.strengths_json,
                improvements_json=excluded.improvements_json,
                summary=excluded.summary,
                recommendation=excluded.recommendation,
                generated_at=CURRENT_TIMESTAMP""",
            (session_id, overall_score, json.dumps(strengths), json.dumps(improvements),
             summary, recommendation),
        )
        row = conn.execute(
            "SELECT id FROM interview_reports WHERE session_id=?", (session_id,)
        ).fetchone()
        return int(row["id"])


def log_ats_sync(
    provider: str,
    direction: str,
    status: str,
    records_processed: int = 0,
    message: str = "",
    db_path: Optional[Path] = None,
) -> int:
    """Record an ATS sync attempt; this does not itself call an ATS API."""
    if direction not in {"import", "export", "update"}:
        raise ValueError("Invalid ATS sync direction")
    if status not in {"success", "partial", "failed"}:
        raise ValueError("Invalid ATS sync status")
    init_milestone3_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            """INSERT INTO ats_sync_logs
            (provider, direction, status, records_processed, message)
            VALUES (?, ?, ?, ?, ?)""",
            (provider, direction, status, max(0, int(records_processed)), message),
        )
        return int(cur.lastrowid)
