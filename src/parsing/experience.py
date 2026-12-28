"""Work / internship experience entries."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from src.models.profile import Experience
from src.parsing.common import RANGE_RE, split_entries

_TITLE_RE = re.compile(
    r"\b(?:intern|internship|engineer|developer|analyst|manager|trainee|associate|scientist|consultant|"
    r"lead|officer|assistant|executive|designer|administrator|architect|tester|researcher|volunteer|"
    r"specialist|coordinator|programmer|fellow|apprentice|director|head)\b", re.I)
_SPLIT = re.compile(r"\s+at\s+|\s+@\s+|\s*\|\s*|\s+[-–—]\s+|\s*,\s*", re.I)


def _parse_header(lines: List[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    duration, parts = None, []
    for line in lines:
        m = RANGE_RE.search(line)
        if m and not duration:
            duration = " ".join(m.group(0).split())
            line = line[:m.start()] + " " + line[m.end():]
        line = line.strip(" |-–—,()[]:")
        if line:
            parts += [p.strip() for p in _SPLIT.split(line) if p and p.strip(" .")]
    if not parts:
        return None, None, duration
    title = next((p for p in parts if _TITLE_RE.search(p)), parts[0])
    company = next((p for p in parts if p != title), None)
    return title, company, duration


def parse_experience(section_text: str) -> List[Experience]:
    out: List[Experience] = []
    for entry in split_entries(section_text, max_header_lines=3, split_on_date=True):
        title, company, duration = _parse_header(entry["header"])
        if not (title or company):
            continue
        out.append(Experience(title=title, company=company, duration=duration,
                              description=[b for b in entry["body"] if b]))
    return out
