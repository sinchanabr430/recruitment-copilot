"""Framework-independent logic behind the Milestone 3 endpoints (testable without a web server)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from src.ats.base import ATSError
from src.ats.registry import get_client, provider_status
from src.ats.sync import push_interview_result, sync_candidates
from src.interview import config, store
from src.interview.question_generator import generate_questions, resolve_role
from src.interview.report_generator import build_report, report_dict
from src.interview.simulator import SESSIONS, start_session


def questions_payload(role: str, level: str = "medium", count: int = 15, category: str = "All") -> dict:
    if not (role or "").strip():
        raise ValueError("role must not be empty")
    qs = generate_questions(role, level, count, category=category)
    return {"role": role, "matched_profile": resolve_role(role)["name"], "level": level, "mode": config.mode_label(),
            "count": len(qs), "questions": [q.to_dict() for q in qs]}


def start_payload(role: str, candidate_name: str = "Candidate", level: str = "medium", count: int = 8) -> dict:
    if not (role or "").strip():
        raise ValueError("role must not be empty")
    s = start_session(candidate_name, role, level, max(1, min(count, 30)))
    return {"session_id": s.session_id, "message": s.greeting(), "total_questions": len(s.questions),
            "question": s.current.to_dict()}


def _session(session_id: str):
    if session_id not in SESSIONS:
        raise LookupError("Unknown session_id. Start an interview first.")
    return SESSIONS[session_id]


def answer_payload(session_id: str, answer: str) -> dict:
    s = _session(session_id)
    if s.done:
        raise ValueError("This interview is finished. Call /final-report.")
    ev = s.submit(answer)
    out = {"evaluation": ev.to_dict(), "answered": s.index, "total_questions": len(s.questions), "finished": s.done,
           "message": s.transition(ev)}
    if not s.done:
        out["next_question"] = s.current.to_dict()
    return out


def report_payload(session_id: str, save: bool = True, db_path: Optional[Path] = None) -> dict:
    s = _session(session_id)
    if not s.records:
        raise ValueError("No answers submitted yet.")
    rep = build_report(s)
    if save:
        store.save_session(s, db_path)
    return report_dict(rep)


def ats_providers_payload() -> dict:
    return {"providers": provider_status()}


def ats_sync_payload(provider: str = "demo", db_path: Optional[Path] = None) -> dict:
    client = get_client(provider)
    if not client.configured():
        raise ATSError(f"{client.label} is not configured. Set: {', '.join(client.env_vars)}")
    n = sync_candidates(client, db_path)
    return {"provider": provider, "synced": n}


def ats_candidates_payload(provider: Optional[str] = None, db_path: Optional[Path] = None) -> dict:
    rows = store.list_ats_candidates(provider, db_path)
    return {"count": len(rows), "candidates": rows}


def ats_update_payload(provider: str, ats_candidate_id: int, score: float, db_path: Optional[Path] = None) -> dict:
    client = get_client(provider)
    status, ok = push_interview_result(client, ats_candidate_id, score, db_path)
    return {"provider": provider, "ats_candidate_id": ats_candidate_id, "score": score, "status": status, "accepted": ok}
