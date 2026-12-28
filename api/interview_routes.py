"""Milestone 3 endpoints: interview questions, simulation, report and ATS integration.
Included by api/main.py."""
from fastapi import APIRouter, HTTPException

from src.api import interview_service as svc
from src.ats.base import ATSError

router = APIRouter(tags=["interview & ATS"])


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except LookupError as exc:
        raise HTTPException(404, str(exc))
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'\""))
    except ATSError as exc:
        raise HTTPException(502, str(exc))


@router.get("/generate-questions", summary="Role-specific interview questions")
def generate(role: str, level: str = "medium", count: int = 15, category: str = "All"):
    return _call(svc.questions_payload, role, level, count, category)


@router.post("/start-interview", summary="Start an interview simulation")
def start(role: str, candidate_name: str = "Candidate", level: str = "medium", count: int = 8):
    return _call(svc.start_payload, role, candidate_name, level, count)


@router.post("/submit-answer", summary="Submit one answer and get the score and the next question")
def submit_answer(session_id: str, answer: str):
    return _call(svc.answer_payload, session_id, answer)


@router.post("/final-report", summary="Interview report with overall score and recommendation")
def final_report(session_id: str):
    return _call(svc.report_payload, session_id)


@router.get("/ats/providers", summary="Available ATS connectors and whether they are configured")
def ats_providers():
    return svc.ats_providers_payload()


@router.post("/ats/sync", summary="Load candidates from an ATS")
def ats_sync(provider: str = "demo"):
    return _call(svc.ats_sync_payload, provider)


@router.get("/ats/candidates", summary="Candidates loaded from the ATS")
def ats_candidates(provider: str = ""):
    return svc.ats_candidates_payload(provider or None)


@router.post("/ats/update-status", summary="Push an interview result to the ATS")
def ats_update(provider: str, ats_candidate_id: int, score: float):
    return _call(svc.ats_update_payload, provider, ats_candidate_id, score)
