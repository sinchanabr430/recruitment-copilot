"""Contact details: name, email, phone, LinkedIn, GitHub."""
from __future__ import annotations

import re
from typing import Dict, List, Optional

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
PHONE_PATTERNS = [
    re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)"),                       # India
    re.compile(r"(?<!\d)\+?\d{1,3}[\s\-.]?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}(?!\d)"),  # intl
]
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/in/[\w\-%]+/?", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/(?!features|about|login)[\w\-]+", re.I)

_NOT_NAMES = {"resume", "curriculum", "vitae", "cv", "contact", "summary", "objective", "profile",
              "education", "skills", "experience", "projects", "engineer", "developer", "student",
              "intern", "analyst", "scientist", "manager", "designer", "fresher", "email", "phone"}


def extract_email(text: str) -> Optional[str]:
    m = EMAIL_RE.search(text)
    return m.group(0).lower().rstrip(".") if m else None


def extract_phone(text: str) -> Optional[str]:
    for pattern in PHONE_PATTERNS:
        for m in pattern.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if 10 <= len(digits) <= 13:
                return m.group(0).strip()
    return None


def _first(regex: re.Pattern, text: str) -> Optional[str]:
    m = regex.search(text)
    if not m:
        return None
    url = m.group(0).rstrip("/")
    return url if url.lower().startswith("http") else "https://" + url


def extract_name(header_lines: List[str]) -> Optional[str]:
    candidates = [ln.strip(" -|•,") for ln in header_lines[:10] if ln.strip()]
    for strict in (True, False):
        for line in candidates:
            if "@" in line or re.search(r"\d|http|www\.", line, re.I):
                continue
            words = line.split()
            if any(w.lower().strip(".,") in _NOT_NAMES for w in words):
                continue
            if not all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", w) for w in words):
                continue
            if (2 <= len(words) <= 4) if strict else (len(words) == 1 and len(line) > 2):
                return line.title() if line.isupper() else line
    return _spacy_name(" ".join(candidates[:5]))


def _spacy_name(text: str) -> Optional[str]:
    """Optional fallback: use spaCy NER if it is installed."""
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        for ent in nlp(text).ents:
            if ent.label_ == "PERSON":
                return ent.text.strip()
    except Exception:
        pass
    return None


def extract_contact(text: str, header: str = "", links: Optional[List[str]] = None) -> Dict[str, Optional[str]]:
    """Contact fields from the header block first, then the whole text, then PDF/DOCX hyperlinks."""
    link_text = "\n".join(links or [])
    search_space = [header, text, link_text]
    pick = lambda fn: next((v for v in (fn(s) for s in search_space if s) if v), None)  # noqa: E731
    header_lines = header.splitlines() if header else text.splitlines()
    return {
        "name": extract_name(header_lines),
        "email": pick(extract_email),
        "phone": pick(extract_phone),
        "linkedin": pick(lambda s: _first(LINKEDIN_RE, s)),
        "github": pick(lambda s: _first(GITHUB_RE, s)),
    }
