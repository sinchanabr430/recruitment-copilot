"""Measure candidate-matching accuracy (Milestone 2).

    python scripts/evaluate_matching.py            # use the stored test set
    python scripts/evaluate_matching.py --regen    # regenerate the 42 test resumes first
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.evaluation import dataset, matching_eval  # noqa: E402


def main() -> int:
    if "--regen" in sys.argv or not (dataset.EVAL_DIR / "labels.json").exists():
        print("Generating evaluation resumes ...", dataset.generate())
    res = matching_eval.run()
    matching_eval.save(res)
    print(f"\n{res['candidates']} resumes x {res['jobs']} jobs = {res['pairs']} pairs, suitable if score >= {res['threshold']:.0f}\n")
    print(f"{'Metric':<22}{'Hybrid':>10}{'Rules only':>12}")
    for key, label in [("accuracy", "Accuracy"), ("precision", "Precision"), ("recall", "Recall"), ("f1", "F1"),
                       ("top1_accuracy", "Top-1 role accuracy"), ("precision_at_k", "Precision@k")]:
        print(f"{label:<22}{res['hybrid'][key]:>10.1%}{res['rule'][key]:>12.1%}")
    h = res["hybrid"]
    print(f"\nConfusion (hybrid): TP={h['tp']} FP={h['fp']} FN={h['fn']} TN={h['tn']}")
    ok = h["accuracy"] >= 0.85
    print(f"\nRequirement >= 85% matching accuracy: {'MET' if ok else 'NOT MET'} ({h['accuracy']:.1%})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())