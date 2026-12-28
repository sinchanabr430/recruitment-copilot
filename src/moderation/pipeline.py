"""Applications (pipeline stages), interviews and hiring-report queries for the moderator workspace."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from src.moderation.service import ModerationError, display_name
from src.storage import db

STAGES = ["applied", "screening", "interview", "offer", "hired", "rejected"]
STAGE_LABELS = {"applied": "Applied", "screening": "Screening", "interview": "Interview", "offer": "Offer",
                "hired": "Hired", "rejected": "Rejected"}
INTERVIEW_MODES = ["video", "phone", "onsite"]
INTERVIEW_STATUSES = ["scheduled", "completed", "cancelled", "no_show"]


# ------------------------------------------------------------------ applications
def list_applications(stage: Optional[str] = None, job_id: Optional[int] = None,
                      db_path: Optional[Path] = None) -> List[Dict]:
    db.init_db(db_path)
    sql = ("SELECT a.id, a.job_id, a.candidate_id, a.applied_at, a.stage, a.source, "
           "c.name AS candidate_name, c.email AS candidate_email, j.title AS job, j.company AS company "
           "FROM applications a JOIN candidates c ON c.id = a.candidate_id JOIN jobs j ON j.id = a.job_id")
    where, params = [], []
    if stage:
        where.append("a.stage = ?"); params.append(stage)
    if job_id:
        where.append("a.job_id = ?"); params.append(job_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    with db.connection(db_path) as conn:
        rows = conn.execute(sql + " ORDER BY a.id DESC", params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["candidate"] = display_name(d.pop("candidate_name"), d["candidate_id"])
        out.append(d)
    return out


def set_stage(admin: dict, application_ids, stage: str, db_path: Optional[Path] = None) -> int:
    if stage not in STAGES:
        raise ModerationError("Unknown pipeline stage.")
    n = 0
    for aid in dict.fromkeys(application_ids):
        with db.connection(db_path) as conn:
            cur = conn.execute("UPDATE applications SET stage=? WHERE id=?", (stage, aid))
            n += cur.rowcount
        db.log_admin_action(admin["name"], f"Moved application to {STAGE_LABELS[stage]}", f"application #{aid}", db_path)
    return n


# ------------------------------------------------------------------ interviews
def schedule_interview(admin: dict, application_id: int, when: datetime, mode: str, interviewer: str,
                       notes: str = "", db_path: Optional[Path] = None) -> int:
    if mode not in INTERVIEW_MODES:
        raise ModerationError("Choose how the interview will take place.")
    if not (interviewer or "").strip():
        raise ModerationError("Enter the interviewer's name.")
    if when < datetime.now().replace(second=0, microsecond=0):
        raise ModerationError("The interview time is in the past.")
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        if not conn.execute("SELECT 1 FROM applications WHERE id=?", (application_id,)).fetchone():
            raise ModerationError("That application no longer exists.")
        cur = conn.execute("INSERT INTO interviews (application_id, scheduled_at, mode, interviewer, notes, created_by) "
                           "VALUES (?,?,?,?,?,?)",
                           (application_id, when.strftime("%Y-%m-%d %H:%M"), mode, interviewer.strip(),
                            notes.strip() or None, admin["name"]))
        conn.execute("UPDATE applications SET stage='interview' WHERE id=? AND stage IN ('applied','screening')",
                     (application_id,))
        iid = cur.lastrowid
    db.log_admin_action(admin["name"], "Scheduled interview", f"application #{application_id}", db_path)
    return iid


def list_interviews(status: Optional[str] = None, db_path: Optional[Path] = None) -> List[Dict]:
    db.init_db(db_path)
    sql = ("SELECT i.id, i.application_id, i.scheduled_at, i.mode, i.interviewer, i.status, i.notes, "
           "c.id AS candidate_id, c.name AS candidate_name, j.title AS job "
           "FROM interviews i JOIN applications a ON a.id = i.application_id "
           "JOIN candidates c ON c.id = a.candidate_id JOIN jobs j ON j.id = a.job_id")
    params = []
    if status:
        sql += " WHERE i.status = ?"; params.append(status)
    with db.connection(db_path) as conn:
        rows = conn.execute(sql + " ORDER BY i.scheduled_at", params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["candidate"] = display_name(d.pop("candidate_name"), d["candidate_id"])
        out.append(d)
    return out


def set_interview_status(admin: dict, interview_id: int, status: str, db_path: Optional[Path] = None) -> None:
    if status not in INTERVIEW_STATUSES:
        raise ModerationError("Unknown interview status.")
    with db.connection(db_path) as conn:
        conn.execute("UPDATE interviews SET status=? WHERE id=?", (status, interview_id))
    db.log_admin_action(admin["name"], f"Interview marked {status}", f"#{interview_id}", db_path)


# ------------------------------------------------------------------ reports
def funnel(db_path: Optional[Path] = None) -> Dict[str, int]:
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        rows = conn.execute("SELECT stage, COUNT(*) FROM applications GROUP BY stage").fetchall()
    counts = {s: 0 for s in STAGES}
    counts.update({r[0]: r[1] for r in rows})
    return counts


def per_job_report(db_path: Optional[Path] = None) -> List[Dict]:
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        rows = conn.execute(
            "SELECT j.id, j.title, j.company, j.status, j.source, COUNT(a.id) AS applications, "
            "SUM(CASE WHEN a.stage='interview' THEN 1 ELSE 0 END) AS interviewing, "
            "SUM(CASE WHEN a.stage='offer' THEN 1 ELSE 0 END) AS offers, "
            "SUM(CASE WHEN a.stage='hired' THEN 1 ELSE 0 END) AS hired "
            "FROM jobs j LEFT JOIN applications a ON a.job_id = j.id GROUP BY j.id ORDER BY applications DESC, j.id DESC"
        ).fetchall()
    return [dict(r) for r in rows]
