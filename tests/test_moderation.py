"""Moderator workspace: review workflow, job approvals, data removal, pipeline, interviews."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from src import config
from src.auth.service import create_admin_user, register_user
from src.models.job import Job
from src.models.profile import CandidateProfile
from src.moderation import pipeline
from src.moderation import service as mod
from src.storage import db


class ModerationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"
        self.admin = create_admin_user("Mod", "mod@x.com", "password123", self.db).to_session()
        self.rec = register_user("Rita", "rita@x.com", "password123", "recruiter", self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def cand(self, name="Asha Rao", email="asha@x.com", file="asha.pdf"):
        return db.save_profile(CandidateProfile(name=name, email=email, source_file=file), self.db)

    def test_new_profiles_are_pending_and_hidden_from_recruiters(self):
        cid = self.cand()
        self.assertEqual(mod.list_reviews(db_path=self.db)[0].status, "pending")
        self.assertEqual(mod.visible_profiles(self.db), [])
        mod.approve_candidates(self.admin, [cid], db_path=self.db)
        self.assertEqual(len(mod.visible_profiles(self.db)), 1)

    def test_existing_data_is_grandfathered_as_approved(self):
        import sqlite3
        conn = sqlite3.connect(self.db)
        conn.execute("ALTER TABLE candidates RENAME TO c_old")
        conn.execute("CREATE TABLE candidates (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT, phone TEXT,"
                     " source_file TEXT, completeness REAL, profile_json TEXT NOT NULL, created_at TEXT, updated_at TEXT, user_id INTEGER)")
        conn.execute("INSERT INTO candidates (name, profile_json) VALUES ('Old', '{}')")
        conn.commit(); conn.close()
        db.init_db(self.db)
        self.assertEqual(mod.review_counts(self.db)["approved"], 1)

    def test_reject_and_request_changes_need_a_note(self):
        cid = self.cand()
        with self.assertRaises(mod.ModerationError):
            mod.reject_candidates(self.admin, [cid], " ", self.db)
        with self.assertRaises(mod.ModerationError):
            mod.request_changes(self.admin, [cid], "", self.db)
        mod.reject_candidates(self.admin, [cid], "Duplicate", self.db)
        self.assertEqual(mod.list_reviews(db_path=self.db)[0].status, "rejected")
        self.assertEqual(db.list_admin_log(5, self.db)[0]["action"], "Rejected candidate")

    def test_list_order_search_and_anonymous_display(self):
        a = self.cand("PRIYA VERMA", "priya@x.com", "p.pdf")
        b = db.save_profile(CandidateProfile(source_file="scan9.pdf"), self.db)       # parser found nothing
        mod.approve_candidates(self.admin, [a], db_path=self.db)
        rows = mod.list_reviews(db_path=self.db)
        self.assertEqual([r.id for r in rows], [b, a])                                 # pending first
        self.assertEqual(rows[0].title, f"Candidate · #{b}")
        self.assertEqual(rows[0].subtitle, "scan9.pdf")
        self.assertEqual(rows[1].title, "Priya Verma")
        self.assertEqual([r.id for r in mod.list_reviews(query=f"#{b}", db_path=self.db)], [b])
        self.assertEqual([r.id for r in mod.list_reviews(query="PRIYA@", db_path=self.db)], [a])

    def test_moderator_can_fix_contact_details(self):
        b = db.save_profile(CandidateProfile(source_file="scan9.pdf", warnings=["Could not extract name."]), self.db)
        with self.assertRaises(mod.ModerationError):
            mod.update_contact(self.admin, b, "Ravi", "not-an-email", "", self.db)
        mod.update_contact(self.admin, b, "RAVI KUMAR", "ravi@x.com", "99", self.db)
        p = db.get_profile(b, self.db)
        self.assertEqual((p.name, p.email), ("Ravi Kumar", "ravi@x.com"))
        self.assertNotIn("Could not extract name.", p.warnings)

    def test_job_approval_flow(self):
        jid = db.create_job(Job(title="Dev", required_skills=["Python"], recruiter_id=self.rec.id, status="pending"), self.db)
        self.assertEqual(db.list_jobs(status="open", db_path=self.db), [])             # invisible to candidates
        self.assertEqual(mod.sidebar_counts(self.db)["jobs_pending"], 1)
        with self.assertRaises(mod.ModerationError):
            mod.reject_jobs(self.admin, [jid], "", self.db)
        mod.reject_jobs(self.admin, [jid], "Missing salary range", self.db)
        self.assertEqual(mod.job_review_note(jid, self.db), "Missing salary range")
        mod.approve_jobs(self.admin, [jid], self.db)                                   # a rejected job can be re-approved
        self.assertEqual(db.get_job(jid, self.db).status, "open")
        self.assertEqual(mod.job_review_note(jid, self.db), "")

    def test_erasure_delete_and_anonymise(self):
        a, b = self.cand(), self.cand("Bo", "bo@x.com", "bo.pdf")
        with self.assertRaises(mod.ModerationError):
            mod.erase_candidate(self.admin, a, "delete", "", self.db)
        mod.erase_candidate(self.admin, a, "delete", "GDPR-12", self.db)
        self.assertIsNone(db.get_profile(a, self.db))
        mod.erase_candidate(self.admin, b, "anonymise", "GDPR-13", self.db)
        p = db.get_profile(b, self.db)
        self.assertEqual((p.name, p.email, p.source_file), (None, None, None))
        log = " ".join(e["target"] for e in db.list_admin_log(10, self.db))
        self.assertNotIn("bo@x.com", log)                                              # no personal data in the audit log

    def test_pipeline_and_interviews(self):
        jid = db.create_job(Job(title="Dev", required_skills=["Python"], recruiter_id=self.rec.id), self.db)
        cid = self.cand()
        db.apply_to_job(jid, cid, self.db)
        app = pipeline.list_applications(db_path=self.db)[0]
        self.assertEqual(app["stage"], "applied")
        soon = datetime.now() + timedelta(days=1)
        with self.assertRaises(pipeline.ModerationError):
            pipeline.schedule_interview(self.admin, app["id"], datetime.now() - timedelta(days=1), "video", "Sam", db_path=self.db)
        with self.assertRaises(pipeline.ModerationError):
            pipeline.schedule_interview(self.admin, app["id"], soon, "video", " ", db_path=self.db)
        pipeline.schedule_interview(self.admin, app["id"], soon, "video", "Sam", db_path=self.db)
        self.assertEqual(pipeline.list_applications(db_path=self.db)[0]["stage"], "interview")
        self.assertEqual(mod.sidebar_counts(self.db)["interviews_scheduled"], 1)
        pipeline.set_interview_status(self.admin, pipeline.list_interviews(db_path=self.db)[0]["id"], "completed", self.db)
        self.assertEqual(mod.sidebar_counts(self.db)["interviews_scheduled"], 0)
        self.assertEqual(pipeline.funnel(self.db)["interview"], 1)
        self.assertEqual(pipeline.per_job_report(self.db)[0]["interviewing"], 1)

    def test_moderation_can_be_switched_off(self):
        self.cand()
        old = config.MODERATION_ENFORCED
        config.MODERATION_ENFORCED = False
        try:
            self.assertEqual(len(mod.visible_profiles(self.db)), 1)
        finally:
            config.MODERATION_ENFORCED = old


if __name__ == "__main__":
    unittest.main()
