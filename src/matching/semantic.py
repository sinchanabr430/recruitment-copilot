"""Semantic candidate-job matching (Milestone 2): embeddings + the rule-based engine -> hybrid hiring score."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np

from src.embeddings.generator import cosine, embed_texts, get_embedder
from src.matching.engine import MatchResult, _label, match_candidate_to_job
from src.models.job import Job
from src.models.profile import CandidateProfile

RULE_WEIGHT = 0.75          # explainable criteria: skills, experience, education, evidence
SEMANTIC_WEIGHT = 0.25      # how close the whole profile is to the whole job text


def profile_text(p: CandidateProfile) -> str:
    parts = [p.summary or "", "Skills: " + ", ".join([*p.skills, *p.additional_skills])]
    for e in p.experience:
        parts += [e.title or "", " ".join(e.description)]
    for pr in p.projects:
        parts += [pr.name or "", pr.description or "", ", ".join(pr.technologies)]
    parts += p.certifications
    return "\n".join(x for x in parts if x)


def job_text(j: Job) -> str:
    return "\n".join(x for x in [
        f"{j.title}. {j.title}.", "Required skills: " + ", ".join(j.required_skills),
        "Required skills: " + ", ".join(j.required_skills),          # repeated: required skills count double
        ("Preferred skills: " + ", ".join(j.preferred_skills)) if j.preferred_skills else "",
        j.description or ""] if x)


@dataclass
class SemanticMatch:
    rule: MatchResult
    similarity: float          # raw cosine, 0..1
    semantic_score: float      # similarity rescaled to 0..100
    hiring_score: float        # hybrid 0..100
    label: str
    recommendation: str


def semantic_score_from_cosine(cos: float) -> float:
    return round(100 * min(1.0, cos / get_embedder().scale), 1)


def hybrid(rule: MatchResult, cos: float) -> SemanticMatch:
    sem = semantic_score_from_cosine(cos)
    score = round(RULE_WEIGHT * rule.score + SEMANTIC_WEIGHT * sem, 1)
    label, rec = _label(score)
    return SemanticMatch(rule, round(cos, 4), sem, score, label, rec)


def semantic_match(profile: CandidateProfile, job: Job) -> SemanticMatch:
    vecs = embed_texts([profile_text(profile), job_text(job)])
    return hybrid(match_candidate_to_job(profile, job), cosine(vecs[0], vecs[1]))


@dataclass
class SemanticRanked:
    candidate_id: int
    profile: CandidateProfile
    match: SemanticMatch


def rank_semantic(job: Job, candidates: List[Tuple[int, CandidateProfile]]) -> List[SemanticRanked]:
    """Rank candidates by hybrid hiring score (job embedded once, all candidates in one batch)."""
    if not candidates:
        return []
    vecs = embed_texts([job_text(job)] + [profile_text(p) for _, p in candidates])
    out = [SemanticRanked(cid, p, hybrid(match_candidate_to_job(p, job), cosine(vecs[0], vecs[i + 1])))
           for i, (cid, p) in enumerate(candidates)]
    out.sort(key=lambda r: (-r.match.hiring_score, -r.match.rule.score, (r.profile.name or "").lower()))
    return out


def rank_jobs_semantic(profile: CandidateProfile, jobs: List[Job]) -> List[Tuple[Job, SemanticMatch]]:
    if not jobs:
        return []
    vecs = embed_texts([profile_text(profile)] + [job_text(j) for j in jobs])
    out = [(j, hybrid(match_candidate_to_job(profile, j), cosine(vecs[0], vecs[i + 1]))) for i, j in enumerate(jobs)]
    out.sort(key=lambda x: (-x[1].hiring_score, x[0].title.lower()))
    return out