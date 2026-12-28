"""Framework-independent logic behind the REST endpoints (so it can be unit-tested without a web server)."""
from __future__ import annotations

import io
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

from src.embeddings.generator import get_embedder
from src.jobs.analyzer import analyze_job_description
from src.matching.batch import generate_gap_reports
from src.matching.learning import build_learning_plan
from src.matching.semantic import SemanticMatch, rank_semantic, semantic_match
from src.models.job import Job
from src.models.profile import CandidateProfile
from src.pipeline import parse_resume


def parse_upload(filename: str, data: bytes) -> CandidateProfile:
    """Raises ResumeParsingError for unsupported / unreadable files."""
    return parse_resume(io.BytesIO(data), filename=filename)


def job_from_text(description: str, title: str = "") -> Job:
    """Job description parser: free text -> structured job requirement profile."""
    req = analyze_job_description(description)
    return Job(title=title.strip() or "Job", description=description, required_skills=req.required_skills,
               preferred_skills=req.preferred_skills, min_experience_years=req.min_experience_years,
               education_level=req.education_level)


def match_dict(m: SemanticMatch) -> dict:
    r = m.rule
    return {
        "hiring_score": m.hiring_score, "label": m.label, "recommendation": m.recommendation,
        "rule_score": round(r.score, 1), "semantic_score": m.semantic_score, "cosine_similarity": m.similarity,
        "embedding_model": get_embedder().name,
        "components": [asdict(c) for c in r.components],
        "matched_required": r.matched_required, "related_required": [list(x) for x in r.related_required],
        "missing_required": r.missing_required, "matched_preferred": r.matched_preferred,
        "missing_preferred": r.missing_preferred,
    }


def plan_dict(match: SemanticMatch) -> dict:
    plan = build_learning_plan(match.rule)
    return {"total_hours": plan.total_hours, "weeks": plan.weeks, "other_advice": plan.other_advice,
            "items": [asdict(i) for i in plan.items]}


def match_one(profile: CandidateProfile, job: Job) -> dict:
    m = semantic_match(profile, job)
    return {"candidate": profile.name, "job": job.to_dict(), "match": match_dict(m), "learning_plan": plan_dict(m)}


def rank_many(profiles: List[Tuple[str, CandidateProfile]], job: Job) -> dict:
    ranked = rank_semantic(job, [(i, p) for i, (_, p) in enumerate(profiles)])
    return {"job": job.to_dict(), "ranking": [
        {"rank": n, "file": profiles[r.candidate_id][0], "candidate": r.profile.name, "email": r.profile.email,
         **{k: v for k, v in match_dict(r.match).items() if k in
            ("hiring_score", "label", "recommendation", "rule_score", "semantic_score", "missing_required")}}
        for n, r in enumerate(ranked, 1)]}


def gap_reports(profiles: List[Tuple[str, CandidateProfile]], job: Job) -> dict:
    """Skill-gap report for every candidate that was sent (coverage is reported explicitly)."""
    result = generate_gap_reports(job, [(i, p) for i, (_, p) in enumerate(profiles)])
    return {"job": job.to_dict(), "candidates": result.total_candidates, "reports": len(result.reports),
            "coverage_percent": round(100 * result.coverage, 1),
            "results": [{"file": profiles[r.candidate_id][0], "candidate": r.name, "score": round(r.match.score, 1),
                         "missing_required": r.match.missing_required, "missing_preferred": r.match.missing_preferred,
                         "learning_hours": r.plan.total_hours, "weeks": r.plan.weeks,
                         "learning_items": [asdict(i) for i in r.plan.items], "report_markdown": r.markdown}
                        for r in result.reports]}