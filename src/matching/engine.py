"""Candidate <-> job matching, hiring score and ranking (explainable, rule-based)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from src.models.job import EDUCATION_LABELS, EDUCATION_RANK, Job
from src.models.profile import CandidateProfile
from src.matching.relations import implied_by, related_to
from src.parsing.skills import get_skill_extractor

# Criteria weights (re-normalised over the criteria that apply to the job).
WEIGHTS: Dict[str, float] = {
    "required_skills": 0.50,
    "preferred_skills": 0.10,
    "experience": 0.15,
    "education": 0.10,
    "evidence": 0.15,
}
CRITERIA_LABELS = {
    "required_skills": "Required skills",
    "preferred_skills": "Preferred skills",
    "experience": "Experience",
    "education": "Education",
    "evidence": "Skills shown in projects / work",
}
RELATED_CREDIT = 0.5

_PHD = re.compile(r"Ph\.?\s?D|Doctorate", re.I)
_MASTER_CS = re.compile(r"(?<![A-Za-z])(?:M\.?\s?Tech|M\.?\s?Sc|M\.E|MBA|MCA|M\.?\s?Com)(?![A-Za-z])")
_BACHELOR_CS = re.compile(r"(?<![A-Za-z])(?:B\.?\s?E|B\.?\s?Tech|B\.?\s?Sc|BCA|B\.?\s?Com|BBA)(?![A-Za-z])")
_BACHELOR_WORD = re.compile(r"\bbachelor", re.I)
_MASTER_WORD = re.compile(r"\bmaster", re.I)
_DIPLOMA = re.compile(r"\bdiploma", re.I)


@dataclass
class Component:
    key: str
    score: float                 # 0..1
    weight: float
    applicable: bool
    detail: str

    @property
    def label(self) -> str:
        return CRITERIA_LABELS[self.key]


@dataclass
class MatchResult:
    score: float = 0.0           # 0..100
    label: str = ""
    recommendation: str = ""
    components: List[Component] = field(default_factory=list)
    matched_required: List[str] = field(default_factory=list)
    related_required: List[Tuple[str, str]] = field(default_factory=list)   # (required, candidate has)
    missing_required: List[str] = field(default_factory=list)
    matched_preferred: List[str] = field(default_factory=list)
    related_preferred: List[Tuple[str, str]] = field(default_factory=list)
    missing_preferred: List[str] = field(default_factory=list)
    candidate_years: float = 0.0
    required_years: float = 0.0
    candidate_education: str = ""
    required_education: str = ""
    education_gap: bool = False

    @property
    def required_total(self) -> int:
        return len(self.matched_required) + len(self.related_required) + len(self.missing_required)

    @property
    def experience_gap_years(self) -> float:
        return max(0.0, round(self.required_years - self.candidate_years, 1))


@dataclass
class RankedCandidate:
    candidate_id: int
    profile: CandidateProfile
    result: MatchResult


# --------------------------------------------------------------------- helpers
def education_rank(profile: CandidateProfile) -> Tuple[int, str]:
    """Highest education level found in the profile -> (rank, label)."""
    best = 0
    for e in profile.education:
        text = e.degree or ""
        if _PHD.search(text):
            best = max(best, 4)
        elif _MASTER_CS.search(text) or _MASTER_WORD.search(text):
            best = max(best, 3)
        elif _BACHELOR_CS.search(text) or _BACHELOR_WORD.search(text):
            best = max(best, 2)
        elif _DIPLOMA.search(text):
            best = max(best, 1)
    label = {v: EDUCATION_LABELS[k] for k, v in EDUCATION_RANK.items()}.get(best, "Not detected")
    return best, ("Not detected" if best == 0 else label)


def _candidate_skills(profile: CandidateProfile) -> Dict[str, str]:
    have = {s.lower(): s for s in profile.skills}
    for s in profile.additional_skills:                       # custom skills listed on the resume
        have.setdefault(s.lower(), s)
    return have


def _evidence_skills(profile: CandidateProfile) -> Set[str]:
    """Skills (lower-case) that appear in projects, work experience or certifications."""
    parts: List[str] = []
    found: Set[str] = set()
    for p in profile.projects:
        parts += [p.name or "", p.description or ""]
        found |= {t.lower() for t in p.technologies}
    for e in profile.experience:
        parts += [e.title or "", e.company or "", *e.description]
    parts += profile.certifications
    text = "\n".join(parts)
    found |= {s.lower() for s in get_skill_extractor().find(text)}
    found |= {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z+#.\-]{1,}", text)}   # custom skills
    return found


def _resolve(skill: str, have: Dict[str, str]):
    """-> ('matched'|'related'|'missing', candidate skill name or None)."""
    key = skill.lower()
    if key in have:
        return "matched", have[key]
    via = implied_by(skill, set(have))
    if via:
        return "matched", have[via]
    rel = related_to(skill, set(have))
    if rel:
        return "related", have[rel]
    return "missing", None


def _label(score: float) -> Tuple[str, str]:
    if score >= 80:
        return "Strong match", "Recommended for interview"
    if score >= 65:
        return "Good match", "Consider for interview – review the skill gaps"
    if score >= 50:
        return "Partial match", "Keep in talent pool – needs upskilling"
    return "Low match", "Not a fit for this role right now"


# ------------------------------------------------------------------ main logic
def match_candidate_to_job(profile: CandidateProfile, job: Job) -> MatchResult:
    have = _candidate_skills(profile)
    evidence = _evidence_skills(profile)
    r = MatchResult()

    def classify(skills: List[str]):
        matched, related, missing = [], [], []
        for s in skills:
            status, via = _resolve(s, have)
            if status == "matched":
                matched.append(s)
            elif status == "related":
                related.append((s, via))
            else:
                missing.append(s)
        return matched, related, missing

    r.matched_required, r.related_required, r.missing_required = classify(job.required_skills)
    r.matched_preferred, r.related_preferred, r.missing_preferred = classify(job.preferred_skills)
    comps: List[Component] = []

    # 1. required skills
    n = len(job.required_skills)
    if n:
        s = (len(r.matched_required) + RELATED_CREDIT * len(r.related_required)) / n
        detail = f"{len(r.matched_required)} of {n} matched"
        if r.related_required:
            detail += f", {len(r.related_required)} related"
        comps.append(Component("required_skills", s, WEIGHTS["required_skills"], True, detail))
    else:
        comps.append(Component("required_skills", 0, WEIGHTS["required_skills"], False, "No required skills set"))

    # 2. preferred skills
    n = len(job.preferred_skills)
    if n:
        s = (len(r.matched_preferred) + RELATED_CREDIT * len(r.related_preferred)) / n
        comps.append(Component("preferred_skills", s, WEIGHTS["preferred_skills"], True,
                               f"{len(r.matched_preferred)} of {n} matched"))
    else:
        comps.append(Component("preferred_skills", 0, WEIGHTS["preferred_skills"], False, "No preferred skills set"))

    # 3. experience
    r.candidate_years, r.required_years = profile.total_experience_years, job.min_experience_years
    if job.min_experience_years > 0:
        s = min(1.0, profile.total_experience_years / job.min_experience_years)
        comps.append(Component("experience", s, WEIGHTS["experience"], True,
                               f"{profile.total_experience_years:g} yrs vs {job.min_experience_years:g} required"))
    else:
        comps.append(Component("experience", 0, WEIGHTS["experience"], False, "No experience requirement"))

    # 4. education
    need = EDUCATION_RANK.get(job.education_level, 0)
    have_rank, r.candidate_education = education_rank(profile)
    r.required_education = EDUCATION_LABELS.get(job.education_level, "Not specified")
    if need:
        s = 1.0 if have_rank >= need else (have_rank / need if have_rank else 0.0)
        r.education_gap = have_rank < need
        comps.append(Component("education", s, WEIGHTS["education"], True,
                               f"{r.candidate_education} vs {r.required_education} required"))
    else:
        comps.append(Component("education", 0, WEIGHTS["education"], False, "No education requirement"))

    # 5. evidence in projects / experience
    if job.required_skills:
        shown = 0
        for s_name in r.matched_required:
            via = implied_by(s_name, set(have))
            if s_name.lower() in evidence or (via and via in evidence):
                shown += 1
        comps.append(Component("evidence", shown / len(job.required_skills), WEIGHTS["evidence"], True,
                               f"{shown} of {len(job.required_skills)} required skills used in projects/work"))
    else:
        comps.append(Component("evidence", 0, WEIGHTS["evidence"], False, "No required skills set"))

    used = [c for c in comps if c.applicable]
    total_w = sum(c.weight for c in used)
    r.score = round(100 * sum(c.weight * c.score for c in used) / total_w, 1) if total_w else 0.0
    r.components = comps
    r.label, r.recommendation = _label(r.score)
    return r


def rank_candidates(job: Job, candidates: List[Tuple[int, CandidateProfile]]) -> List[RankedCandidate]:
    ranked = [RankedCandidate(cid, p, match_candidate_to_job(p, job)) for cid, p in candidates]
    ranked.sort(key=lambda x: (-x.result.score, -len(x.result.matched_required),
                               -x.profile.total_experience_years, (x.profile.name or "").lower()))
    return ranked


def rank_jobs_for_candidate(profile: CandidateProfile, jobs: List[Job]) -> List[Tuple[Job, MatchResult]]:
    out = [(j, match_candidate_to_job(profile, j)) for j in jobs]
    out.sort(key=lambda x: (-x[1].score, x[0].title.lower()))
    return out
