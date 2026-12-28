"""Role-specific interview question generator (Milestone 3, Part A)."""
from __future__ import annotations

import json
import logging
import random
import re
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional

from src.interview import config
from src.interview.question_bank import (BEHAVIORAL_QUESTIONS, ROLE_PROFILES, SCENARIO_QUESTIONS, SKILL_QUESTIONS)

logger = logging.getLogger(__name__)

LEVELS = ["easy", "medium", "hard"]
CATEGORIES = ["Technical", "Scenario", "Behavioral"]
_LEVEL_ALIASES = {"junior": "easy", "beginner": "easy", "entry": "easy", "easy": "easy", "medium": "medium",
                  "mid": "medium", "intermediate": "medium", "senior": "hard", "hard": "hard", "expert": "hard",
                  "advanced": "hard"}
_TIME = {("Technical", "easy"): "2-3 min", ("Technical", "medium"): "3-5 min", ("Technical", "hard"): "5-7 min",
         ("Scenario", "easy"): "3-4 min", ("Scenario", "medium"): "4-6 min", ("Scenario", "hard"): "5-8 min",
         ("Behavioral", "easy"): "2-3 min", ("Behavioral", "medium"): "2-4 min", ("Behavioral", "hard"): "3-5 min"}


@dataclass
class Question:
    id: str
    category: str                    # Technical | Scenario | Behavioral
    difficulty: str                  # easy | medium | hard
    question: str
    key_points: List[str] = field(default_factory=list)
    skill: str = ""
    focus: str = ""                  # "skill gap" when the question targets a gap of the candidate
    source: str = "bank"             # bank | llm

    @property
    def time_hint(self) -> str:
        return _TIME.get((self.category, self.difficulty), "3-5 min")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["time_hint"] = self.time_hint
        return d


def question_from_dict(d: dict) -> Question:
    """Rebuild a Question from stored data (ignores unknown keys such as time_hint)."""
    fields = {k: d[k] for k in ("id", "category", "difficulty", "question", "key_points", "skill", "focus", "source") if k in d}
    return Question(**fields)


def normalise_level(level: str) -> str:
    return _LEVEL_ALIASES.get((level or "medium").strip().lower(), "medium")


def resolve_role(role: str) -> dict:
    """Best matching role profile for a free-text job title; falls back to a general software profile."""
    text = f" {(role or '').lower()} "
    for name, prof in ROLE_PROFILES.items():                       # exact name first
        if name.lower() == text.strip():
            return dict(prof, name=name)
    best, best_len = None, 0
    for name, prof in ROLE_PROFILES.items():
        for key in prof["keys"]:
            if key in text and len(key) > best_len:
                best, best_len = (name, prof), len(key)
    if best:
        return dict(best[1], name=best[0])
    return dict(skills=["Git", "SQL", "Python"], family="general", keys=[], name=role or "General")


def list_roles() -> List[str]:
    return list(ROLE_PROFILES)


def _closest(items, level: str):
    """Sort bank entries by distance of their difficulty from the requested level."""
    want = LEVELS.index(level)
    return sorted(items, key=lambda x: abs(LEVELS.index(x[0]) - want))


def _mix(count: int, category: str):
    if category in CATEGORIES:
        return {c: (count if c == category else 0) for c in CATEGORIES}
    tech = round(count * 0.6)
    scen = round(count * 0.25)
    return {"Technical": tech, "Scenario": scen, "Behavioral": max(0, count - tech - scen)}


