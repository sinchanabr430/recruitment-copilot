"""Tests for accounts, jobs, matching, skill-gap analysis and reports."""
import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.auth.service import AuthError, authenticate, register_user
from src.jobs.analyzer import analyze_job_description, extract_education_level, extract_experience_years
from src.jobs.service import build_job
from src.matching.engine import education_rank, match_candidate_to_job, rank_candidates, rank_jobs_for_candidate
from src.matching.learning import build_learning_plan
from src.matching.report import ranking_csv, skill_gap_report_md
from src.models.job import Job
from src.models.profile import CandidateProfile, Education, Experience, Project
from src.storage import db

JD = """Machine Learning Engineer
We need 2+ years of experience.
Requirements:
- Bachelor's degree in Computer Science
- Strong Python and SQL skills
- Experience with TensorFlow and Docker
- Good communication skills
Nice to have:
- Kubernetes
- Knowledge of NLP
"""


def make_profile(name="Test", skills=(), years=0.0, degree="B.E. in Computer Science",
                 projects=(), additional=()):
    return CandidateProfile(
        name=name, email=f"{name.lower()}@x.com", skills=list(skills), additional_skills=list(additional),
        education=[Education(degree=degree)] if degree else [], total_experience_years=years,
        experience=[], projects=[Project(name="P", technologies=list(t)) for t in projects])


def make_job(required, preferred=(), exp=0.0, edu="", title="Role"):
    return Job(title=title, required_skills=list(required), preferred_skills=list(preferred),
               min_experience_years=exp, education_level=edu)


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_register_and_login(self):
        u = register_user("Asha K", "Asha@Example.com", "password123", "candidate", self.db)
        self.assertEqual((u.email, u.role), ("asha@example.com", "candidate"))
        self.assertEqual(authenticate("ASHA@example.com", "password123", self.db).id, u.id)

    def test_password_is_not_stored_in_plain_text(self):
        register_user("A", "a@b.co", "password123", "recruiter", self.db)
        row = db.get_user_by_email("a@b.co", self.db)
        self.assertNotIn("password123", str(row))
        self.assertEqual(len(row["salt"]), 32)

    def test_errors(self):
        register_user("A", "a@b.co", "password123", "candidate", self.db)
        with self.assertRaises(AuthError):
            register_user("A", "a@b.co", "password123", "recruiter", self.db)       # duplicate
        with self.assertRaises(AuthError):
            authenticate("a@b.co", "wrong-password", self.db)
        with self.assertRaises(AuthError):
            authenticate("nobody@b.co", "password123", self.db)
        for args in (("", "x@y.co", "password123", "candidate"), ("A", "bad-email", "password123", "candidate"),
                     ("A", "x@y.co", "short", "candidate"), ("A", "x@y.co", "password123", "admin")):
            with self.assertRaises(AuthError):
                register_user(*args, db_path=self.db)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_old_database_is_upgraded(self):
        conn = sqlite3.connect(self.db)
        conn.execute("CREATE TABLE candidates (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT, "
                     "phone TEXT, source_file TEXT, completeness REAL, profile_json TEXT NOT NULL, "
                     "created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO candidates (name, profile_json) VALUES ('Old', ?)",
                     (make_profile("Old").to_json(),))
        conn.commit(); conn.close()
        db.init_db(self.db)
        self.assertEqual([p.name for _, _, p in db.list_profiles(self.db)], ["Old"])

    def test_one_profile_per_candidate_account(self):
        uid = register_user("A", "a@b.co", "password123", "candidate", self.db).id
        first = db.save_profile(make_profile("A", ["Python"]), self.db, user_id=uid)
        again = db.save_profile(make_profile("A", ["Python", "SQL"]), self.db, user_id=uid)
        self.assertEqual(first, again)
        cid, prof = db.get_candidate_by_user(uid, self.db)
        self.assertEqual(prof.skills, ["Python", "SQL"])

    def test_jobs_and_applications(self):
        job_id = db.create_job(make_job(["Python"], ["Docker"], 2, "bachelor", "Dev"), self.db)
        job = db.get_job(job_id, self.db)
        self.assertEqual((job.title, job.required_skills, job.preferred_skills, job.min_experience_years),
                         ("Dev", ["Python"], ["Docker"], 2.0))
        cid = db.save_profile(make_profile("A"), self.db)
        self.assertTrue(db.apply_to_job(job_id, cid, self.db))
        self.assertFalse(db.apply_to_job(job_id, cid, self.db))                    # no duplicate application
        self.assertEqual(db.list_applicant_ids(job_id, self.db), {cid})
        self.assertEqual(db.applied_job_ids(cid, self.db), {job_id})
        self.assertEqual(db.application_counts(self.db), {job_id: 1})
        db.set_job_status(job_id, "closed", self.db)
        self.assertEqual(db.list_jobs(status="open", db_path=self.db), [])
        db.delete_job(job_id, self.db)
        self.assertEqual(db.application_counts(self.db), {})


