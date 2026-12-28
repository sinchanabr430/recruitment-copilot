"""Sync engine: pulls jobs, candidates and applications from the ATS into the local database.

* Idempotent  - records are keyed by (source, external_id); re-running never duplicates anything.
* Change-aware - a content hash skips rows that did not change.
* Safe        - one run at a time, every run is logged (``ats_sync_runs``), errors never leak secrets,
                people who were erased locally are never re-imported (``erased_external_ids``).
* Moderated   - imported candidates enter the review queue unless ``ATS_AUTO_APPROVE_IMPORTS`` is on.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from src import config
from src.ats.base import ATSError, ATSProvider, ExternalCandidate, ExternalJob
from src.jobs.analyzer import analyze_job_description
from src.models.profile import CandidateProfile
from src.parsing.skills import get_skill_extractor
from src.storage import db

logger = logging.getLogger("ats.sync")
STALE_RUN_MINUTES = 30


@dataclass
class SyncSummary:
    jobs_created: int = 0
    jobs_updated: int = 0
    jobs_unchanged: int = 0
    candidates_created: int = 0
    candidates_updated: int = 0
    candidates_unchanged: int = 0
    candidates_skipped_erased: int = 0
    applications_created: int = 0
    applications_updated: int = 0
    applications_skipped: int = 0
    incremental: bool = False
    warnings: List[str] = field(default_factory=list)

    @property
    def total_changes(self) -> int:
        return (self.jobs_created + self.jobs_updated + self.candidates_created + self.candidates_updated
                + self.applications_created + self.applications_updated)


def _hash(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


# ------------------------------------------------------------------ run bookkeeping
def last_runs(limit: int = 10, db_path: Optional[Path] = None) -> List[Dict]:
    db.init_db(db_path)
    with db.connection(db_path) as conn:
        rows = conn.execute("SELECT id, provider, trigger, started_at, finished_at, status, summary, error "
                            "FROM ats_sync_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def last_success(provider: str, db_path: Optional[Path] = None) -> Optional[Dict]:
    with db.connection(db_path) as conn:
        row = conn.execute("SELECT id, started_at, finished_at FROM ats_sync_runs WHERE provider=? AND status='success' "
                           "ORDER BY id DESC LIMIT 1", (provider,)).fetchone()
    return dict(row) if row else None


def _start_run(provider: str, trigger: str, db_path: Optional[Path]) -> int:
    with db.connection(db_path) as conn:
        conn.execute("UPDATE ats_sync_runs SET status='failed', error='Timed out (stale run)', "
                     "finished_at=CURRENT_TIMESTAMP WHERE status='running' "
                     "AND started_at < datetime('now', ?)", (f"-{STALE_RUN_MINUTES} minutes",))
        if conn.execute("SELECT 1 FROM ats_sync_runs WHERE status='running'").fetchone():
            raise ATSError("A sync is already running. Please wait for it to finish.")
        return conn.execute("INSERT INTO ats_sync_runs (provider, trigger) VALUES (?, ?)", (provider, trigger)).lastrowid


def _finish_run(run_id: int, status: str, summary: Optional[SyncSummary], error: str, db_path: Optional[Path]) -> None:
    with db.connection(db_path) as conn:
        conn.execute("UPDATE ats_sync_runs SET status=?, summary=?, error=?, finished_at=CURRENT_TIMESTAMP WHERE id=?",
                     (status, json.dumps(asdict(summary)) if summary else None, error or None, run_id))


# ------------------------------------------------------------------ upserts
def _candidate_profile(c: ExternalCandidate, provider: str) -> CandidateProfile:
    skills, by_cat, extra = [], {}, []
    if c.tags:
        try:
            skills, by_cat, extra = get_skill_extractor().extract(" ".join(c.tags), "")
        except Exception:                                    # tags are optional enrichment, never fatal
            logger.debug("skill extraction from ATS tags failed", exc_info=True)
    p = CandidateProfile(name=c.full_name or None, email=c.email or None, phone=c.phone or None, skills=skills,
                         skill_categories=by_cat, additional_skills=extra, source_file=f"{provider}:{c.external_id}",
                         warnings=[f"Imported from {provider.title()} - no resume has been parsed yet."])
    p.compute_completeness()
    return p


def _upsert_candidate(conn, c: ExternalCandidate, provider: str, status: str, summary: SyncSummary) -> None:
    digest = _hash(c.full_name, c.email, c.phone, c.tags)
    row = conn.execute("SELECT id, external_hash, profile_json FROM candidates WHERE source=? AND external_id=?",
                       (provider, c.external_id)).fetchone()
    if row is None:
        p = _candidate_profile(c, provider)
        conn.execute("INSERT INTO candidates (name, email, phone, source_file, completeness, profile_json, source, "
                     "external_id, external_hash, review_status, reviewed_by, reviewed_at) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?, CASE WHEN ?='approved' THEN 'ATS sync' END, "
                     "CASE WHEN ?='approved' THEN CURRENT_TIMESTAMP END)",
                     (p.name, p.email, p.phone, p.source_file, p.completeness, p.to_json(), provider, c.external_id,
                      digest, status, status, status))
        summary.candidates_created += 1
    elif row["external_hash"] == digest:
        summary.candidates_unchanged += 1
    else:
        profile = CandidateProfile.from_dict(json.loads(row["profile_json"]))
        profile.name, profile.email, profile.phone = c.full_name or None, c.email or None, c.phone or None
        profile.compute_completeness()
        conn.execute("UPDATE candidates SET name=?, email=?, phone=?, completeness=?, profile_json=?, external_hash=?, "
                     "updated_at=CURRENT_TIMESTAMP WHERE id=?",
                     (profile.name, profile.email, profile.phone, profile.completeness, profile.to_json(), digest,
                      row["id"]))
        summary.candidates_updated += 1


def _upsert_job(conn, j: ExternalJob, provider: str, summary: SyncSummary) -> None:
    digest = _hash(j.title, j.status, j.location, j.company, j.description)
    row = conn.execute("SELECT id, external_hash FROM jobs WHERE source=? AND external_id=?",
                       (provider, j.external_id)).fetchone()
    if row and row["external_hash"] == digest:
        summary.jobs_unchanged += 1
        return
    req = analyze_job_description(f"{j.title}\n{j.description}")
    values = (j.title, j.company, j.location, j.description, json.dumps(req.required_skills),
              json.dumps(req.preferred_skills), req.min_experience_years, req.education_level, j.status, digest)
    if row:
        conn.execute("UPDATE jobs SET title=?, company=?, location=?, description=?, required_skills=?, "
                     "preferred_skills=?, min_experience_years=?, education_level=?, status=?, external_hash=? "
                     "WHERE id=?", (*values, row["id"]))
        summary.jobs_updated += 1
    else:
        conn.execute("INSERT INTO jobs (title, company, location, description, required_skills, preferred_skills, "
                     "min_experience_years, education_level, status, external_hash, source, external_id) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*values, provider, j.external_id))
        summary.jobs_created += 1


# ------------------------------------------------------------------ public entry point
def run_sync(provider: ATSProvider, *, trigger: str = "manual", full: bool = False,
             auto_approve: Optional[bool] = None, db_path: Optional[Path] = None) -> SyncSummary:
    """Run one sync. Raises ATSError (message safe to display) when it fails; the failure is logged either way."""
    db.init_db(db_path)
    approve = config.ATS_AUTO_APPROVE_IMPORTS if auto_approve is None else auto_approve
    status = "approved" if approve else "pending"
    summary = SyncSummary()
    run_id = _start_run(provider.name, trigger, db_path)
    try:
        since = None if full else (last_success(provider.name, db_path) or {}).get("started_at")
        if since:
            since = since.replace(" ", "T") + "Z"
            summary.incremental = True
        with db.connection(db_path) as conn:
            erased = {(r[0], r[1]) for r in conn.execute("SELECT source, external_id FROM erased_external_ids")}
            for job in provider.iter_jobs():
                _upsert_job(conn, job, provider.name, summary)
            for cand in provider.iter_candidates(updated_after=since):
                if (provider.name, cand.external_id) in erased:
                    summary.candidates_skipped_erased += 1
                    continue
                _upsert_candidate(conn, cand, provider.name, status, summary)
            jobs = {r["external_id"]: r["id"] for r in
                    conn.execute("SELECT id, external_id FROM jobs WHERE source=?", (provider.name,))}
            cands = {r["external_id"]: r["id"] for r in
                     conn.execute("SELECT id, external_id FROM candidates WHERE source=?", (provider.name,))}
            for app in provider.iter_applications():
                jid, cid = jobs.get(app.job_external_id), cands.get(app.candidate_external_id)
                if jid is None or cid is None:
                    summary.applications_skipped += 1
                    continue
                row = conn.execute("SELECT id, stage FROM applications WHERE source=? AND external_id=?",
                                   (provider.name, app.external_id)).fetchone()
                if row is None:
                    clash = conn.execute("SELECT 1 FROM applications WHERE job_id=? AND candidate_id=?", (jid, cid)).fetchone()
                    if clash:
                        summary.applications_skipped += 1
                        continue
                    conn.execute("INSERT INTO applications (job_id, candidate_id, applied_at, stage, source, external_id) "
                                 "VALUES (?,?,COALESCE(NULLIF(?, ''), CURRENT_TIMESTAMP),?,?,?)",
                                 (jid, cid, app.applied_at[:19].replace("T", " "), app.stage, provider.name, app.external_id))
                    summary.applications_created += 1
                elif row["stage"] != app.stage:
                    conn.execute("UPDATE applications SET stage=? WHERE id=?", (app.stage, row["id"]))
                    summary.applications_updated += 1
            if summary.applications_skipped:
                summary.warnings.append(f"{summary.applications_skipped} application(s) skipped (job or candidate "
                                        "not imported, jobless prospect, or already present locally).")
    except ATSError as exc:
        _finish_run(run_id, "failed", summary, str(exc), db_path)
        logger.error("ATS sync failed: %s", exc)
        raise
    except Exception as exc:                                  # never show internals / payloads to the UI
        _finish_run(run_id, "failed", summary, f"Unexpected error ({type(exc).__name__}). See server log.", db_path)
        logger.exception("ATS sync crashed")
        raise ATSError(f"Unexpected error during sync ({type(exc).__name__}). Details are in the server log.") from None
    _finish_run(run_id, "success", summary, "", db_path)
    db.log_admin_action(f"ATS sync ({trigger})", "ATS sync completed",
                        f"{provider.name}: {summary.total_changes} change(s)", db_path)
    return summary


# Legacy Milestone 3 compatibility functions
from src.ats.base import ATSClient
from src.interview import store
from src.interview.report_generator import recommendation_for
from typing import Tuple


def sync_candidates(client: ATSClient, db_path=None) -> int:
    return store.upsert_ats_candidates(
        client.get_candidates(), client.key, db_path
    )


def status_for_score(score_out_of_10: float) -> str:
    return recommendation_for(score_out_of_10)


def push_interview_result(
    client: ATSClient,
    ats_row_id: int,
    score_out_of_10: float,
    db_path=None
) -> Tuple[str, bool]:
    row = store.get_ats_candidate(ats_row_id, db_path)
    if row is None:
        from src.ats.base import ATSError
        raise ATSError("That candidate is not in the local ATS list. Sync first.")

    status = status_for_score(score_out_of_10)
    note = f"AI interview score {score_out_of_10:.1f}/10 -> {status}"
    ok = client.update_status(
        row["external_id"], status, note, row["extra"]
    )
    if ok:
        store.set_ats_status(ats_row_id, status, score_out_of_10, db_path)
    return status, ok
