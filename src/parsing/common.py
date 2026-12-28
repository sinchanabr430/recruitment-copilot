
"""Shared regexes and helpers used by the entity extractors."""
from __future__ import annotations

import re
from datetime import date
from typing import Dict, List, Optional, Tuple

MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)

DATE = rf"(?:(?:{MONTH}\.?,?\s*)?(?:19|20)\d{{2}}|\d{{1,2}}/(?:19|20)\d{{2}})"
END = rf"(?:{DATE}|Present|Current|Ongoing|Now|Till\s+date|Date)"

# Supports hyphen, en dash, em dash, and text separators.
RANGE_RE = re.compile(
    rf"({DATE})\s*(?:-|\u2013|\u2014|to|until)\s*({END})",
    re.IGNORECASE
)

YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")

_MONTHS = {
    m: i for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"], 1
    )
}

BULLET_RE = re.compile(r"^[-*\u2022]\s+")


def strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line).strip()


def parse_year_month(
    text: str,
    default_month: int = 1
) -> Optional[Tuple[int, int]]:

    y = YEAR_RE.search(text)
    if not y:
        return None

    year = int(y.group(0))
    m = re.search(MONTH, text, re.IGNORECASE)

    if m:
        month = _MONTHS[m.group(0)[:3].lower()]
    else:
        n = re.match(r"\s*(\d{1,2})/", text)
        month = (
            int(n.group(1))
            if n and 1 <= int(n.group(1)) <= 12
            else default_month
        )

    return year, month


def total_experience_years(
    durations: List[Optional[str]],
    today: Optional[date] = None
) -> float:
    """Total years covered by date ranges, merging overlapping periods."""

    today = today or date.today()
    now = today.year * 12 + today.month
    intervals = []

    for d in durations:
        m = RANGE_RE.search(d or "")
        if not m:
            continue

        start = parse_year_month(m.group(1), 1)
        end_txt = m.group(2)

        if re.match(
            r"(present|current|ongoing|now|till|date)",
            end_txt,
            re.IGNORECASE
        ):
            end = (today.year, today.month)
        else:
            end = parse_year_month(end_txt, 12)

        if not start or not end:
            continue

        s = start[0] * 12 + start[1]
        e = min(end[0] * 12 + end[1], now)

        if e >= s:
            intervals.append((s, e + 1))

    intervals.sort()
    merged: List[List[int]] = []

    for s, e in intervals:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    return round(
        sum(e - s for s, e in merged) / 12,
        1
    )


def classify_line(line: str) -> str:
    if BULLET_RE.match(line):
        return "bullet"

    if len(line) > 90 or (
        line.endswith(".") and len(line.split()) > 8
    ):
        return "para"

    return "header"


def split_entries(
    text: str,
    max_header_lines: int = 3,
    split_on_date: bool = True
) -> List[Dict[str, List[str]]]:
    """Split a section into entries with headers and body text."""

    entries: List[Dict[str, List[str]]] = []
    cur: Optional[Dict[str, List[str]]] = None

    def new(header: List[str]) -> Dict[str, List[str]]:
        entry = {"header": header, "body": []}
        entries.append(entry)
        return entry

    for raw in text.splitlines():
        line = raw.strip()

        if not line:
            continue

        if cur and cur["body"] and line[0].islower():
            cur["body"][-1] += " " + line
            continue

        kind = classify_line(line)

        if kind == "header":
            if cur is None or cur["body"]:
                cur = new([line])

            elif max_header_lines == 1 and len(cur["header"]) >= 1:
                cur["body"].append(line)

            elif len(cur["header"]) >= max_header_lines or (
                split_on_date and any(
                    RANGE_RE.search(h) for h in cur["header"]
                )
            ):
                cur = new([line])

            else:
                cur["header"].append(line)

        else:
            if cur is None:
                cur = new([])

            cur["body"].append(strip_bullet(line))

    return entries
