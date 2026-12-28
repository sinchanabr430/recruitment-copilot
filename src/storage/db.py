"""SQLite persistence (standard library only): users, candidates, jobs, applications."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from src.config import DB_PATH
from src.storage import migrations
from src.models.job import Job
from src.models.profile import CandidateProfile

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('candidate', 'recruiter', 'admin')),
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    active        INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS candidates (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT,
    email         TEXT,
    phone         TEXT,
    source_file   TEXT,
    completeness  REAL,
    profile_json  TEXT NOT NULL,
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    user_id       INTEGER
);
CREATE INDEX IF NOT EXISTS idx_candidates_email ON candidates(email);
CREATE TABLE IF NOT EXISTS jobs (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    recruiter_id         INTEGER,
    title                TEXT NOT NULL,
    company              TEXT,
    location             TEXT,
    description          TEXT,
    required_skills      TEXT NOT NULL DEFAULT '[]',
    preferred_skills     TEXT NOT NULL DEFAULT '[]',
    min_experience_years REAL DEFAULT 0,
    education_level      TEXT DEFAULT '',
    status               TEXT DEFAULT 'open',
    created_at           TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS applications (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id        INTEGER NOT NULL,
    candidate_id  INTEGER NOT NULL,
    applied_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (job_id, candidate_id)
);
CREATE TABLE IF NOT EXISTS admin_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_name  TEXT,
    action      TEXT NOT NULL,
    target      TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def _connect(db_path: Optional[Path] = None):
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


connection = _connect            # public alias used by the service modules (moderation, ATS)


def init_db(db_path: Optional[Path] = None) -> None:
    """Create tables and upgrade older databases (adds candidates.user_id)."""
    with _connect(db_path) as conn:
        conn.executescript(_SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(candidates)")}
        if "user_id" not in cols:
            conn.execute("ALTER TABLE candidates ADD COLUMN user_id INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_candidates_user ON candidates(user_id)")
        _migrate_users_table(conn)
        migrations.apply(conn)           # moderation + ATS columns/tables (idempotent)


def _migrate_users_table(conn: sqlite3.Connection) -> None:
    """Older databases only allow the roles candidate/recruiter. SQLite cannot alter a CHECK
    constraint, so the table is rebuilt once (all existing users are kept)."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()
    if row and "'admin'" not in row["sql"]:
        conn.executescript("""
            ALTER TABLE users RENAME TO users_old;
            CREATE TABLE users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt          TEXT NOT NULL,
                role          TEXT NOT NULL CHECK (role IN ('candidate', 'recruiter', 'admin')),
                created_at    TEXT DEFAULT CURRENT_TIMESTAMP,
                active        INTEGER NOT NULL DEFAULT 1
            );
            INSERT INTO users (id, name, email, password_hash, salt, role, created_at)
                SELECT id, name, email, password_hash, salt, role, created_at FROM users_old;
            DROP TABLE users_old;
        """)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
    if "active" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1")


