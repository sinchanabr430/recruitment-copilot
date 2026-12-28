"""Split resume text into logical sections using heading detection."""
from __future__ import annotations

import re
from typing import Dict, List

HEADING_ALIASES: Dict[str, List[str]] = {
    "summary": ["summary", "professional summary", "career summary", "objective", "career objective",
                "profile", "professional profile", "about me", "about"],
    "education": ["education", "academic details", "academic background", "educational qualification",
                  "educational qualifications", "academics", "qualification", "qualifications",
                  "education and qualifications"],
    "skills": ["skills", "technical skills", "key skills", "core skills", "core competencies",
               "skills and tools", "technical proficiency", "technologies", "skill set", "technical expertise"],
    "experience": ["experience", "work experience", "professional experience", "employment history",
                   "work history", "internship", "internships", "internship experience",
                   "industrial experience", "relevant experience", "employment"],
    "projects": ["projects", "academic projects", "personal projects", "key projects",
                 "project work", "major projects", "project experience"],
    "certifications": ["certifications", "certification", "certificates", "licenses and certifications",
                       "courses", "training", "courses and certifications", "online courses",
                       "training and certifications"],
    "other": ["achievements", "awards", "awards and achievements", "honors", "languages",
              "interests", "hobbies", "references", "declaration", "extracurricular activities",
              "extracurricular", "publications", "volunteering", "positions of responsibility"],
}

_LOOKUP = {alias: canon for canon, aliases in HEADING_ALIASES.items() for alias in aliases}


def _normalize(line: str) -> str:
    s = line.lower().replace("&", " and ")
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def heading_of(line: str):
    """Return the canonical section name if the line is a heading, else None."""
    line = line.strip()
    if not line or len(line) > 45 or line.startswith("- "):
        return None
    return _LOOKUP.get(_normalize(line))


def split_sections(text: str) -> Dict[str, str]:
    """Return {section_name: text}. Text before the first heading is 'header'."""
    sections: Dict[str, List[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        canon = heading_of(line)
        if canon:
            current = canon
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}
