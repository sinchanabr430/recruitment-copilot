"""SQLite tables for Milestone 3 (same names as the spec): interview_questions, interview_results, interview_logs,
ats_candidates. Created on first use inside the project's existing database."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from src.storage.db import _connect, init_db

_DDL = """
CREATE TABLE IF NOT EXISTS interview_questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_role    TEXT,
    question    TEXT,
    difficulty  TEXT,
    category    TEXT,
    key_points  TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS interview_results (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT,
    candidate_id INTEGER,
    candidate_name TEXT,
    job_role     TEXT,
    category     TEXT,
    question     TEXT,
    answer       TEXT,
    score        REAL,
    feedback     TEXT,
    created_at   TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS interview_logs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER,
    question     TEXT,
    answer       TEXT,
    score        REAL,
    created_at   TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS interview_assignments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER,
    recruiter_id INTEGER,
    job_role     TEXT,
    level        TEXT,
    questions    TEXT,
    status       TEXT DEFAULT 'assigned',
    session_id   TEXT,
    created_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS ats_candidates (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_name TEXT,
    email          TEXT,
    phone          TEXT,
    job_role       TEXT,
    ats_source     TEXT,
    external_id    TEXT,
    status         TEXT,
    profile_id     INTEGER,
    interview_score REAL,
    extra          TEXT,
    updated_at     TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (ats_source, external_id)
);
"""


def ensure_tables(db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.executescript(_DDL)


# ------------------------------------------------------------------ questions
def save_questions(role: str, questions, db_path: Optional[Path] = None) -> int:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        conn.executemany(
            "INSERT INTO interview_questions (job_role, question, difficulty, category, key_points) VALUES (?,?,?,?,?)",
            [(role, q.question, q.difficulty, q.category, json.dumps(q.key_points)) for q in questions])
    return len(questions)


def count_saved_questions(db_path: Optional[Path] = None) -> Dict[str, int]:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT job_role, COUNT(*) n FROM interview_questions GROUP BY job_role").fetchall()
    return {r["job_role"]: r["n"] for r in rows}


# ------------------------------------------------------------------ interview results
def save_session(session, db_path: Optional[Path] = None) -> int:
    """Store every answered question of a finished (or partial) InterviewSession. Replaces earlier rows of the session."""
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM interview_results WHERE session_id = ?", (session.session_id,))
        for r in session.records:
            conn.execute(
                "INSERT INTO interview_results (session_id, candidate_id, candidate_name, job_role, category, question, "
                "answer, score, feedback) VALUES (?,?,?,?,?,?,?,?,?)",
                (session.session_id, session.candidate_id, session.candidate_name, session.role, r.question.category,
                 r.question.question, r.answer, r.evaluation.score, r.evaluation.feedback))
            conn.execute("INSERT INTO interview_logs (candidate_id, question, answer, score) VALUES (?,?,?,?)",
                         (session.candidate_id, r.question.question, r.answer, r.evaluation.score))
    return len(session.records)


def list_interviews(db_path: Optional[Path] = None) -> List[Dict]:
    """One row per interview session, newest first."""
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT session_id, candidate_id, candidate_name, job_role, COUNT(*) AS answered, "
            "ROUND(AVG(score), 1) AS overall, MAX(created_at) AS taken_at FROM interview_results "
            "GROUP BY session_id ORDER BY MAX(id) DESC").fetchall()
    return [dict(r) for r in rows]


def get_interview_rows(session_id: str, db_path: Optional[Path] = None) -> List[Dict]:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM interview_results WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ ATS candidates
def upsert_ats_candidates(candidates, source: str, db_path: Optional[Path] = None) -> int:
    """Insert or update candidates pulled from an ATS; links each to a local profile with the same e-mail."""
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        by_email = {(r["email"] or "").lower(): r["id"]
                    for r in conn.execute("SELECT id, email FROM candidates WHERE email IS NOT NULL AND email != ''")}
        for c in candidates:
            profile_id = by_email.get((c.email or "").lower())
            conn.execute(
                "INSERT INTO ats_candidates (candidate_name, email, phone, job_role, ats_source, external_id, status, "
                "profile_id, extra, updated_at) VALUES (?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(ats_source, external_id) DO UPDATE SET candidate_name=excluded.candidate_name, "
                "email=excluded.email, phone=excluded.phone, job_role=excluded.job_role, status=excluded.status, "
                "profile_id=COALESCE(excluded.profile_id, ats_candidates.profile_id), extra=excluded.extra, "
                "updated_at=CURRENT_TIMESTAMP",
                (c.name, c.email, c.phone, c.job_role, source, str(c.external_id), c.status, profile_id,
                 json.dumps(c.extra or {})))
    return len(candidates)


def list_ats_candidates(source: Optional[str] = None, db_path: Optional[Path] = None) -> List[Dict]:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        if source:
            rows = conn.execute("SELECT * FROM ats_candidates WHERE ats_source = ? ORDER BY id", (source,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM ats_candidates ORDER BY id").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["extra"] = json.loads(d["extra"] or "{}")
        out.append(d)
    return out


def get_ats_candidate(row_id: int, db_path: Optional[Path] = None) -> Optional[Dict]:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        r = conn.execute("SELECT * FROM ats_candidates WHERE id = ?", (row_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["extra"] = json.loads(d["extra"] or "{}")
    return d


def set_ats_status(row_id: int, status: str, score: Optional[float] = None, db_path: Optional[Path] = None) -> None:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        conn.execute("UPDATE ats_candidates SET status = ?, interview_score = COALESCE(?, interview_score), "
                     "updated_at = CURRENT_TIMESTAMP WHERE id = ?", (status, score, row_id))


# ------------------------------------------------------------------ interviews assigned to candidates
def create_assignment(candidate_id: int, recruiter_id: Optional[int], role: str, level: str, questions,
                      db_path: Optional[Path] = None) -> int:
    """A recruiter assigns a set of questions to a candidate profile. Returns the assignment id."""
    ensure_tables(db_path)
    payload = json.dumps([{k: v for k, v in q.to_dict().items() if k != "time_hint"} for q in questions])
    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO interview_assignments (candidate_id, recruiter_id, job_role, level, questions) VALUES (?,?,?,?,?)",
            (candidate_id, recruiter_id, role, level, payload))
        return cur.lastrowid


def _assignment(row) -> Dict:
    d = dict(row)
    d["questions"] = json.loads(d["questions"] or "[]")
    return d


def list_assignments(candidate_id: Optional[int] = None, status: Optional[str] = None,
                     db_path: Optional[Path] = None) -> List[Dict]:
    ensure_tables(db_path)
    sql, args = "SELECT a.*, c.name AS candidate_name FROM interview_assignments a LEFT JOIN candidates c ON c.id = a.candidate_id", []
    where = []
    if candidate_id is not None:
        where.append("a.candidate_id = ?")
        args.append(candidate_id)
    if status:
        where.append("a.status = ?")
        args.append(status)
    if where:
        sql += " WHERE " + " AND ".join(where)
    with _connect(db_path) as conn:
        rows = conn.execute(sql + " ORDER BY a.id DESC", args).fetchall()
    return [_assignment(r) for r in rows]


def get_assignment(assignment_id: int, db_path: Optional[Path] = None) -> Optional[Dict]:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM interview_assignments WHERE id = ?", (assignment_id,)).fetchone()
    return _assignment(row) if row else None


def complete_assignment(assignment_id: int, session_id: str, db_path: Optional[Path] = None) -> None:
    ensure_tables(db_path)
    with _connect(db_path) as conn:
        conn.execute("UPDATE interview_assignments SET status = 'completed', session_id = ?, "
                     "completed_at = CURRENT_TIMESTAMP WHERE id = ?", (session_id, assignment_id))


# ------------------------------------------------------------------
# Independent candidate practice interviews (private from recruiters)
# ------------------------------------------------------------------

def save_practice_session(session, db_path: Optional[Path] = None) -> None:
    """Save a candidate's independent practice session separately."""
    ensure_tables(db_path)

    payload = {
        "overall": round(
            sum(r.evaluation.score for r in session.records) / len(session.records), 1
        ) if session.records else 0,
        "questions_answered": len(session.records),
        "details": [
            {
                "question": r.question.question,
                "category": r.question.category,
                "difficulty": r.question.difficulty,
                "answer": r.answer,
                "score": r.evaluation.score,
                "feedback": r.evaluation.feedback,
                "missing": r.evaluation.missing,
            }
            for r in session.records
        ],
    }

    with _connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS candidate_practice_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                candidate_id INTEGER NOT NULL,
                job_role TEXT NOT NULL,
                level TEXT NOT NULL,
                report_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            INSERT OR REPLACE INTO candidate_practice_sessions
            (session_id, candidate_id, job_role, level, report_json)
            VALUES (?, ?, ?, ?, ?)
        """, (
            session.session_id,
            session.candidate_id,
            session.role,
            session.level,
            json.dumps(payload),
        ))


def list_practice_sessions(candidate_id: int, db_path: Optional[Path] = None) -> List[Dict]:
    """Return only the specified candidate's private practice history."""
    ensure_tables(db_path)

    with _connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS candidate_practice_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                candidate_id INTEGER NOT NULL,
                job_role TEXT NOT NULL,
                level TEXT NOT NULL,
                report_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        rows = conn.execute("""
            SELECT * FROM candidate_practice_sessions
            WHERE candidate_id = ?
            ORDER BY id DESC
        """, (candidate_id,)).fetchall()

    results = []
    for row in rows:
        item = dict(row)
        item["report"] = json.loads(item.pop("report_json"))
        results.append(item)

    return results


def _owners(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS interview_owners (session_id TEXT PRIMARY KEY, recruiter_id INTEGER)")


def mark_owner(session_id, recruiter_id):
    ensure_tables()
    with _connect(None) as conn:
        _owners(conn)
        conn.execute("INSERT OR REPLACE INTO interview_owners VALUES (?,?)", (session_id, recruiter_id))


def list_interviews_for(recruiter_id):
    ensure_tables()
    with _connect(None) as conn:
        _owners(conn)
        mine = {r["session_id"] for r in conn.execute(
            "SELECT session_id FROM interview_assignments WHERE recruiter_id=? "
            "UNION SELECT session_id FROM interview_owners WHERE recruiter_id=?",
            (recruiter_id, recruiter_id))}
    return [i for i in list_interviews() if i["session_id"] in mine]
