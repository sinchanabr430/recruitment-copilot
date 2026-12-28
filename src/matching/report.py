"""Downloadable reports: skill-gap report (Markdown) and ranking table (CSV)."""
from __future__ import annotations

import csv
import io
from typing import List, Set

from src.matching.engine import MatchResult, RankedCandidate
from src.matching.learning import HOURS_PER_WEEK, LearningPlan
from src.models.job import Job


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- None"


def skill_gap_report_md(candidate_name: str, job: Job, match: MatchResult, plan: LearningPlan) -> str:
    related = [f"{req} (you have {via})" for req, via in match.related_required + match.related_preferred]
    lines = [
        f"# Skill Gap Report – {candidate_name or 'Candidate'}",
        f"**Role:** {job.title}" + (f" at {job.company}" if job.company else ""),
        "",
        f"**Match score:** {match.score:.0f}/100 – {match.label}",
        f"**Recommendation:** {match.recommendation}",
        "",
        "## Score breakdown",
        "| Criterion | Score | Weight | Details |", "|---|---|---|---|",
    ]
    for c in match.components:
        score = f"{c.score:.0%}" if c.applicable else "n/a"
        weight = f"{c.weight:.0%}" if c.applicable else "–"
        lines.append(f"| {c.label} | {score} | {weight} | {c.detail} |")
    lines += [
        "", "## Skills",
        "**Required skills you have:**", _bullets(match.matched_required),
        "", "**Required skills missing:**", _bullets(match.missing_required),
        "", "**Preferred skills missing:**", _bullets(match.missing_preferred),
        "", "**Related skills (partial credit):**", _bullets(related),
        "", "## Experience and education",
        f"- Experience: {match.candidate_years:g} yrs (required: {match.required_years:g} yrs)",
        f"- Education: {match.candidate_education} (required: {match.required_education})",
        "", "## Recommended learning path",
    ]
    if not plan.items:
        lines.append("No skill gaps – you meet the listed skill requirements.")
    for n, it in enumerate(plan.items, 1):
        lines.append(f"### {n}. {it.skill} ({it.priority}) – about {it.hours} hours")
        if it.note:
            lines.append(f"_{it.note}_")
        lines += [f"- {s}" for s in it.steps]
        for r in it.resources:
            lines.append(f"- Resource: [{r['title']}]({r['url']})" if r.get("url") else f"- Resource: {r['title']}")
        lines.append("")
    if plan.items:
        lines.append(f"**Total estimate:** about {plan.total_hours} hours "
                     f"(~{plan.weeks:g} weeks at {HOURS_PER_WEEK} hours/week).")
    for advice in plan.other_advice:
        lines.append(f"- {advice}")
    return "\n".join(lines) + "\n"


def ranking_csv(ranked: List[RankedCandidate], applicant_ids: Set[int]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Rank", "Candidate", "Email", "Score", "Match", "Required matched", "Missing required",
                "Experience (yrs)", "Applied"])
    for i, rc in enumerate(ranked, 1):
        r = rc.result
        w.writerow([i, rc.profile.name or "", rc.profile.email or "", r.score, r.label,
                    f"{len(r.matched_required) + len(r.related_required)}/{r.required_total}",
                    "; ".join(r.missing_required), rc.profile.total_experience_years,
                    "Yes" if rc.candidate_id in applicant_ids else "No"])
    return buf.getvalue()
