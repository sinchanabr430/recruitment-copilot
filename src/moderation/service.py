"""Moderator workspace logic: candidate reviews, job approvals, data removal.

All state changes are validated here and written to the audit log (``admin_log``), so the Streamlit pages stay thin.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from src import config
from src.models.profile import CandidateProfile
from src.storage import db


STATUS_LABELS = {"pending": "Pending review", "approved": "Approved", "rejected": "Rejected",
                 "changes_requested": "Changes requested"}
LABEL_TO_STATUS = {v: k for k, v in STATUS_LABELS.items()}
JOB_STATUS_LABELS = {"pending": "Awaiting approval", "open": "Open", "closed": "Closed", "rejected": "Rejected"}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class ModerationError(Exception):
    """Raised with a message that is safe to show to the moderator."""


# ------------------------------------------------------------------ display helpers
def _cap_word(word: str) -> str:
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), word)       # O'NEIL -> O'Neil, ANNE-MARIE -> Anne-Marie


def normalise_name(name: Optional[str]) -> str:
    """'PRIYA VERMA' -> 'Priya Verma', 'john doe' -> 'John Doe'. Words already in mixed case (McDonald) and
    short initials (K. R.) are left exactly as written."""
    words = " ".join((name or "").split()).split(" ")
    if not words or words == [""]:
        return ""
    all_lower = all(w.islower() for w in words if any(c.isalpha() for c in w))
    out = []
    for w in words:
        letters = [c for c in w if c.isalpha()]
        shout = w.isupper() and len(letters) > 2
        out.append(_cap_word(w) if shout or (all_lower and letters) else w)
    return " ".join(out)


def initials(name: Optional[str]) -> str:
    parts = normalise_name(name).split()
    return ((parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()) if parts else "?"


def display_name(name: Optional[str], candidate_id: int) -> str:
    return normalise_name(name) or f"Candidate · #{candidate_id}"


@dataclass
class ReviewRow:
    id: int
    name: str                 # normalised or ""
    email: str
    source_file: str
    source: str               # upload | greenhouse | ...
    created_at: str
    status: str
    completeness: float
    note: str
    reviewed_by: str
    reviewed_at: str

    @property
    def title(self) -> str:
        return display_name(self.name, self.id)

    @property
    def subtitle(self) -> str:
        bits = [self.email or "", self.source_file or ""]
        bits = [b for b in bits if b]
        return " · ".join(bits)

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status.title())


def _row(r) -> ReviewRow:
    return ReviewRow(id=r["id"], name=normalise_name(r["name"]), email=r["email"] or "",
                     source_file=r["source_file"] or "", source=r["source"] or "upload",
                     created_at=(r["created_at"] or "")[:10], status=r["review_status"] or "pending",
                     completeness=float(r["completeness"] or 0), note=r["review_note"] or "",
                     reviewed_by=r["reviewed_by"] or "", reviewed_at=(r["reviewed_at"] or "")[:16])


# ------------------------------------------------------------------ candidate reviews
def list_reviews(status: Optional[str] = None, query: str = "", db_path: Optional[Path] = None) -> List[ReviewRow]:
    """Pending first, then newest first. ``query`` matches name, e-mail, id or file name."""
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, name, email, source_file, source, created_at, review_status, completeness, review_note, "
            "reviewed_by, reviewed_at FROM candidates").fetchall()
    out = [_row(r) for r in rows]
    if status:
        out = [r for r in out if r.status == status]
    q = (query or "").strip().lower().lstrip("#")
    if q:
        out = [r for r in out if q in " ".join([r.name, r.email, r.source_file, str(r.id)]).lower()]
    order = {"pending": 0, "changes_requested": 1, "rejected": 2, "approved": 3}
    out.sort(key=lambda r: (order.get(r.status, 9), -r.id))
    return out


def review_counts(db_path: Optional[Path] = None) -> Dict[str, int]:
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        rows = conn.execute("SELECT review_status, COUNT(*) FROM candidates GROUP BY review_status").fetchall()
    counts = {k: 0 for k in STATUS_LABELS}
    counts.update({r[0]: r[1] for r in rows})
    counts["total"] = sum(counts[k] for k in STATUS_LABELS)
    return counts


def _set_status(admin: dict, ids: Iterable[int], status: str, note: str, action: str,
                db_path: Optional[Path]) -> int:
    n = 0
    for cid in dict.fromkeys(ids):
        profile = db.get_profile(cid, db_path)
        if profile is None:
            continue
        with db.connection(db_path) as conn:
            conn.execute("UPDATE candidates SET review_status=?, review_note=?, reviewed_by=?, "
                         "reviewed_at=CURRENT_TIMESTAMP WHERE id=?", (status, note or None, admin["name"], cid))
        db.log_admin_action(admin["name"], action, f"{display_name(profile.name, cid)} (#{cid})", db_path)
        n += 1
    return n


def approve_candidates(admin: dict, ids: Iterable[int], note: str = "", db_path: Optional[Path] = None) -> int:
    return _set_status(admin, ids, "approved", note, "Approved candidate", db_path)


def reject_candidates(admin: dict, ids: Iterable[int], note: str, db_path: Optional[Path] = None) -> int:
    if not (note or "").strip():
        raise ModerationError("Please give a short reason - it is kept in the audit trail.")
    return _set_status(admin, ids, "rejected", note.strip(), "Rejected candidate", db_path)


def request_changes(admin: dict, ids: Iterable[int], note: str, db_path: Optional[Path] = None) -> int:
    if not (note or "").strip():
        raise ModerationError("Tell the candidate or recruiter what needs to change.")
    return _set_status(admin, ids, "changes_requested", note.strip(), "Requested changes", db_path)


def auto_approve(candidate_id: int, actor_name: str, db_path: Optional[Path] = None) -> None:
    """Recruiter uploads and trusted ATS imports skip the queue."""
    _set_status({"name": actor_name}, [candidate_id], "approved", "Auto-approved", "Auto-approved candidate", db_path)


def update_contact(admin: dict, candidate_id: int, name: str, email: str, phone: str,
                   db_path: Optional[Path] = None) -> None:
    """Let the moderator fix what the parser missed (the screenshot's anonymous 'Candidate #9' rows)."""
    email = (email or "").strip()
    if email and not _EMAIL_RE.match(email):
        raise ModerationError("That e-mail address does not look valid.")
    profile = db.get_profile(candidate_id, db_path)
    if profile is None:
        raise ModerationError("That candidate no longer exists.")
    profile.name = normalise_name(name) or None
    profile.email = email or None
    profile.phone = (phone or "").strip() or None
    profile.warnings = [w for w in profile.warnings
                        if not (w == "Could not extract name." and profile.name)
                        and not (w == "Could not extract email." and profile.email)
                        and not (w == "Could not extract phone." and profile.phone)]
    profile.compute_completeness()
    with db.connection(db_path) as conn:
        conn.execute("UPDATE candidates SET name=?, email=?, phone=?, completeness=?, profile_json=?, "
                     "updated_at=CURRENT_TIMESTAMP WHERE id=?",
                     (profile.name, profile.email, profile.phone, profile.completeness, profile.to_json(),
                      candidate_id))
    db.log_admin_action(admin["name"], "Edited candidate contact details", f"#{candidate_id}", db_path)


def visible_profiles(db_path: Optional[Path] = None) -> List[Tuple[int, str, CandidateProfile]]:
    """The talent pool recruiters may see: approved profiles only (everything when moderation is switched off)."""
    rows = db.list_profiles(db_path)
    if not config.MODERATION_ENFORCED:
        return rows
    with db.connection(db_path) as conn:
        ok = {r[0] for r in conn.execute("SELECT id FROM candidates WHERE review_status='approved'")}
    return [r for r in rows if r[0] in ok]


# ------------------------------------------------------------------ job approvals
def pending_jobs(db_path: Optional[Path] = None):
    return db.list_jobs(status="pending", db_path=db_path)


def approve_jobs(admin: dict, job_ids: Iterable[int], db_path: Optional[Path] = None) -> int:
    n = 0
    for jid in dict.fromkeys(job_ids):
        job = db.get_job(jid, db_path)
        if job is None or job.status not in ("pending", "rejected"):
            continue
        db.set_job_status(jid, "open", db_path)
        with db.connection(db_path) as conn:
            conn.execute("UPDATE jobs SET review_note=NULL WHERE id=?", (jid,))
        db.log_admin_action(admin["name"], "Approved job posting", f"{job.title} (#{jid})", db_path)
        n += 1
    return n


def reject_jobs(admin: dict, job_ids: Iterable[int], note: str, db_path: Optional[Path] = None) -> int:
    if not (note or "").strip():
        raise ModerationError("Please give the recruiter a reason for rejecting the job.")
    n = 0
    for jid in dict.fromkeys(job_ids):
        job = db.get_job(jid, db_path)
        if job is None or job.status != "pending":
            continue
        db.set_job_status(jid, "rejected", db_path)
        with db.connection(db_path) as conn:
            conn.execute("UPDATE jobs SET review_note=? WHERE id=?", (note.strip(), jid))
        db.log_admin_action(admin["name"], "Rejected job posting", f"{job.title} (#{jid}) - {note.strip()}", db_path)
        n += 1
    return n


def job_review_note(job_id: int, db_path: Optional[Path] = None) -> str:
    with db.connection(db_path) as conn:
        row = conn.execute("SELECT review_note FROM jobs WHERE id=?", (job_id,)).fetchone()
    return (row[0] or "") if row else ""


# ------------------------------------------------------------------ badges for the sidebar
def sidebar_counts(db_path: Optional[Path] = None) -> Dict[str, int]:
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "jobs_pending": one("SELECT COUNT(*) FROM jobs WHERE status='pending'"),
            "reviews_pending": one("SELECT COUNT(*) FROM candidates WHERE review_status='pending'"),
            "interviews_scheduled": one("SELECT COUNT(*) FROM interviews WHERE status='scheduled'"),
        }


