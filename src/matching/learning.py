"""Skill-gap analysis -> personalised learning path."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List

from src.config import DATA_DIR
from src.matching.engine import MatchResult
from src.parsing.skills import get_skill_extractor

DEFAULT_HOURS = 25
HOURS_PER_WEEK = 10


@lru_cache(maxsize=1)
def _resources() -> Dict[str, dict]:
    data = json.loads((DATA_DIR / "learning_resources.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


@dataclass
class LearningItem:
    skill: str
    priority: str                       # "Required" | "Preferred"
    hours: int
    steps: List[str]
    resources: List[Dict[str, str]]
    practice: str
    note: str = ""


@dataclass
class LearningPlan:
    items: List[LearningItem] = field(default_factory=list)
    total_hours: int = 0
    weeks: float = 0.0
    other_advice: List[str] = field(default_factory=list)


def _item(skill: str, priority: str, related_to: str = "") -> LearningItem:
    info = _resources().get(skill, {})
    hours = info.get("hours", DEFAULT_HOURS)
    practice = info.get("practice") or f"Build a small project that uses {skill} and publish it on GitHub"
    note = ""
    if related_to:
        hours = math.ceil(hours * 0.5)
        note = f"You already know {related_to}, so learning {skill} should be faster."
    steps = [f"Learn the fundamentals of {skill} using the resources below",
             "Practise with small exercises until you are comfortable",
             f"Apply it: {practice}",
             f"Add the project (with {skill} listed) to your resume and GitHub"]
    return LearningItem(skill, priority, hours, steps, info.get("resources", []), practice, note)


def build_learning_plan(match: MatchResult) -> LearningPlan:
    """Ordered plan: required gaps first, then preferred; foundations before advanced topics."""
    ex = get_skill_extractor()
    order = {c: i for i, c in enumerate(ex.category_order)}
    cat_rank = lambda s: order.get(ex.category_of.get(s, ""), 99)  # noqa: E731

    items: List[LearningItem] = []
    for priority, missing, related in (("Required", match.missing_required, match.related_required),
                                       ("Preferred", match.missing_preferred, match.related_preferred)):
        group = [_item(s, priority) for s in missing] + [_item(s, priority, via) for s, via in related]
        group.sort(key=lambda it: (cat_rank(it.skill), it.hours, it.skill.lower()))
        items += group

    plan = LearningPlan(items=items)
    plan.total_hours = sum(i.hours for i in items)
    plan.weeks = round(plan.total_hours / HOURS_PER_WEEK, 1)
    if match.experience_gap_years > 0:
        plan.other_advice.append(
            f"Experience: about {match.experience_gap_years:g} year(s) short of the requirement. "
            "Close the gap with internships, freelance work, open-source contributions or portfolio projects.")
    if match.education_gap:
        plan.other_advice.append(
            f"Education: the role asks for {match.required_education}; your profile shows {match.candidate_education}. "
            "Consider a recognised degree or certification programme, or highlight equivalent experience.")
    return plan
