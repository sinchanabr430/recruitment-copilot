"""Answer evaluation (Milestone 3, Part C): score 0-10 and feedback."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional

from src.interview import config
from src.interview.question_generator import Question

logger = logging.getLogger(__name__)

_EVIDENCE = re.compile(r"\b(for example|for instance|e\.g\.|such as|in my project|in my last|i used|i built|i worked|"
                       r"i implemented|we used|we built|because|therefore|as a result|which led)\b", re.I)
_NUMBER = re.compile(r"\d")


@dataclass
class Evaluation:
    score: float                          # 0 - 10
    coverage: float = 0.0                 # share of key points mentioned
    matched: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    feedback: str = ""
    source: str = "rules"                 # rules | llm

    def to_dict(self) -> dict:
        return {"score": self.score, "coverage": round(self.coverage, 2), "matched": self.matched,
                "missing": self.missing, "feedback": self.feedback, "source": self.source}


def _label(point: str) -> str:
    return point.split("|")[0].strip()


def _hit(point: str, text: str) -> bool:
    return any(alt.strip() and alt.strip() in text for alt in point.lower().split("|"))


def _rules(question: Question, answer: str) -> Evaluation:
    text = (answer or "").strip()
    words = len(text.split())
    if words < 3:
        return Evaluation(0.0, feedback="No answer was given. Try to answer in at least two or three sentences.")
    low = text.lower()
    kps = question.key_points
    matched = [_label(k) for k in kps if _hit(k, low)]
    missing = [_label(k) for k in kps if not _hit(k, low)]
    coverage = len(matched) / len(kps) if kps else 0.0
    target = 60 if question.category == "Behavioral" else 40
    depth = min(words / target, 1.0)
    evidence = 1.0 if (_EVIDENCE.search(text) or (_NUMBER.search(text) and words > 15)) else 0.0
    if kps:
        score = 10 * (0.70 * coverage + 0.20 * depth + 0.10 * evidence)
    else:
        score = min(7.0, 10 * (0.7 * depth + 0.3 * evidence))
    score = round(max(0.0, min(10.0, score)), 1)
    notes = []
    if kps:
        notes.append(f"You covered {len(matched)} of {len(kps)} expected points"
                     + (f" ({', '.join(matched)})." if matched else "."))
        if missing:
            notes.append("Consider also mentioning: " + ", ".join(missing) + ".")
    if depth < 0.5:
        notes.append("The answer is quite short; add more detail.")
    if not evidence:
        notes.append("A concrete example from your own work would make it stronger.")
    if score >= 8:
        notes.insert(0, "Strong answer.")
    return Evaluation(score, coverage, matched, missing, " ".join(notes))


_PROMPT = """You are grading an interview answer.
Question: {q}
Candidate answer: {a}
Expected points: {k}
Return ONLY JSON: {{"score": <number 0-10>, "feedback": "<2 sentences: what was good, what was missing>"}}"""


def evaluate_answer(question, answer: str, use_llm: Optional[bool] = None) -> Evaluation:
    """Grade one answer. `question` is a Question (or plain text, graded on depth only)."""
    if isinstance(question, str):
        question = Question("Q?", "Technical", "medium", question)
    base = _rules(question, answer)
    if use_llm is None:
        use_llm = config.llm_available()
    if use_llm and base.score > 0:
        try:
            raw = config.chat(_PROMPT.format(q=question.question, a=answer, k="; ".join(_label(k) for k in question.key_points)),
                              temperature=0.1)
            data = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            score = round(max(0.0, min(10.0, float(data["score"]))), 1)
            return Evaluation(score, base.coverage, base.matched, base.missing, str(data.get("feedback", "")).strip(), "llm")
        except Exception as exc:
            logger.warning("LLM grading failed (%s); using rule-based grading.", exc)
    return base