# ===================================================================== users
def create_user(name: str, email: str, password_hash: str, salt: str, role: str,
                db_path: Optional[Path] = None) -> int:
    """Insert a user. Raises sqlite3.IntegrityError if the e-mail already exists."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, salt, role) VALUES (?, ?, ?, ?, ?)",
            (name, email, password_hash, salt, role))
        return cur.lastrowid


def get_user_by_email(email: str, db_path: Optional[Path] = None) -> Optional[Dict]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def link_profile_to_user(user_id: int, email: str,
                         db_path: Optional[Path] = None) -> Optional[int]:
    """Safely link one existing unclaimed candidate profile to its candidate account."""
    init_db(db_path)
    normalized_email = (email or "").strip().lower()
    if not normalized_email:
        return None

    with _connect(db_path) as conn:
        user = conn.execute(
            "SELECT id, role FROM users WHERE id=?", (user_id,)
        ).fetchone()
        if not user or user["role"] != "candidate":
            return None

        existing = conn.execute(
            "SELECT id FROM candidates WHERE user_id=?", (user_id,)
        ).fetchone()
        if existing:
            return None  # already linked

        matches = conn.execute(
            "SELECT id FROM candidates "
            "WHERE user_id IS NULL AND email IS NOT NULL "
            "AND lower(trim(email))=? ORDER BY id",
            (normalized_email,)
        ).fetchall()

        # Do not guess if more than one profile has the same email.
        if len(matches) != 1:
            return None

        candidate_id = matches[0]["id"]
        result = conn.execute(
            "UPDATE candidates SET user_id=? "
            "WHERE id=? AND user_id IS NULL",
            (user_id, candidate_id)
        )
        return candidate_id if result.rowcount == 1 else None


# ================================================================= candidates
def save_profile(profile: CandidateProfile, db_path: Optional[Path] = None,
                 user_id: Optional[int] = None) -> int:
    """Insert or update a profile and return its id.

    * user_id given  -> one profile per candidate account (replaced on re-upload)
    * user_id absent -> recruiter-added profile, de-duplicated by e-mail / file name
    """
    init_db(db_path)
    values = (profile.name, profile.email, profile.phone, profile.source_file,
              profile.completeness, profile.to_json())
    with _connect(db_path) as conn:
        if user_id is not None:
            row = conn.execute("SELECT id FROM candidates WHERE user_id = ?", (user_id,)).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM candidates WHERE user_id IS NULL AND "
                "((email IS NOT NULL AND email = ?) OR source_file = ?)",
                (profile.email, profile.source_file)).fetchone()
        if row:
            conn.execute(
                "UPDATE candidates SET name=?, email=?, phone=?, source_file=?, completeness=?, "
                "profile_json=?, review_status='pending', review_note=NULL, "
                "reviewed_by=NULL, reviewed_at=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (*values, row["id"]))
            return row["id"]
        cur = conn.execute(
            "INSERT INTO candidates (name, email, phone, source_file, completeness, profile_json, user_id, review_status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')", (*values, user_id))
        return cur.lastrowid


def list_candidates(db_path: Optional[Path] = None) -> List[Dict]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, name, email, phone, source_file, completeness, created_at, user_id "
            "FROM candidates ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def get_profile(candidate_id: int, db_path: Optional[Path] = None) -> Optional[CandidateProfile]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT profile_json FROM candidates WHERE id=?", (candidate_id,)).fetchone()
    return CandidateProfile.from_dict(json.loads(row["profile_json"])) if row else None


def get_candidate_by_user(user_id: int, db_path: Optional[Path] = None) -> Optional[Tuple[int, CandidateProfile]]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT id, profile_json FROM candidates WHERE user_id = ?", (user_id,)).fetchone()
    return (row["id"], CandidateProfile.from_dict(json.loads(row["profile_json"]))) if row else None


def list_profiles(db_path: Optional[Path] = None) -> List[Tuple[int, str, CandidateProfile]]:
    """All saved candidates as (id, created_at, profile), newest first."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT id, created_at, profile_json FROM candidates ORDER BY id DESC").fetchall()
    return [(r["id"], r["created_at"], CandidateProfile.from_dict(json.loads(r["profile_json"]))) for r in rows]


def delete_candidate(candidate_id: int, db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM applications WHERE candidate_id=?", (candidate_id,))
        conn.execute("DELETE FROM candidates WHERE id=?", (candidate_id,))


# ======================================================================= jobs
def _row_to_job(r: sqlite3.Row) -> Job:
    return Job(id=r["id"], recruiter_id=r["recruiter_id"], title=r["title"], company=r["company"] or "",
               location=r["location"] or "", description=r["description"] or "",
               required_skills=json.loads(r["required_skills"] or "[]"),
               preferred_skills=json.loads(r["preferred_skills"] or "[]"),
               min_experience_years=float(r["min_experience_years"] or 0),
               education_level=r["education_level"] or "", status=r["status"] or "open",
               created_at=r["created_at"])


def create_job(job: Job, db_path: Optional[Path] = None) -> int:
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO jobs (recruiter_id, title, company, location, description, required_skills, "
            "preferred_skills, min_experience_years, education_level, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (job.recruiter_id, job.title, job.company, job.location, job.description,
             json.dumps(job.required_skills), json.dumps(job.preferred_skills),
             job.min_experience_years, job.education_level, job.status))
        return cur.lastrowid


def get_job(job_id: int, db_path: Optional[Path] = None) -> Optional[Job]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return _row_to_job(row) if row else None


