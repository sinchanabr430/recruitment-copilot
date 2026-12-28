"""Administrator actions. Every change is validated here and written to the audit log,
so the Streamlit pages stay thin."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional

from src.storage import db


class AdminError(Exception):
    """Raised with a message that is safe to show to the administrator."""


def _label(user: dict) -> str:
    return f"{user['name']} <{user['email']}>"


def set_account_active(admin: dict, user_id: int, active: bool, db_path: Optional[Path] = None) -> None:
    target = db.get_user(user_id, db_path)
    if not target:
        raise AdminError("That account no longer exists.")
    if target["id"] == admin["id"]:
        raise AdminError("You cannot disable your own account.")
    if not active and target["role"] == "admin" and db.count_active_admins(db_path) <= 1:
        raise AdminError("At least one active administrator must remain.")
    db.set_user_active(user_id, active, db_path)
    db.log_admin_action(admin["name"], "Enabled account" if active else "Disabled account",
                        _label(target), db_path)


def delete_accounts(admin: dict, user_ids: Iterable[int], db_path: Optional[Path] = None) -> int:
    """Delete accounts and everything they own. Returns how many were removed."""
    ids = list(dict.fromkeys(user_ids))
    targets = [t for t in (db.get_user(i, db_path) for i in ids) if t]
    if any(t["id"] == admin["id"] for t in targets):
        raise AdminError("You cannot delete your own account.")
    removing_admins = sum(1 for t in targets if t["role"] == "admin" and t["active"])
    if removing_admins and db.count_active_admins(db_path) - removing_admins < 1:
        raise AdminError("At least one active administrator must remain.")
    for t in targets:
        db.delete_user(t["id"], db_path)
        db.log_admin_action(admin["name"], f"Deleted {t['role']} account", _label(t), db_path)
    return len(targets)


def delete_candidate_profiles(admin: dict, candidate_ids: Iterable[int], db_path: Optional[Path] = None) -> int:
    n = 0
    for cid in dict.fromkeys(candidate_ids):
        profile = db.get_profile(cid, db_path)
        if profile is None:
            continue
        db.delete_candidate(cid, db_path)
        db.log_admin_action(admin["name"], "Deleted candidate profile",
                            f"{profile.name or 'Unknown'} (#{cid})", db_path)
        n += 1
    return n


def delete_job_postings(admin: dict, job_ids: Iterable[int], db_path: Optional[Path] = None) -> int:
    n = 0
    for jid in dict.fromkeys(job_ids):
        job = db.get_job(jid, db_path)
        if job is None:
            continue
        db.delete_job(jid, db_path)
        db.log_admin_action(admin["name"], "Deleted job posting", f"{job.title} (#{jid})", db_path)
        n += 1
    return n


def set_job_open(admin: dict, job_ids: Iterable[int], is_open: bool, db_path: Optional[Path] = None) -> int:
    n = 0
    for jid in dict.fromkeys(job_ids):
        job = db.get_job(jid, db_path)
        if job is None:
            continue
        db.set_job_status(jid, "open" if is_open else "closed", db_path)
        db.log_admin_action(admin["name"], "Reopened job" if is_open else "Closed job",
                            f"{job.title} (#{jid})", db_path)
        n += 1
    return n
