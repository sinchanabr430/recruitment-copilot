"""Measure parsing accuracy against ground-truth files.

Each resume `x.pdf` / `x.docx` in data/sample_resumes/ needs an `x.truth.json`.
Usage:  python scripts/evaluate.py [--folder data/sample_resumes] [--report docs/evaluation_results.md]
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pipeline import parse_resume  # noqa: E402


def digits(s):
    return re.sub(r"\D", "", s or "")


def prf(pred, truth):
    pred, truth = {s.lower() for s in pred}, {s.lower() for s in truth}
    tp = len(pred & truth)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(truth) if truth else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default=str(ROOT / "data" / "sample_resumes"))
    ap.add_argument("--report", default=str(ROOT / "docs" / "evaluation_results.md"))
    args = ap.parse_args()

    rows, totals = [], {k: [] for k in ("name", "email", "phone", "p", "r", "f", "edu", "exp", "proj", "cert")}
    for truth_file in sorted(Path(args.folder).glob("*.truth.json")):
        stem = truth_file.name.replace(".truth.json", "")
        resume = next((p for p in Path(args.folder).glob(stem + ".*") if p.suffix.lower() in {".pdf", ".docx"}), None)
        if not resume:
            continue
        truth = json.loads(truth_file.read_text(encoding="utf-8"))
        prof = parse_resume(resume)
        m = {
            "name": (prof.name or "").lower() == truth["name"].lower(),
            "email": (prof.email or "").lower() == truth["email"].lower(),
            "phone": digits(prof.phone) == digits(truth["phone"]),
            "edu": len(prof.education) == truth["n_education"],
            "exp": len(prof.experience) == truth["n_experience"],
            "proj": len(prof.projects) == truth["n_projects"],
            "cert": len(prof.certifications) == truth["n_certifications"],
        }
        p, r, f = prf(prof.skills, truth["skills"])
        missing = sorted(set(truth["skills"]) - set(prof.skills))
        extra = sorted(set(prof.skills) - set(truth["skills"]))
        for k, v in m.items():
            totals[k].append(v)
        totals["p"].append(p); totals["r"].append(r); totals["f"].append(f)
        rows.append((resume.name, m, p, r, f, missing, extra))

    if not rows:
        print("No ground-truth files found."); return 1

    ok = lambda b: "✓" if b else "✗"  # noqa: E731
    avg = lambda xs: sum(xs) / len(xs)  # noqa: E731
    lines = ["# Milestone 1 – Parsing Evaluation", "",
             "| Resume | Name | Email | Phone | Edu # | Exp # | Proj # | Cert # | Skill P | Skill R | Skill F1 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, m, p, r, f, missing, extra in rows:
        lines.append(f"| {name} | {ok(m['name'])} | {ok(m['email'])} | {ok(m['phone'])} | {ok(m['edu'])} | "
                     f"{ok(m['exp'])} | {ok(m['proj'])} | {ok(m['cert'])} | {p:.2f} | {r:.2f} | {f:.2f} |")
    lines.append(f"| **Average** | {avg(totals['name']):.0%} | {avg(totals['email']):.0%} | {avg(totals['phone']):.0%} | "
                 f"{avg(totals['edu']):.0%} | {avg(totals['exp']):.0%} | {avg(totals['proj']):.0%} | "
                 f"{avg(totals['cert']):.0%} | {avg(totals['p']):.2f} | {avg(totals['r']):.2f} | {avg(totals['f']):.2f} |")
    lines += ["", "## Skill differences (for improving the taxonomy)", ""]
    for name, _, _, _, _, missing, extra in rows:
        lines.append(f"- **{name}** – missing: {missing or 'none'}; extra: {extra or 'none'}")
    report = "\n".join(lines)
    print(report)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(report + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
