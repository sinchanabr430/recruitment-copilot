"""Validation / construction of job postings from form input."""
from __future__ import annotations

from typing import Iterable, List

from src.models.job import LABEL_TO_EDUCATION, Job


def _unique(items: Iterable[str]) -> List[str]:
    seen, out = set(), []
    for item in items:
        item = (item or "").strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def build_job(title: str, company: str, location: str, description: str,
              required: Iterable[str], preferred: Iterable[str], min_experience: float,
              education_label: str, recruiter_id: int) -> Job:
    """Validate form values and return a Job. Raises ValueError with a user-friendly message."""
    title = (title or "").strip()
    if not title:
        raise ValueError("Please enter a job title.")
    required = _unique(required)
    if not required:
        raise ValueError("Select at least one required skill.")
    req_lower = {s.lower() for s in required}
    preferred = [s for s in _unique(preferred) if s.lower() not in req_lower]
    if min_experience is None or min_experience < 0:
        raise ValueError("Experience cannot be negative.")
    return Job(title=title, company=(company or "").strip(), location=(location or "").strip(),
               description=(description or "").strip(), required_skills=required, preferred_skills=preferred,
               min_experience_years=float(min_experience),
               education_level=LABEL_TO_EDUCATION.get(education_label, ""), recruiter_id=recruiter_id)
