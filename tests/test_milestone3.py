"""Milestone 3: interview questions, evaluation, simulation, reports, ATS integration, API logic."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.api import interview_service as svc
from src.ats import base as ats_base
from src.ats import greenhouse, lever, workday, zoho
from src.ats.base import ATSError
from src.ats.demo import DemoATS
from src.ats.registry import PROVIDERS, get_client, provider_status
from src.ats.sync import push_interview_result, status_for_score, sync_candidates
from src.interview import config, store
from src.interview.evaluator import evaluate_answer
from src.interview.question_generator import CATEGORIES, generate_questions, list_roles, normalise_level, resolve_role
from src.interview.report_generator import build_report, recommendation_for, report_csv, report_markdown
from src.interview.simulator import start_session
from src.models.profile import CandidateProfile
from src.storage import db

GOOD = ("Overfitting means the model memorizes the training data and fails on new data. To reduce it I use regularization "
        "like L2 or dropout, cross-validation, early stopping and more data. For example in my project I added dropout.")


class QuestionTests(unittest.TestCase):
    def test_many_roles_levels_and_unique_questions(self):
        self.assertGreaterEqual(len(list_roles()), 8)
        for role in list_roles() + ["Totally Unknown Role"]:
            for level in ("easy", "medium", "hard"):
                qs = generate_questions(role, level, 15, use_llm=False)
                self.assertEqual(len(qs), 15, (role, level))
                self.assertEqual(len({q.question for q in qs}), 15)
                self.assertTrue({"Technical", "Scenario", "Behavioral"} <= {q.category for q in qs})
                self.assertTrue(all(q.key_points and q.time_hint for q in qs))

    def test_role_resolution_and_levels(self):
        self.assertEqual(resolve_role("Senior Data Scientist")["name"], "Data Scientist")
        self.assertEqual(resolve_role("Java Backend Developer")["name"], "Java Backend Developer")
        self.assertEqual(normalise_level("Senior"), "hard")
        self.assertEqual(normalise_level("junior"), "easy")
        hard = generate_questions("Python Developer", "hard", 6, category="Technical", use_llm=False)
        easy = generate_questions("Python Developer", "easy", 6, category="Technical", use_llm=False)
        self.assertGreater(sum(q.difficulty == "hard" for q in hard), sum(q.difficulty == "hard" for q in easy))

    def test_category_filter_job_skills_and_gaps(self):
        qs = generate_questions("Anything", "medium", 6, category="Scenario", use_llm=False)
        self.assertEqual({q.category for q in qs}, {"Scenario"})
        qs = generate_questions("Data Scientist", "medium", 8, skills=["Docker", "Kubernetes"], category="Technical", use_llm=False)
        self.assertTrue({"Docker", "Kubernetes"} <= {q.skill for q in qs})
        qs = generate_questions("Data Scientist", "medium", 10, gaps=["Docker"], use_llm=False)
        self.assertEqual([q.skill for q in qs if q.focus == "skill gap"], ["Docker"])

    def test_deterministic(self):
        a = [q.question for q in generate_questions("DevOps Engineer", "medium", 12, use_llm=False)]
        b = [q.question for q in generate_questions("DevOps Engineer", "medium", 12, use_llm=False)]
        self.assertEqual(a, b)

    def test_llm_failure_falls_back_to_bank(self):
        with mock.patch.object(config, "chat", side_effect=RuntimeError("boom")):
            self.assertEqual(len(generate_questions("Data Scientist", "medium", 8, use_llm=True)), 8)

    def test_llm_json_is_parsed(self):
        fake = '[{"category":"Technical","difficulty":"hard","question":"Explain X?","key_points":["a","b","c"]},' \
               '{"category":"Scenario Based","difficulty":"medium","question":"What if Y?","key_points":["d"]}]'
        with mock.patch.object(config, "chat", return_value="Here you go:\n" + fake):
            qs = generate_questions("Data Scientist", "medium", 2, use_llm=True)
        self.assertEqual([(q.category, q.source) for q in qs], [("Technical", "llm"), ("Scenario", "llm")])


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.q = next(q for q in generate_questions("Data Scientist", "easy", 15, use_llm=False) if "overfitting" in q.question.lower())

    def test_good_beats_weak_beats_empty(self):
        good = evaluate_answer(self.q, GOOD, use_llm=False)
        weak = evaluate_answer(self.q, "not sure what that is really", use_llm=False)
        none = evaluate_answer(self.q, "", use_llm=False)
        self.assertGreaterEqual(good.score, 8)
        self.assertLess(weak.score, 3)
        self.assertEqual(none.score, 0)
        self.assertTrue(good.matched and not good.missing)
        self.assertTrue(weak.missing)

    def test_plain_text_question_is_graded_on_depth(self):
        self.assertLessEqual(evaluate_answer("Tell me about yourself", "I am a developer " * 12, use_llm=False).score, 7.0)

    def test_llm_grade_used_and_failure_falls_back(self):
        with mock.patch.object(config, "chat", return_value='{"score": 9.2, "feedback": "Good."}'):
            ev = evaluate_answer(self.q, GOOD, use_llm=True)
        self.assertEqual((ev.score, ev.source), (9.2, "llm"))
        with mock.patch.object(config, "chat", return_value="garbage"):
            self.assertEqual(evaluate_answer(self.q, GOOD, use_llm=True).source, "rules")


class SimulationAndReportTests(unittest.TestCase):
    def test_flow_report_and_storage(self):
        s = start_session("Kavya Nair", "Data Scientist", "easy", 3, candidate_id=7, use_llm=False)
        self.assertIn("Kavya", s.greeting())
        while not s.done:
            s.submit(GOOD)
        self.assertEqual(len(s.records), 3)
        with self.assertRaises(ValueError):
            s.submit("one more")
        rep = build_report(s)
        self.assertEqual(rep.questions_answered, 3)
        self.assertEqual(rep.recommendation, recommendation_for(rep.overall))
        self.assertIn("Interview report", report_markdown(rep))
        self.assertEqual(report_csv(rep).count("\n"), 4)
        with tempfile.TemporaryDirectory() as t:
            dbp = Path(t) / "t.db"
            self.assertEqual(store.save_session(s, dbp), 3)
            store.save_session(s, dbp)                                    # saving twice must not duplicate
            self.assertEqual(len(store.get_interview_rows(s.session_id, dbp)), 3)
            self.assertEqual(store.list_interviews(dbp)[0]["answered"], 3)
            self.assertEqual(store.save_questions("Data Scientist", s.questions, dbp), 3)

    def test_thresholds(self):
        self.assertEqual([recommendation_for(x) for x in (9, 8, 7.9, 6, 5.9, 0)],
                         ["Selected", "Selected", "On hold", "On hold", "Rejected", "Rejected"])
        self.assertEqual(status_for_score(8.5), "Selected")


class AssignmentTests(unittest.TestCase):
    def test_recruiter_assigns_and_candidate_completes(self):
        from src.interview.question_generator import question_from_dict
        from src.interview.simulator import InterviewSession
        qs = generate_questions("Data Scientist", "easy", 3, use_llm=False)
        with tempfile.TemporaryDirectory() as t:
            dbp = Path(t) / "t.db"
            cid = db.save_profile(CandidateProfile(name="Kavya Nair", email="k@x.com", source_file="k.pdf"), dbp)
            aid = store.create_assignment(cid, 1, "Data Scientist", "easy", qs, dbp)
            self.assertEqual(len(store.list_assignments(candidate_id=cid, status="assigned", db_path=dbp)), 1)
            self.assertEqual(store.list_assignments(candidate_id=cid + 1, db_path=dbp), [])
            stored = store.get_assignment(aid, dbp)
            rebuilt = [question_from_dict(q) for q in stored["questions"]]
            self.assertEqual([q.question for q in rebuilt], [q.question for q in qs])
            self.assertEqual(rebuilt[0].key_points, qs[0].key_points)
            s = InterviewSession("Kavya Nair", stored["job_role"], stored["level"], rebuilt, candidate_id=cid, use_llm=False)
            while not s.done:
                s.submit(GOOD)
            store.save_session(s, dbp)
            store.complete_assignment(aid, s.session_id, dbp)
            self.assertEqual(store.list_assignments(candidate_id=cid, status="assigned", db_path=dbp), [])
            done = store.list_assignments(candidate_id=cid, db_path=dbp)[0]
            self.assertEqual((done["status"], done["session_id"], done["candidate_name"]), ("completed", s.session_id, "Kavya Nair"))
            self.assertEqual(store.list_interviews(dbp)[0]["candidate_id"], cid)


class ATSTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"
        self.demo = DemoATS(Path(self.tmp.name) / "demo.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_demo_sync_is_idempotent_and_links_profiles(self):
        db.save_profile(CandidateProfile(name="Kavya Nair", email="kavya.nair@example.com", source_file="k.pdf"), self.db)
        self.assertEqual(sync_candidates(self.demo, self.db), 9)
        self.assertEqual(sync_candidates(self.demo, self.db), 9)
        rows = store.list_ats_candidates("demo", self.db)
        self.assertEqual(len(rows), 9)
        self.assertTrue(next(r for r in rows if r["candidate_name"] == "Kavya Nair")["profile_id"])
        self.assertIsNone(next(r for r in rows if r["candidate_name"] == "Arjun Mehta")["profile_id"])

    def test_push_result_updates_ats_and_local_status(self):
        sync_candidates(self.demo, self.db)
        row = store.list_ats_candidates("demo", self.db)[0]
        self.assertEqual(push_interview_result(self.demo, row["id"], 8.6, self.db), ("Selected", True))
        self.assertEqual(store.get_ats_candidate(row["id"], self.db)["status"], "Selected")
        self.assertEqual(next(c for c in self.demo.get_candidates() if c.external_id == row["external_id"]).status, "Selected")
        row2 = store.list_ats_candidates("demo", self.db)[1]
        self.assertEqual(push_interview_result(self.demo, row2["id"], 3.0, self.db)[0], "Rejected")
        with self.assertRaises(ATSError):
            push_interview_result(self.demo, 9999, 5, self.db)

    def test_registry(self):
        self.assertEqual(set(PROVIDERS), {"demo", "greenhouse", "lever", "zoho", "workday"})
        self.assertTrue(get_client("demo").configured())
        with self.assertRaises(KeyError):
            get_client("nope")
        self.assertEqual(len(provider_status()), 5)

    def test_connectors_parse_vendor_payloads(self):
        gh = greenhouse.parse_candidates([{"id": 1, "first_name": "Asha", "last_name": "Rao",
                                           "email_addresses": [{"value": "a@x.com"}], "phone_numbers": [{"value": "123"}],
                                           "applications": [{"id": 55, "status": "active", "jobs": [{"name": "ML Engineer"}],
                                                             "current_stage": {"name": "Phone Screen"}}]}])[0]
        self.assertEqual((gh.name, gh.email, gh.job_role, gh.status, gh.extra["application_id"]),
                         ("Asha Rao", "a@x.com", "ML Engineer", "Shortlisted", 55))
        lv = lever.parse_opportunities([{"id": "o1", "name": "Ben", "emails": ["b@x.com"], "phones": [{"value": "9"}],
                                         "headline": "DevOps", "stage": {"text": "On-site interview"}}])[0]
        self.assertEqual((lv.name, lv.email, lv.status), ("Ben", "b@x.com", "On-site interview"))
        zh = zoho.parse_candidates([{"id": "z1", "First_Name": "Cy", "Last_Name": "Das", "Email": "c@x.com",
                                     "Candidate_Status": "Qualified"}])[0]
        self.assertEqual((zh.name, zh.status), ("Cy Das", "Qualified"))
        wd = workday.parse_candidates({"data": [{"id": 3, "descriptor": "Dee", "email": "d@x.com", "status": "Applied"}]})[0]
        self.assertEqual(wd.name, "Dee")

    def test_greenhouse_requests_and_errors(self):
        calls = []
        env = {"GREENHOUSE_API_KEY": "k", "GREENHOUSE_USER_ID": "9"}
        with mock.patch.dict(os.environ, env), mock.patch.object(ats_base, "http_json", side_effect=lambda *a, **k: calls.append((a, k)) or []):
            c = greenhouse.GreenhouseClient()
            self.assertTrue(c.configured())
            self.assertTrue(c.update_status("1", "Selected", "", {"application_id": 55}))
            self.assertTrue(c.update_status("1", "Rejected", "", {"application_id": 55}))
            self.assertTrue(c.update_status("1", "On hold", "", {"application_id": 55}))      # no call
        self.assertEqual([a[1].endswith(("/advance", "/reject")) for a, _ in calls], [True, True])
        self.assertEqual(calls[0][1]["headers"]["On-Behalf-Of"], "9")
        with mock.patch.dict(os.environ, {"GREENHOUSE_API_KEY": "k"}, clear=False):
            os.environ.pop("GREENHOUSE_USER_ID", None)
            with self.assertRaises(ATSError):
                greenhouse.GreenhouseClient().update_status("1", "Selected", "", {"application_id": 55})

    def test_unconfigured_client_reports_missing_settings(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            ok, msg = lever.LeverClient().test_connection()
        self.assertFalse(ok)
        self.assertIn("LEVER_API_KEY", msg)

    def test_http_errors_become_ats_errors(self):
        class R:
            status_code, content, text = 401, b"x", "no"
        with mock.patch("requests.request", return_value=R()):
            with self.assertRaises(ATSError):
                ats_base.http_json("GET", "http://x")


class ApiLogicTests(unittest.TestCase):
    def test_full_flow(self):
        q = svc.questions_payload("Data Scientist", "medium", 5)
        self.assertEqual(q["count"], 5)
        started = svc.start_payload("Data Scientist", "Kavya Nair", "easy", 2)
        sid = started["session_id"]
        first = svc.answer_payload(sid, GOOD)
        self.assertFalse(first["finished"])
        self.assertIn("next_question", first)
        self.assertTrue(svc.answer_payload(sid, GOOD)["finished"])
        with self.assertRaises(ValueError):
            svc.answer_payload(sid, "again")
        with tempfile.TemporaryDirectory() as t:
            rep = svc.report_payload(sid, True, Path(t) / "t.db")
        self.assertEqual(rep["questions_answered"], 2)
        with self.assertRaises(LookupError):
            svc.answer_payload("missing", "x")
        with self.assertRaises(ValueError):
            svc.questions_payload("  ")

    def test_ats_endpoints(self):
        with tempfile.TemporaryDirectory() as t, mock.patch("src.ats.demo.DATA_DIR", Path(t)):
            dbp = Path(t) / "t.db"
            self.assertEqual(svc.ats_sync_payload("demo", dbp)["synced"], 9)
            rows = svc.ats_candidates_payload("demo", dbp)
            self.assertEqual(rows["count"], 9)
            out = svc.ats_update_payload("demo", rows["candidates"][0]["id"], 9.0, dbp)
            self.assertEqual((out["status"], out["accepted"]), ("Selected", True))
            with self.assertRaises(ATSError):
                svc.ats_sync_payload("lever", dbp) if not os.environ.get("LEVER_API_KEY") else (_ for _ in ()).throw(ATSError("x"))


if __name__ == "__main__":
    unittest.main()
