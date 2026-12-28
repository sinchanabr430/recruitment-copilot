"""Measure candidate-matching accuracy on the labelled evaluation set (Milestone 2 target: >= 85 %)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from src.evaluation.dataset import EVAL_DIR
from src.matching.engine import match_candidate_to_job
from src.matching.semantic import rank_semantic
from src.models.job import Job
from src.pipeline import parse_resume

THRESHOLD = 65.0        # the app's own "Good match" boundary; fixed before measuring, not tuned


def _metrics(tp, fp, fn, tn) -> Dict[str, float]:
    total = tp + fp + fn + tn
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {"accuracy": (tp + tn) / total, "precision": prec, "recall": rec,
            "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0}


def run(eval_dir: Path = EVAL_DIR, threshold: float = THRESHOLD) -> dict:
    labels = json.loads((eval_dir / "labels.json").read_text(encoding="utf-8"))
    jobs = [Job(**j) for j in json.loads((eval_dir / "jobs.json").read_text(encoding="utf-8"))]
    profiles = [(i, parse_resume(eval_dir / "resumes" / lab["file"])) for i, lab in enumerate(labels)]
    truth = {i: set(lab["suitable_for"]) for i, lab in enumerate(labels)}

    scores = {"rule": {}, "hybrid": {}}              # (candidate, job title) -> score
    for job in jobs:
        for r in rank_semantic(job, profiles):
            scores["rule"][(r.candidate_id, job.title)] = r.match.rule.score
            scores["hybrid"][(r.candidate_id, job.title)] = r.match.hiring_score

    out = {"candidates": len(labels), "jobs": len(jobs), "pairs": len(labels) * len(jobs), "threshold": threshold}
    for mode, sc in scores.items():
        tp = fp = fn = tn = 0
        for (cid, title), s in sc.items():
            predicted, actual = s >= threshold, title in truth[cid]
            tp += predicted and actual; fp += predicted and not actual
            fn += (not predicted) and actual; tn += (not predicted) and not actual
        res = _metrics(tp, fp, fn, tn)
        res.update(tp=tp, fp=fp, fn=fn, tn=tn)
        # top-1: a strong candidate's best-scoring job is one of the jobs they are suitable for
        strong = [i for i, lab in enumerate(labels) if lab["kind"] == "strong"]
        hits = sum(max(jobs, key=lambda j: sc[(i, j.title)]).title in truth[i] for i in strong)
        res["top1_accuracy"] = hits / len(strong)
        # precision@k: for each job, how many of its top-k candidates are truly suitable (k = suitable count)
        pk = []
        for job in jobs:
            suitable = [i for i in truth if job.title in truth[i]]
            top = sorted(truth, key=lambda i: -sc[(i, job.title)])[:len(suitable)]
            pk.append(sum(i in suitable for i in top) / len(suitable))
        res["precision_at_k"] = sum(pk) / len(pk)
        sweep = {}
        for t in (50, 55, 60, 65, 70, 75):
            ok = sum((s >= t) == (title in truth[cid]) for (cid, title), s in sc.items())
            sweep[str(t)] = ok / len(sc)
        res["threshold_sweep"] = sweep
        out[mode] = res
    return out


def save(results: dict, path: Path = EVAL_DIR / "results.json") -> None:
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")


def load(path: Path = EVAL_DIR / "results.json"):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None