class JobAnalysisTests(unittest.TestCase):
    def test_sample_jd(self):
        req = analyze_job_description(JD)
        self.assertEqual(set(req.required_skills), {"Machine Learning", "Python", "SQL", "TensorFlow", "Docker", "Communication"})
        self.assertEqual(set(req.preferred_skills), {"Kubernetes", "Natural Language Processing"})
        self.assertEqual(req.min_experience_years, 2.0)
        self.assertEqual(req.education_level, "bachelor")
        self.assertEqual(req.experience_level, "Junior")

    def test_experience_patterns(self):
        self.assertEqual(extract_experience_years("Minimum 3 years of experience"), 3)
        self.assertEqual(extract_experience_years("3-5 years experience in Java"), 3)
        self.assertEqual(extract_experience_years("5+ years of relevant experience"), 5)
        self.assertEqual(extract_experience_years("Freshers can apply"), 0)

    def test_education_uses_lowest_required_level(self):
        self.assertEqual(extract_education_level("Bachelor's required\nMaster's preferred"), "bachelor")
        self.assertEqual(extract_education_level("PhD in Machine Learning"), "phd")
        self.assertEqual(extract_education_level("Diploma or Bachelor's degree"), "diploma")

    def test_excel_verb_is_not_the_tool(self):
        self.assertNotIn("Excel", analyze_job_description("You will excel in a fast-paced team").required_skills)
        self.assertIn("Excel", analyze_job_description("Proficient in Excel and Power BI").required_skills)

    def test_build_job_validation(self):
        with self.assertRaises(ValueError):
            build_job("", "", "", "", ["Python"], [], 0, "Not specified", 1)
        with self.assertRaises(ValueError):
            build_job("Dev", "", "", "", [], [], 0, "Not specified", 1)
        job = build_job("Dev", "Co", "", "", ["Python", "python"], ["Python", "Go"], 1, "Master's", 7)
        self.assertEqual((job.required_skills, job.preferred_skills, job.education_level, job.recruiter_id),
                         (["Python"], ["Go"], "master", 7))


