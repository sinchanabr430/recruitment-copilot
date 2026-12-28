"""Skill-gap reports for every candidate (Milestone 2: 100 % coverage)."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from typing import List, Tuple

from src.matching.engine import MatchResult, match_candidate_to_job
from src.matching.learning import LearningPlan, build_learning_plan
from src.matching.report import skill_gap_report_md
from src.models.job import Job
from src.models.profile import CandidateProfile


@dataclass
class GapReport:
    candidate_id: int
    name: str
    match: MatchResult
    plan: LearningPlan
    markdown: str

    @property
    def gap_count(self) -> int:
        return len(self.match.missing_required) + len(self.match.missing_preferred)


@dataclass
class BatchResult:
    reports: List[GapReport]
    total_candidates: int

    @property
    def coverage(self) -> float:
        """Share of candidates that received a report (always 1.0 unless generation failed)."""
        return len(self.reports) / self.total_candidates if self.total_candidates else 1.0


def generate_gap_reports(job: Job, candidates: List[Tuple[int, CandidateProfile]]) -> BatchResult:
    reports = []
    for cid, profile in candidates:
        match = match_candidate_to_job(profile, job)
        plan = build_learning_plan(match)
        reports.append(GapReport(cid, profile.name or f"Candidate {cid}", match, plan,
                                 skill_gap_report_md(profile.name, job, match, plan)))
    reports.sort(key=lambda r: -r.match.score)
    return BatchResult(reports, len(candidates))


def summary_csv(result: BatchResult) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Candidate", "Score", "Match", "Missing required", "Missing preferred", "Learning hours", "Weeks"])
    for r in result.reports:
        w.writerow([r.name, f"{r.match.score:.0f}", r.match.label, "; ".join(r.match.missing_required),
                    "; ".join(r.match.missing_preferred), r.plan.total_hours, r.plan.weeks])
    return buf.getvalue()


def reports_zip(job: Job, result: BatchResult) -> bytes:
    """ZIP with one Markdown report per candidate plus a summary CSV."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for r in result.reports:
            safe = re.sub(r"[^A-Za-z0-9_-]+", "_", r.name).strip("_") or "candidate"
            z.writestr(f"gap_report_{r.candidate_id}_{safe}.md", r.markdown)
        z.writestr("summary.csv", summary_csv(result))
    return buf.getvalue()