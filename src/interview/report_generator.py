"""Interview report (Milestone 3): overall score, category scores, strengths, improvements, recommendation."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from typing import Dict, List

SELECT_AT = 8.0          # overall score (0-10) at or above this -> Selected
HOLD_AT = 6.0            # at or above this -> On hold, below -> Rejected


def recommendation_for(score: float) -> str:
    if score >= SELECT_AT:
        return "Selected"
    if score >= HOLD_AT:
        return "On hold"
    return "Rejected"


@dataclass
class Report:
    candidate_name: str
    role: str
    level: str
    overall: float                                   # 0 - 10
    recommendation: str
    category_scores: Dict[str, float] = field(default_factory=dict)
    strengths: List[str] = field(default_factory=list)
    improvements: List[str] = field(default_factory=list)
    rows: List[dict] = field(default_factory=list)
    questions_answered: int = 0

    @property
    def percentage(self) -> float:
        return round(self.overall * 10, 1)


def build_report(session) -> Report:
    rows = []
    for i, r in enumerate(session.records, 1):
        rows.append({"no": i, "category": r.question.category, "difficulty": r.question.difficulty,
                     "question": r.question.question, "answer": r.answer, "score": r.evaluation.score,
                     "feedback": r.evaluation.feedback, "missing": r.evaluation.missing, "skill": r.question.skill})
    if not rows:
        return Report(session.candidate_name, session.role, session.level, 0.0, "Rejected")
    overall = round(sum(r["score"] for r in rows) / len(rows), 1)
    cats: Dict[str, List[float]] = {}
    for r in rows:
        cats.setdefault(r["category"], []).append(r["score"])
    category_scores = {c: round(sum(v) / len(v), 1) for c, v in cats.items()}
    strengths = [f"{r['question']} ({r['score']}/10)" for r in sorted(rows, key=lambda x: -x["score"])
                 if r["score"] >= 7.5][:3]
    weak = sorted([r for r in rows if r["score"] < 6], key=lambda x: x["score"])[:3]
    improvements = []
    for r in weak:
        hint = f" Missing: {', '.join(r['missing'])}." if r["missing"] else ""
        improvements.append(f"{r['question']} ({r['score']}/10).{hint}")
    return Report(session.candidate_name, session.role, session.level, overall, recommendation_for(overall),
                  category_scores, strengths, improvements, rows, len(rows))


def report_markdown(rep: Report) -> str:
    lines = [f"# Interview report: {rep.candidate_name}", "",
             f"- **Role:** {rep.role} ({rep.level})", f"- **Overall score:** {rep.overall}/10 ({rep.percentage}%)",
             f"- **Recommendation:** {rep.recommendation}", f"- **Questions answered:** {rep.questions_answered}", "",
             "## Scores by category"]
    lines += [f"- {c}: {s}/10" for c, s in rep.category_scores.items()] or ["- n/a"]
    lines += ["", "## Strengths"] + ([f"- {s}" for s in rep.strengths] or ["- No answer scored 7.5 or higher."])
    lines += ["", "## Areas to improve"] + ([f"- {s}" for s in rep.improvements] or ["- No answer scored below 6."])
    lines += ["", "## Question by question"]
    for r in rep.rows:
        lines += [f"### {r['no']}. {r['question']}", f"*{r['category']} · {r['difficulty']} · {r['score']}/10*", "",
                  f"**Answer:** {r['answer'] or '(no answer)'}", "", f"**Feedback:** {r['feedback']}", ""]
    return "\n".join(lines)


def report_csv(rep: Report) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["No", "Category", "Difficulty", "Question", "Answer", "Score", "Feedback"])
    for r in rep.rows:
        w.writerow([r["no"], r["category"], r["difficulty"], r["question"], r["answer"], r["score"], r["feedback"]])
    return buf.getvalue()


def report_dict(rep: Report) -> dict:
    return {"candidate": rep.candidate_name, "role": rep.role, "level": rep.level, "overall_score": rep.overall,
            "percentage": rep.percentage, "recommendation": rep.recommendation, "category_scores": rep.category_scores,
            "strengths": rep.strengths, "improvements": rep.improvements, "questions_answered": rep.questions_answered,
            "details": rep.rows}
