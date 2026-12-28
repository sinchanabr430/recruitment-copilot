"""Job Description analysis: free text -> structured job requirements."""
from __future__ import annotations

import re
from typing import Optional, Set

from src.models.job import EDUCATION_RANK, JobRequirements
from src.parsing.skills import get_skill_extractor

_PREFERRED = re.compile(
    r"\b(?:preferred|nice[\s-]to[\s-]have|good[\s-]to[\s-]have|bonus|desirable|added advantage|"
    r"(?:is|are)?\s*a\s+plus)\b", re.I)
_HEADING = re.compile(
    r"\b(?:requirements?|required|must[\s-]have|qualifications?|responsibilities|key skills|skills|"
    r"what you(?:'|’)?ll (?:need|do)|about you|you have)\b", re.I)
_EXCEL_VERB = re.compile(r"\bexcel\s+(?:at|in)\b", re.I)          # "excel in teamwork" is not the tool

_NUM = r"(\d+(?:\.\d+)?)"
_EXP_PATTERNS = [
    re.compile(rf"(?:minimum|min\.?|at\s*least)\s*(?:of\s*)?{_NUM}\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(rf"{_NUM}\s*\+?\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(rf"{_NUM}\s*\+?\s*(?:years?|yrs?)(?:\s+of)?[^.\n]{{0,40}}?experience", re.I),
    re.compile(rf"experience[^.\n]{{0,25}}?{_NUM}\s*\+?\s*(?:years?|yrs?)", re.I),
]

_EDU_WORDS = [
    ("phd", re.compile(r"\b(?:ph\.?\s?d|doctorate|doctoral)\b", re.I)),
    ("master", re.compile(r"\b(?:master(?:'?s)?|post[\s-]?graduate)\b", re.I)),
    ("master", re.compile(r"(?<![A-Za-z])(?:M\.?\s?Tech|M\.?\s?Sc|MBA|MCA|M\.E)(?![A-Za-z])")),
    ("bachelor", re.compile(r"\b(?:bachelor(?:'?s)?|undergraduate|graduate|degree)\b", re.I)),
    ("bachelor", re.compile(r"(?<![A-Za-z])(?:B\.?\s?Tech|B\.?\s?Sc|BCA|BBA|B\.E|B\.Com)(?![A-Za-z])")),
    ("diploma", re.compile(r"\bdiploma\b", re.I)),
]


def extract_experience_years(text: str) -> float:
    for pattern in _EXP_PATTERNS:
        m = pattern.search(text)
        if m:
            return float(m.group(1))
    return 0.0                      # no requirement found (or fresher / entry-level)


def extract_education_level(text: str) -> str:
    """Lowest level mentioned outside 'preferred' lines (e.g. 'Bachelor's required, Master's preferred')."""
    levels = set()
    for line in text.splitlines():
        if _PREFERRED.search(line):
            continue
        for level, pattern in _EDU_WORDS:
            if pattern.search(line):
                levels.add(level)
    return min(levels, key=EDUCATION_RANK.get) if levels else ""


def analyze_job_description(text: str) -> JobRequirements:
    """Identify required / preferred skills, experience level and education from a JD."""
    extractor = get_skill_extractor()
    required: Set[str] = set()
    preferred: Set[str] = set()
    mode = "required"
    for raw in (text or "").splitlines():
        line = _EXCEL_VERB.sub(" ", raw.strip())
        if not line:
            continue
        skills = extractor.find(line, include_restricted=True)
        is_heading = (len(line) <= 60 and not line.startswith(("-", "•", "*"))
                      and (line.endswith(":") or len(line.split()) <= 4))
        if is_heading and not skills:
            if _PREFERRED.search(line):
                mode = "preferred"
            elif _HEADING.search(line):
                mode = "required"
            continue
        target = preferred if (_PREFERRED.search(line) or mode == "preferred") else required
        target |= skills
    preferred -= required                                   # required wins if listed in both
    category = extractor.category_of
    order = {c: i for i, c in enumerate(extractor.category_order)}
    key = lambda s: (order.get(category.get(s, ""), 99), s.lower())  # noqa: E731
    return JobRequirements(
        required_skills=sorted(required, key=key),
        preferred_skills=sorted(preferred, key=key),
        min_experience_years=extract_experience_years(text or ""),
        education_level=extract_education_level(text or ""),
    )