# ------------------------------------------------------------------ data removal (right to erasure)
def find_candidates(query: str, db_path: Optional[Path] = None) -> List[ReviewRow]:
    query = (query or "").strip()
    return list_reviews(query=query, db_path=db_path) if query else []


def erase_candidate(admin: dict, candidate_id: int, mode: str, reason: str,
                    db_path: Optional[Path] = None) -> str:
    """mode='delete' removes the record and its applications; mode='anonymise' keeps anonymous statistics.

    ATS-imported people are added to ``erased_external_ids`` so the next sync cannot silently bring them back.
    """
    if mode not in ("delete", "anonymise"):
        raise ModerationError("Unknown removal mode.")
    if not (reason or "").strip():
        raise ModerationError("Record why the data is being removed (e.g. 'GDPR request from the candidate').")
    profile = db.get_profile(candidate_id, db_path)
    if profile is None:
        raise ModerationError("That candidate no longer exists.")
    with db.connection(db_path) as conn:
        row = conn.execute("SELECT source, external_id FROM candidates WHERE id=?", (candidate_id,)).fetchone()
        if row and row["external_id"]:
            conn.execute("INSERT OR IGNORE INTO erased_external_ids (source, external_id) VALUES (?, ?)",
                         (row["source"], row["external_id"]))
    label = f"#{candidate_id} ({reason.strip()})"           # never write the person's name to the log
    if mode == "delete":
        db.delete_candidate(candidate_id, db_path)
        db.log_admin_action(admin["name"], "Erased candidate data (deleted)", label, db_path)
        return "Candidate record and applications deleted."
    anon = CandidateProfile(skills=list(profile.skills), skill_categories=dict(profile.skill_categories),
                            total_experience_years=profile.total_experience_years, source_file=None,
                            warnings=["Anonymised on request."])
    anon.compute_completeness()
    with db.connection(db_path) as conn:
        conn.execute("UPDATE candidates SET name=NULL, email=NULL, phone=NULL, source_file=NULL, external_id=NULL, "
                     "external_hash=NULL, profile_json=?, review_note=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                     (anon.to_json(), "Anonymised on request", candidate_id))
    db.log_admin_action(admin["name"], "Erased candidate data (anonymised)", label, db_path)
    return "Personal details removed; anonymous skills data kept for reporting."
