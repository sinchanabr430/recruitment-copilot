"""Structured candidate profile schema (the contract used by every milestone)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


@dataclass
class Education:
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None
    score: Optional[str] = None


@dataclass
class Experience:
    title: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    description: List[str] = field(default_factory=list)


@dataclass
class Project:
    name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = field(default_factory=list)


@dataclass
class CandidateProfile:
    # identity / contact
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    summary: Optional[str] = None
    # skills
    skills: List[str] = field(default_factory=list)
    skill_categories: Dict[str, List[str]] = field(default_factory=dict)
    additional_skills: List[str] = field(default_factory=list)
    # sections
    education: List[Education] = field(default_factory=list)
    experience: List[Experience] = field(default_factory=list)
    projects: List[Project] = field(default_factory=list)
    certifications: List[str] = field(default_factory=list)
    # derived / metadata
    total_experience_years: float = 0.0
    source_file: Optional[str] = None
    completeness: float = 0.0
    warnings: List[str] = field(default_factory=list)

    # ---------- serialization ----------
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "CandidateProfile":
        data = dict(data)
        data["education"] = [Education(**e) for e in data.get("education", [])]
        data["experience"] = [Experience(**e) for e in data.get("experience", [])]
        data["projects"] = [Project(**p) for p in data.get("projects", [])]
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})

    # ---------- quality score ----------
    def compute_completeness(self) -> float:
        """Fraction (0-1) of the key profile fields that were extracted."""
        checks = [
            bool(self.name),
            bool(self.email),
            bool(self.phone),
            bool(self.skills),
            bool(self.education),
            bool(self.experience or self.projects),
        ]
        self.completeness = round(sum(checks) / len(checks), 2)
        return self.completeness
