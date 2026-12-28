"""Taxonomy-based skill extraction with alias normalisation."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from src.config import SKILLS_TAXONOMY_PATH
from src.parsing.common import strip_bullet

_LABEL_RE = re.compile(r"^[A-Za-z &/+]{2,30}:\s*")


def _norm(text: str, case_sensitive: bool) -> str:
    text = re.sub(r"[\s\-]+", " ", text.strip())
    return text if case_sensitive else text.lower()


class _Matcher:
    """One compiled regex over many aliases."""

    def __init__(self, alias_map: Dict[str, str], case_sensitive: bool):
        self.map, self.cs = alias_map, case_sensitive
        self.regex = None
        if alias_map:
            parts = sorted(alias_map, key=len, reverse=True)
            alt = "|".join(re.escape(p).replace(r"\ ", r"[\s\-]+") for p in parts)
            flags = 0 if case_sensitive else re.IGNORECASE
            self.regex = re.compile(rf"(?<![A-Za-z0-9+#])(?:{alt})(?![A-Za-z0-9+#])", flags)

    def find(self, text: str) -> Set[str]:
        if not self.regex or not text:
            return set()
        found = set()
        for m in self.regex.finditer(text):
            canon = self.map.get(_norm(m.group(0), self.cs))
            if canon:
                found.add(canon)
        return found


class SkillExtractor:
    def __init__(self, taxonomy_path: Optional[Path] = None):
        data = json.loads(Path(taxonomy_path or SKILLS_TAXONOMY_PATH).read_text(encoding="utf-8"))
        restricted_names = set(data.get("_section_only", []))
        self.category_of: Dict[str, str] = {}
        self.category_order: List[str] = []
        maps = {k: {} for k in ("gen_ci", "gen_cs", "res_ci", "res_cs")}
        for category, skills in data.items():
            if category.startswith("_"):
                continue
            self.category_order.append(category)
            for canonical, aliases in skills.items():
                self.category_of[canonical] = category
                restricted = canonical in restricted_names or category == "soft_skills"
                cs = len(canonical) <= 2                   # 'C', 'R', 'Go' are case-sensitive
                key = ("res_" if restricted else "gen_") + ("cs" if cs else "ci")
                for alias in {canonical, *aliases}:
                    maps[key][_norm(alias, cs)] = canonical
        self.general = [_Matcher(maps["gen_ci"], False), _Matcher(maps["gen_cs"], True)]
        self.restricted = [_Matcher(maps["res_ci"], False), _Matcher(maps["res_cs"], True)]
        self._known_lower = {k.lower() for m in maps.values() for k in m}

    # -------------------------------------------------------------- API
    def find(self, text: str, include_restricted: bool = False) -> Set[str]:
        found: Set[str] = set()
        for m in self.general + (self.restricted if include_restricted else []):
            found |= m.find(text)
        return found

    def extract(self, full_text: str, skills_section: str = "") -> Tuple[List[str], Dict[str, List[str]], List[str]]:
        """Return (skills, skills_by_category, additional_skills)."""
        found = self.find(full_text)
        found |= self.find(skills_section, include_restricted=True)
        order = {c: i for i, c in enumerate(self.category_order)}
        skills = sorted(found, key=lambda s: (order[self.category_of[s]], s.lower()))
        by_cat: Dict[str, List[str]] = {}
        for s in skills:
            by_cat.setdefault(self.category_of[s], []).append(s)
        return skills, by_cat, self._additional(skills_section)

    def _additional(self, skills_text: str) -> List[str]:
        """Items listed in the SKILLS section that are not in the taxonomy."""
        out: List[str] = []
        for line in skills_text.splitlines():
            line = _LABEL_RE.sub("", strip_bullet(line))
            for tok in re.split(r"[,;|•]", line):
                tok = tok.strip(" .-:()")
                if (2 <= len(tok) <= 30 and len(tok.split()) <= 3 and re.search(r"[A-Za-z]", tok)
                        and _norm(tok, False) not in self._known_lower
                        and not self.find(tok, include_restricted=True)
                        and tok not in out):
                    out.append(tok)
        return out[:30]


@lru_cache(maxsize=1)
def get_skill_extractor() -> SkillExtractor:
    return SkillExtractor()
