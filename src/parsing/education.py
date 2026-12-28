"""Education entries: degree, institution, year, score."""
from __future__ import annotations

import re
from typing import List, Optional

from src.models.profile import Education
from src.parsing.common import RANGE_RE, YEAR_RE, strip_bullet

_DEGREE_ABBR = re.compile(
    r"(?<![A-Za-z])(?:B\.?\s?E\.?|B\.?\s?Tech\.?|B\.?\s?Sc\.?|B\.?\s?C\.?A\.?|B\.?\s?Com\.?|B\.?\s?B\.?A\.?|"
    r"M\.?\s?E\.?|M\.?\s?Tech\.?|M\.?\s?Sc\.?|M\.?\s?C\.?A\.?|M\.?\s?B\.?A\.?|M\.?\s?Com\.?|Ph\.?\s?D\.?)(?![A-Za-z])")
_DEGREE_WORDS = re.compile(
    r"\b(?:bachelor(?:'?s)?|master(?:'?s)?|diploma|doctorate|pre[\s\-]?university|puc|intermediate|"
    r"higher secondary|senior secondary|sslc|ssc|hsc|12th|10th|class\s?(?:x|xii|10|12))\b", re.I)
_INSTITUTION = re.compile(
    r"(?<!pre-)(?<!pre )\b(?:university|institute|institution|college|school|academy|polytechnic|vidyalaya|iit|nit|iiit|bits)\b", re.I)
_SCORE = re.compile(
    r"(?:(?:CGPA|GPA|Percentage|Percent|Marks|Aggregate)\s*[:\-]?\s*)?(?<![\d.])\d{1,3}(?:\.\d{1,2})?\s*"
    r"(?:/\s*10(?:\.0)?|%|CGPA|GPA)|(?:CGPA|GPA|Percentage|Aggregate)\s*[:\-]?\s*\d{1,3}(?:\.\d{1,2})?(?:\s*/\s*\d+)?",
    re.I)
_SEPARATORS = re.compile(r"\s*\|\s*|\s+[-–—]\s+")


def _has_degree(s: str) -> bool:
    return bool(_DEGREE_ABBR.search(s) or _DEGREE_WORDS.search(s))


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(" |-–—,;:")


def parse_education(section_text: str) -> List[Education]:
    entries: List[Education] = []
    cur = Education()

    def flush():
        nonlocal cur
        if cur.degree or cur.institution:
            entries.append(cur)
        cur = Education()

    for raw in section_text.splitlines():
        line = strip_bullet(raw)
        if not line:
            continue
        rng = RANGE_RE.search(line)
        year, rest = None, line
        if rng:
            year = " ".join(rng.group(0).split())
            rest = rest.replace(rng.group(0), " ")
        score = _SCORE.search(rest)
        if score:
            rest = rest.replace(score.group(0), " ")
        if not rng:
            y = YEAR_RE.search(rest)
            if y:
                year = y.group(0)
                rest = rest.replace(y.group(0), " ")

        degree = institution = None
        last_was_degree = False
        for seg in _SEPARATORS.split(rest):
            seg = _clean(seg)
            if not seg:
                continue
            if last_was_degree and degree and not _INSTITUTION.search(seg) and not _has_degree(seg):
                degree += " – " + seg            # e.g. "Bachelor of Engineering – AI & ML"
                last_was_degree = False
                continue
            last_was_degree = False
            if _INSTITUTION.search(seg) and _has_degree(seg) and "," in seg:     # "B.E, XYZ College"
                for part in [p.strip() for p in seg.split(",")]:
                    if _INSTITUTION.search(part) and not institution:
                        institution = _clean(part)
                    elif _has_degree(part) and not degree:
                        degree = _clean(part)
            elif _INSTITUTION.search(seg) and not institution:
                institution = seg
            elif _has_degree(seg) and not degree:
                degree = seg
                last_was_degree = True

        if (degree and cur.degree) or (institution and cur.institution):
            flush()
        cur.degree = cur.degree or degree
        cur.institution = cur.institution or institution
        cur.year = cur.year or year
        cur.score = cur.score or (_clean(score.group(0)) if score else None)
    flush()
    return entries
