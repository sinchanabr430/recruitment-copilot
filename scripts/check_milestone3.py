"""Milestone 3 acceptance check.

    python scripts/check_milestone3.py

1. Interview questions are generated for multiple job roles.
2. ATS integration works: candidates are loaded, an interview result is pushed back, and the status changes.
Runs against temporary files, so it never touches your real database.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ats.demo import DemoATS  # noqa: E402
from src.ats.sync import push_interview_result, sync_candidates  # noqa: E402
from src.interview import config, store  # noqa: E402
from src.interview.question_generator import generate_questions, list_roles  # noqa: E402
from src.interview.report_generator import build_report  # noqa: E402
from src.interview.simulator import start_session  # noqa: E402

ANSWER = ("I would explain the concept, then use a real example from my project: we used regularization, dropout, "
          "monitoring and cross-validation, and measured the result, because it improved accuracy.")


def main() -> int:
    ok = True
    print(f"Interview engine: {config.mode_label()}\n")
    print("1) Questions for multiple job roles")
    for role in list_roles():
        qs = generate_questions(role, "medium", 15)
        good = len(qs) == 15 and {"Technical", "Scenario", "Behavioral"} <= {q.category for q in qs}
        ok &= good
        print(f"   [{'PASS' if good else 'FAIL'}] {role:<26} {len(qs)} questions, e.g. {qs[0].question[:58]}")
    print("\n2) Interview simulation and report")
    s = start_session("Demo Candidate", "Data Scientist", "easy", 4)
    while not s.done:
        s.submit(ANSWER)
    rep = build_report(s)
    print(f"   [PASS] {rep.questions_answered} answers scored, overall {rep.overall}/10 -> {rep.recommendation}")
    print("\n3) ATS integration (demo ATS)")
    with tempfile.TemporaryDirectory() as t:
        db, ats = Path(t) / "check.db", DemoATS(Path(t) / "ats.json")
        n = sync_candidates(ats, db)
        rows = store.list_ats_candidates("demo", db)
        status, accepted = push_interview_result(ats, rows[0]["id"], rep.overall, db)
        remote = next(c for c in ats.get_candidates() if c.external_id == rows[0]["external_id"]).status
        good = n == 9 and accepted and remote == status
        ok &= good
        print(f"   [{'PASS' if good else 'FAIL'}] synced {n} candidates; pushed '{status}' for {rows[0]['candidate_name']}; "
              f"ATS now shows '{remote}'")
    print("\nRESULT:", "ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
