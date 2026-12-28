"""Job posting and structured job-requirement schema."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional

EDUCATION_RANK = {"": 0, "diploma": 1, "bachelor": 2, "master": 3, "phd": 4}
EDUCATION_LABELS = {"": "Not specified", "diploma": "Diploma", "bachelor": "Bachelor's",
                    "master": "Master's", "phd": "PhD"}
LABEL_TO_EDUCATION = {v: k for k, v in EDUCATION_LABELS.items()}


def experience_level(min_years: float) -> str:
    if min_years < 1:
        return "Entry level / Fresher"
    if min_years < 3:
        return "Junior"
    if min_years < 6:
        return "Mid-level"
    return "Senior"


@dataclass
class JobRequirements:
    """Structured output of the job-description analysis."""
    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)
    min_experience_years: float = 0.0
    education_level: str = ""          # "", diploma, bachelor, master, phd

    @property
    def experience_level(self) -> str:
        return experience_level(self.min_experience_years)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["experience_level"] = self.experience_level
        return d


@dataclass
class Job:
    title: str
    company: str = ""
    location: str = ""
    description: str = ""
    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)
    min_experience_years: float = 0.0
    education_level: str = ""
    status: str = "open"               # open | closed
    id: Optional[int] = None
    recruiter_id: Optional[int] = None
    created_at: Optional[str] = None

    @property
    def experience_level(self) -> str:
        return experience_level(self.min_experience_years)

    def to_dict(self) -> dict:
        return asdict(self)
