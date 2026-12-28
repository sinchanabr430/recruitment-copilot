"""Project entries: name, description, technologies."""
from __future__ import annotations

import re
from typing import List

from src.models.profile import Project
from src.parsing.common import RANGE_RE, split_entries
from src.parsing.skills import get_skill_extractor

_TECH_LINE = re.compile(
    r"^(?:tech(?:nologies|nology)?(?:\s*stack)?|technologies used|tools(?:\s*(?:used|and technologies))?|"
    r"stack|built with)\s*[:\-–]\s*(.+)$", re.I)
_SPLIT = re.compile(r"\s*\|\s*|\s+[-–—]\s+")


def _tech_from_text(text: str, explicit: List[str]) -> List[str]:
    extractor = get_skill_extractor()
    techs: List[str] = []
    for token in explicit:
        token = token.strip(" .")
        if not token:
            continue
        found = sorted(extractor.find(token, include_restricted=True))
        for item in (found or ([token] if len(token) <= 30 else [])):
            if item not in techs:
                techs.append(item)
    for skill in sorted(extractor.find(text)):
        cat = extractor.category_of.get(skill)
        if cat != "soft_skills" and skill not in techs:
            techs.append(skill)
    return techs


def parse_projects(section_text: str) -> List[Project]:
    # tech lines are treated like bullets so they never start a new project
    lines = [("- " + ln.strip()) if _TECH_LINE.match(ln.strip()) else ln for ln in section_text.splitlines()]
    out: List[Project] = []
    for entry in split_entries("\n".join(lines), max_header_lines=1, split_on_date=False):
        if not entry["header"]:
            continue
        head = RANGE_RE.sub(" ", entry["header"][0])
        name, *rest = [p.strip(" -–—,:") for p in _SPLIT.split(head) if p.strip(" -–—,:")] or [None]
        if not name:
            continue
        explicit, description = [], []
        for item in entry["body"]:
            m = _TECH_LINE.match(item)
            if m:
                explicit += re.split(r"[,;|•]", m.group(1))
            else:
                description.append(item)
        for r in rest:
            explicit += re.split(r"[,;|•]", r)
        desc = " ".join(description).strip() or None
        techs = _tech_from_text(" ".join([name, desc or "", " ".join(explicit)]), explicit)
        out.append(Project(name=name, description=desc, technologies=techs))
    return out