class MatchingTests(unittest.TestCase):
    def test_more_matching_skills_score_higher(self):
        job = make_job(["Python", "SQL", "Docker"])
        strong = match_candidate_to_job(make_profile(skills=["Python", "SQL", "Docker"]), job)
        weak = match_candidate_to_job(make_profile(skills=["Python"]), job)
        none = match_candidate_to_job(make_profile(skills=["Photoshop"]), job)
        self.assertGreater(strong.score, weak.score)
        self.assertGreater(weak.score, none.score)
        self.assertEqual(strong.missing_required, [])
        self.assertEqual(weak.missing_required, ["SQL", "Docker"])

    def test_implied_and_related_skills(self):
        job = make_job(["Machine Learning", "TensorFlow", "SQL"])
        r = match_candidate_to_job(make_profile(skills=["scikit-learn", "PyTorch", "MySQL"]), job)
        self.assertIn("Machine Learning", r.matched_required)        # implied by scikit-learn
        self.assertIn("SQL", r.matched_required)                     # implied by MySQL
        self.assertEqual(r.related_required, [("TensorFlow", "PyTorch")])   # 50 % credit
        self.assertEqual(r.missing_required, [])

    def test_weights_are_renormalised(self):
        only_skills = make_job(["Python"])
        self.assertEqual(match_candidate_to_job(make_profile(skills=["Python"], projects=[["Python"]]),
                                                only_skills).score, 100.0)
        r = match_candidate_to_job(make_profile(skills=["Python"]), only_skills)
        applicable = [c.key for c in r.components if c.applicable]
        self.assertEqual(applicable, ["required_skills", "evidence"])
        self.assertEqual(r.score, round(100 * 0.5 / 0.65, 1))      # skills matched, no project evidence

    def test_experience_and_education(self):
        job = make_job(["Python"], exp=4, edu="master")
        r = match_candidate_to_job(make_profile(skills=["Python"], years=2, degree="B.Tech in CSE"), job)
        comps = {c.key: c for c in r.components}
        self.assertAlmostEqual(comps["experience"].score, 0.5)
        self.assertAlmostEqual(comps["education"].score, 2 / 3, places=2)
        self.assertTrue(r.education_gap)
        self.assertEqual(r.experience_gap_years, 2.0)
        over = match_candidate_to_job(make_profile(skills=["Python"], years=10, degree="M.Tech"), job)
        self.assertEqual({c.key: c for c in over.components}["experience"].score, 1.0)   # capped
        self.assertFalse(over.education_gap)

    def test_education_rank(self):
        self.assertEqual(education_rank(make_profile(degree="B.E. in AI & ML"))[0], 2)
        self.assertEqual(education_rank(make_profile(degree="Master of Science"))[0], 3)
        self.assertEqual(education_rank(make_profile(degree="Ph.D"))[0], 4)
        self.assertEqual(education_rank(make_profile(degree="Pre-University (Science)"))[0], 0)

    def test_custom_skills_from_resume(self):
        job = make_job(["Tkinter"])
        r = match_candidate_to_job(make_profile(additional=["tkinter"]), job)
        self.assertEqual(r.matched_required, ["Tkinter"])

    def test_labels(self):
        job = make_job(["Python"])
        self.assertEqual(match_candidate_to_job(make_profile(skills=["Python"], projects=[["Python"]]), job).label,
                         "Strong match")
        self.assertEqual(match_candidate_to_job(make_profile(), job).label, "Low match")

    def test_ranking_order_and_job_ranking(self):
        job = make_job(["Python", "SQL"])
        people = [(1, make_profile("Low", ["Excel"])), (2, make_profile("High", ["Python", "SQL"])),
                  (3, make_profile("Mid", ["Python"]))]
        self.assertEqual([r.profile.name for r in rank_candidates(job, people)], ["High", "Mid", "Low"])
        jobs = [make_job(["Java"], title="B"), make_job(["Python"], title="A")]
        ranked = rank_jobs_for_candidate(make_profile(skills=["Python"]), jobs)
        self.assertEqual([j.title for j, _ in ranked], ["A", "B"])


class LearningAndReportTests(unittest.TestCase):
    def setUp(self):
        self.job = make_job(["Docker", "TensorFlow", "Python"], ["Kubernetes", "Zig"], exp=3)
        self.profile = make_profile("Dev", ["Python", "PyTorch"], years=1)
        self.result = match_candidate_to_job(self.profile, self.job)
        self.plan = build_learning_plan(self.result)

    def test_plan_order_and_estimates(self):
        by_skill = {i.skill: i for i in self.plan.items}
        self.assertEqual({"Docker", "TensorFlow", "Kubernetes", "Zig"}, set(by_skill))
        required = [i.priority for i in self.plan.items]
        self.assertEqual(required, sorted(required, key=lambda p: p != "Required"))   # required first
        self.assertEqual(by_skill["TensorFlow"].hours, 18)            # 35 h halved: knows PyTorch
        self.assertIn("PyTorch", by_skill["TensorFlow"].note)
        self.assertEqual(by_skill["Zig"].hours, 25)                   # unknown skill -> generic plan
        self.assertEqual(self.plan.total_hours, sum(i.hours for i in self.plan.items))
        self.assertTrue(any("Experience" in a for a in self.plan.other_advice))

    def test_markdown_report(self):
        md = skill_gap_report_md("Dev", self.job, self.result, self.plan)
        for text in ("# Skill Gap Report – Dev", "Score breakdown", "Docker", "Recommended learning path",
                     "Total estimate"):
            self.assertIn(text, md)

    def test_csv(self):
        ranked = rank_candidates(self.job, [(5, self.profile)])
        rows = list(csv.reader(io.StringIO(ranking_csv(ranked, {5}))))
        self.assertEqual(rows[0][:3], ["Rank", "Candidate", "Email"])
        self.assertEqual((rows[1][0], rows[1][1], rows[1][-1]), ("1", "Dev", "Yes"))


if __name__ == "__main__":
    unittest.main()