def _offline(role: str, level: str, count: int, skills: Optional[Iterable[str]], gaps: Optional[Iterable[str]],
             category: str, seed) -> List[Question]:
    prof = resolve_role(role)
    rng = random.Random(seed if seed is not None else f"{prof['name']}|{level}")
    focus_skills = [s for s in (skills or []) if s in SKILL_QUESTIONS] or list(prof["skills"])
    mix = _mix(count, category)
    out: List[Question] = []
    used = set()

    def add(cat, diff, text, kps, skill="", focus=""):
        if text in used:
            return False
        used.add(text)
        out.append(Question("", cat, diff, text, list(kps), skill, focus))
        return True

    # technical: questions about the candidate's gaps first, then round-robin over the role's skills
    n_tech = mix["Technical"]
    for g in [g for g in (gaps or []) if g in SKILL_QUESTIONS][:3]:
        if sum(q.category == "Technical" for q in out) >= n_tech:
            break
        d, text, kps = _closest(SKILL_QUESTIONS[g], "easy" if level == "easy" else "medium")[0]
        add("Technical", d, text, kps, g, "skill gap")
    order = focus_skills + [s for s in SKILL_QUESTIONS if s not in focus_skills]
    pools = {s: _closest(SKILL_QUESTIONS[s], level) for s in order}
    progress = True
    while sum(q.category == "Technical" for q in out) < n_tech and progress:
        progress = False
        for s in order:
            if sum(q.category == "Technical" for q in out) >= n_tech:
                break
            while pools[s]:
                d, text, kps = pools[s].pop(0)
                if add("Technical", d, text, kps, s):
                    progress = True
                    break
    # scenario
    scen = _closest(SCENARIO_QUESTIONS.get(prof["family"], []) + SCENARIO_QUESTIONS["general"], level)
    for d, text, kps in scen:
        if sum(q.category == "Scenario" for q in out) >= mix["Scenario"]:
            break
        add("Scenario", d, text, kps)
    # behavioral
    for d, text, kps in _closest(BEHAVIORAL_QUESTIONS, level):
        if sum(q.category == "Behavioral" for q in out) >= mix["Behavioral"]:
            break
        add("Behavioral", d, text, kps)
    # top up when a pool ran short (for example an unknown role has only a few scenario questions)
    if len(out) < count:
        extra_scen = _closest([q for fam in SCENARIO_QUESTIONS.values() for q in fam], level)
        extra_tech = [(s, d, t, k) for s in order for d, t, k in _closest(SKILL_QUESTIONS[s], level)]
        extras = ([] if category in ("Scenario", "Behavioral") else [("Technical", d, t, k, s) for s, d, t, k in extra_tech])
        extras += [] if category == "Technical" else [("Scenario", d, t, k, "") for d, t, k in extra_scen]
        extras += [] if category == "Technical" else [("Behavioral", d, t, k, "") for d, t, k in _closest(BEHAVIORAL_QUESTIONS, level)]
        for cat, d, t, k, sk in extras:
            if len(out) >= count:
                break
            add(cat, d, t, k, sk)
    rank = {c: i for i, c in enumerate(CATEGORIES)}
    out.sort(key=lambda q: rank[q.category])
    for i, q in enumerate(out, 1):
        q.id = f"Q{i}"
    return out[:count]


_PROMPT = """Generate {count} interview questions for the role "{role}" at {level} difficulty.
{skills_line}Mix: about 60% Technical, 25% Scenario Based, 15% Behavioral.
Return ONLY a JSON array. Each item must be an object with:
"category" ("Technical", "Scenario" or "Behavioral"), "difficulty" ("easy", "medium" or "hard"),
"question" (string) and "key_points" (a list of 3 short phrases a strong answer should mention)."""


def _from_llm(role: str, level: str, count: int, skills, category: str) -> List[Question]:
    skills_line = f"Focus on these skills: {', '.join(skills)}.\n" if skills else ""
    if category in CATEGORIES:
        skills_line += f"All questions must be of category {category}.\n"
    raw = config.chat(_PROMPT.format(count=count, role=role, level=level, skills_line=skills_line))
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        raise ValueError("no JSON array in LLM answer")
    items = json.loads(match.group(0))
    out = []
    for i, it in enumerate(items[:count], 1):
        cat = str(it.get("category", "Technical")).strip().title()
        cat = {"Scenario Based": "Scenario", "Scenario-Based": "Scenario"}.get(cat, cat)
        if cat not in CATEGORIES or not str(it.get("question", "")).strip():
            continue
        out.append(Question(f"Q{i}", cat, normalise_level(str(it.get("difficulty", level))), str(it["question"]).strip(),
                            [str(k) for k in it.get("key_points", [])][:5], source="llm"))
    if not out:
        raise ValueError("LLM returned no usable questions")
    for i, q in enumerate(out, 1):
        q.id = f"Q{i}"
    return out


def generate_questions(role: str, level: str = "medium", count: int = 15, skills: Optional[Iterable[str]] = None,
                       gaps: Optional[Iterable[str]] = None, category: str = "All", use_llm: Optional[bool] = None,
                       seed=None) -> List[Question]:
    """Questions for a job role.

    role      job title ("Data Scientist", "Senior ML Engineer", ...)
    level     easy | medium | hard (junior/mid/senior also accepted)
    skills    skills to focus on (for example a posted job's required skills); default: the role's usual skills
    gaps      skills the candidate is missing; one question per gap is added first
    category  All | Technical | Scenario | Behavioral
    use_llm   None = use Azure OpenAI/OpenAI when configured, otherwise the built-in bank; the bank is also
              the fallback when the LLM call fails
    """
    level = normalise_level(level)
    count = max(1, min(int(count), 40))
    skills = list(skills or [])
    gaps = list(gaps or [])
    if use_llm is None:
        use_llm = config.llm_available()
    if use_llm:
        try:
            return _from_llm(role, level, count, skills or resolve_role(role)["skills"], category)
        except Exception as exc:
            logger.warning("LLM question generation failed (%s); using the built-in question bank.", exc)
    return _offline(role, level, count, skills, gaps, category, seed)
