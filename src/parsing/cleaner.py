"""Text normalisation applied to raw extracted text."""
from __future__ import annotations

import re
import unicodedata

_BULLET_CHARS = "•●▪■◦○➢➤►✓✔·"
_BULLET_LINE = re.compile(rf"^\s*[{re.escape(_BULLET_CHARS)}*]\s*")


def clean_text(text: str) -> str:
    """Normalise unicode, bullets, whitespace and blank lines."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # PDFs with unmapped glyphs: "(cid:127)" is almost always a bullet, other cids are noise
    text = re.sub(r"\(cid:(?:127|183|8226|9679|61623)\)", "•", text)
    text = re.sub(r"\(cid:\d+\)", "", text)
    text = re.sub(r"[\uf000-\uf8ff]", "•", text)                 # private-use bullet glyphs
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff\u00ad]", "", text)   # zero-width / soft hyphen
    text = text.replace("\xa0", " ")
    text = re.sub(r"[^\S\n]+", " ", text)                          # collapse spaces/tabs
    text = re.sub(r"[^\x09\x0A\x20-\x7E\u00A0-\uFFFF]", "", text)  # control chars
    lines = [_BULLET_LINE.sub("- ", ln.strip()) if _BULLET_LINE.match(ln) else ln.strip()
             for ln in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
