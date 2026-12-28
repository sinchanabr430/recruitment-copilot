"""Tests for the administrator role: sign-in, account rules, cascading deletes, DB migration."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.admin.service import AdminError, delete_accounts, delete_candidate_profiles, delete_job_postings, \
    set_account_active, set_job_open
from src.auth.service import AuthError, authenticate, create_admin_user, register_user
from src.models.job import Job
from src.models.profile import CandidateProfile
from src.storage import db


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"
        self.admin = create_admin_user("Root Admin", "admin@x.com", "password123", self.db).to_session()
        self.rec = register_user("Rita", "rita@x.com", "password123", "recruiter", self.db)
        self.cand = register_user("Carl", "carl@x.com", "password123", "candidate", self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def _populate(self):
        job_id = db.create_job(Job(title="Dev", required_skills=["Python"], recruiter_id=self.rec.id), self.db)
        cid = db.save_profile(CandidateProfile(name="Carl", email="carl@x.com", source_file="c.pdf"),
                              self.db, user_id=self.cand.id)
        db.apply_to_job(job_id, cid, self.db)
        return job_id, cid

    # ---- sign-in
    def test_public_signup_cannot_create_admin(self):
        with self.assertRaises(AuthError):
            register_user("Eve", "eve@x.com", "password123", "admin", self.db)

    def test_admin_signs_in_only_through_admin_portal(self):
        self.assertEqual(authenticate("admin@x.com", "password123", self.db, expected_role="admin").role, "admin")
        with self.assertRaises(AuthError):
            authenticate("rita@x.com", "password123", self.db, expected_role="admin")
        with self.assertRaises(AuthError):
            authenticate("admin@x.com", "password123", self.db, expected_role="recruiter")

    def test_disabled_account_cannot_sign_in(self):
        set_account_active(self.admin, self.rec.id, False, self.db)
        with self.assertRaises(AuthError):
            authenticate("rita@x.com", "password123", self.db)
        set_account_active(self.admin, self.rec.id, True, self.db)
        self.assertEqual(authenticate("rita@x.com", "password123", self.db).id, self.rec.id)

    # ---- safety rules
    def test_admin_cannot_delete_or_disable_self(self):
        with self.assertRaises(AdminError):
            delete_accounts(self.admin, [self.admin["id"]], self.db)
        with self.assertRaises(AdminError):
            set_account_active(self.admin, self.admin["id"], False, self.db)

    def test_last_admin_is_protected(self):
        other = create_admin_user("Second", "second@x.com", "password123", self.db).to_session()
        delete_accounts(self.admin, [other["id"]], self.db)          # fine: one admin remains
        self.assertEqual(db.count_active_admins(self.db), 1)

    # ---- cascading deletes
    def test_deleting_recruiter_removes_jobs_and_applications(self):
        job_id, cid = self._populate()
        self.assertEqual(delete_accounts(self.admin, [self.rec.id], self.db), 1)
        self.assertIsNone(db.get_job(job_id, self.db))
        self.assertEqual(db.application_counts(self.db), {})
        self.assertIsNotNone(db.get_profile(cid, self.db))           # candidate data is untouched

    def test_deleting_candidate_account_removes_profile_and_applications(self):
        job_id, cid = self._populate()
        delete_accounts(self.admin, [self.cand.id], self.db)
        self.assertIsNone(db.get_profile(cid, self.db))
        self.assertEqual(db.list_applications(self.db), [])
        self.assertIsNotNone(db.get_job(job_id, self.db))

    def test_bulk_profile_and_job_actions(self):
        job_id, cid = self._populate()
        self.assertEqual(set_job_open(self.admin, [job_id], False, self.db), 1)
        self.assertEqual(db.get_job(job_id, self.db).status, "closed")
        self.assertEqual(delete_candidate_profiles(self.admin, [cid, 999], self.db), 1)
        self.assertEqual(delete_job_postings(self.admin, [job_id, 999], self.db), 1)

    # ---- reporting / audit
    def test_stats_and_audit_log(self):
        self._populate()
        s = db.platform_stats(self.db)
        self.assertEqual((s["users"], s["recruiters"], s["admins"], s["jobs"], s["applications"]), (3, 1, 1, 1, 1))
        set_account_active(self.admin, self.cand.id, False, self.db)
        log = db.list_admin_log(10, self.db)
        self.assertEqual(log[0]["action"], "Disabled account")
        self.assertEqual(db.platform_stats(self.db)["disabled"], 1)


class MigrationTests(unittest.TestCase):
    def test_old_database_is_upgraded_and_keeps_users(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.db"
            conn = sqlite3.connect(path)
            conn.execute("""CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, salt TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('candidate', 'recruiter')),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            conn.execute("INSERT INTO users (name,email,password_hash,salt,role) VALUES ('Old','old@x.com','h','00','recruiter')")
            conn.commit(); conn.close()
            db.init_db(path)
            self.assertEqual(db.get_user_by_email("old@x.com", path)["active"], 1)
            create_admin_user("New Admin", "new@x.com", "password123", path)   # would fail on the old CHECK
            self.assertEqual(db.platform_stats(path)["users"], 2)
            db.init_db(path)                                                   # idempotent
            self.assertEqual(db.platform_stats(path)["users"], 2)


if __name__ == "__main__":
    unittest.main()