def list_jobs(status: Optional[str] = None, recruiter_id: Optional[int] = None,
              db_path: Optional[Path] = None) -> List[Job]:
    init_db(db_path)
    sql, params, where = "SELECT * FROM jobs", [], []
    if status:
        where.append("status = ?"); params.append(status)
    if recruiter_id is not None:
        where.append("recruiter_id = ?"); params.append(recruiter_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    with _connect(db_path) as conn:
        rows = conn.execute(sql + " ORDER BY id DESC", params).fetchall()
    return [_row_to_job(r) for r in rows]


def set_job_status(job_id: int, status: str, db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("UPDATE jobs SET status=? WHERE id=?", (status, job_id))


def delete_job(job_id: int, db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM applications WHERE job_id=?", (job_id,))
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))


# ============================================================== applications
def apply_to_job(job_id: int, candidate_id: int, db_path: Optional[Path] = None) -> bool:
    """Returns False if the candidate had already applied."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute("INSERT OR IGNORE INTO applications (job_id, candidate_id) VALUES (?, ?)",
                           (job_id, candidate_id))
        return cur.rowcount > 0


def applied_job_ids(candidate_id: int, db_path: Optional[Path] = None) -> Set[int]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT job_id FROM applications WHERE candidate_id=?", (candidate_id,)).fetchall()
    return {r["job_id"] for r in rows}


def list_applicant_ids(job_id: int, db_path: Optional[Path] = None) -> Set[int]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT candidate_id FROM applications WHERE job_id=?", (job_id,)).fetchall()
    return {r["candidate_id"] for r in rows}


def application_counts(db_path: Optional[Path] = None) -> Dict[int, int]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT job_id, COUNT(*) AS n FROM applications GROUP BY job_id").fetchall()
    return {r["job_id"]: r["n"] for r in rows}


# ============================================================== administration
def list_users(db_path: Optional[Path] = None) -> List[Dict]:
    """Every account (never includes password data), newest first."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT id, name, email, role, active, created_at FROM users ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def get_user(user_id: int, db_path: Optional[Path] = None) -> Optional[Dict]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT id, name, email, role, active, created_at FROM users WHERE id=?",
                           (user_id,)).fetchone()
    return dict(row) if row else None


def count_active_admins(db_path: Optional[Path] = None) -> int:
    init_db(db_path)
    with _connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0]


def set_user_active(user_id: int, active: bool, db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("UPDATE users SET active=? WHERE id=?", (1 if active else 0, user_id))


def delete_user(user_id: int, db_path: Optional[Path] = None) -> None:
    """Delete an account together with everything it owns:
    candidate -> profile + applications; recruiter -> posted jobs + their applications."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cand_ids = [r["id"] for r in conn.execute("SELECT id FROM candidates WHERE user_id=?", (user_id,))]
        for cid in cand_ids:
            conn.execute("DELETE FROM applications WHERE candidate_id=?", (cid,))
            conn.execute("DELETE FROM candidates WHERE id=?", (cid,))
        job_ids = [r["id"] for r in conn.execute("SELECT id FROM jobs WHERE recruiter_id=?", (user_id,))]
        for jid in job_ids:
            conn.execute("DELETE FROM applications WHERE job_id=?", (jid,))
            conn.execute("DELETE FROM jobs WHERE id=?", (jid,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))


def list_applications(db_path: Optional[Path] = None) -> List[Dict]:
    """All applications with candidate and job names."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT a.id, a.job_id, a.candidate_id, a.applied_at, c.name AS candidate, j.title AS job, j.company AS company "
            "FROM applications a JOIN candidates c ON c.id = a.candidate_id "
            "JOIN jobs j ON j.id = a.job_id ORDER BY a.id DESC").fetchall()
    return [dict(r) for r in rows]


def log_admin_action(admin_name: str, action: str, target: str = "", db_path: Optional[Path] = None) -> None:
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("INSERT INTO admin_log (admin_name, action, target) VALUES (?, ?, ?)",
                     (admin_name, action, target))


def list_admin_log(limit: int = 50, db_path: Optional[Path] = None) -> List[Dict]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT admin_name, action, target, created_at FROM admin_log "
                            "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def platform_stats(db_path: Optional[Path] = None) -> Dict[str, int]:
    """Headline numbers for the admin overview."""
    init_db(db_path)
    with _connect(db_path) as conn:
        def one(sql):
            return conn.execute(sql).fetchone()[0]
        return {
            "users": one("SELECT COUNT(*) FROM users"),
            "candidates_accounts": one("SELECT COUNT(*) FROM users WHERE role='candidate'"),
            "recruiters": one("SELECT COUNT(*) FROM users WHERE role='recruiter'"),
            "admins": one("SELECT COUNT(*) FROM users WHERE role='admin'"),
            "disabled": one("SELECT COUNT(*) FROM users WHERE active=0"),
            "profiles": one("SELECT COUNT(*) FROM candidates"),
            "jobs": one("SELECT COUNT(*) FROM jobs"),
            "open_jobs": one("SELECT COUNT(*) FROM jobs WHERE status='open'"),
            "applications": one("SELECT COUNT(*) FROM applications"),
        }
