"""Certifications / courses."""
from __future__ import annotations

import re
from typing import List

from src.parsing.common import strip_bullet


def parse_certifications(section_text: str) -> List[str]:
    certs: List[str] = []
    for raw in section_text.splitlines():
        line = strip_bullet(raw)
        if len(line) < 4 or re.fullmatch(r"[\d\s\-–—/]+", line):
            continue
        if certs and line[0].islower():          # wrapped line
            certs[-1] += " " + line
        else:
            certs.append(line)
    return certs[:25]
