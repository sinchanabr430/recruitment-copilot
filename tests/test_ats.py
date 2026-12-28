"""ATS integration tests against a local mock of Greenhouse Harvest v3 (no internet needed)."""
import tempfile
import unittest
from pathlib import Path

import tests.mock_greenhouse as mg
from src.ats import ATSAuthError, ATSConfigError, ATSConnectionError, ATSError, ATSPermissionError
from src.ats import greenhouse as gh
from src.ats.greenhouse import GreenhouseProvider
from src.ats.http import HttpClient
from src.ats.sync import last_runs, run_sync
from src.moderation import pipeline
from src.moderation import service as mod
from src.storage import db


class ATSTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"
        self.srv, self.state, self.base = mg.start()
        gh.PAGE_SIZE = 2                                      # force pagination
        self.http = HttpClient(timeout=5, max_retries=2, sleep=lambda s: None)

    def tearDown(self):
        self.srv.shutdown()
        self.tmp.cleanup()

    def provider(self, secret="secret"):
        return GreenhouseProvider("cid", secret, api_base=self.base, token_url=f"{self.base}/token", http=self.http)

    # ---- connection / auth
    def test_connection_ok_and_bad_secret(self):
        st = self.provider().check_connection()
        self.assertTrue(st.ok, st.message)
        bad = self.provider("wrong").check_connection()
        self.assertFalse(bad.ok)
        self.assertNotIn("wrong", bad.message)                 # secrets never echoed

    def test_missing_credentials(self):
        with self.assertRaises(ATSConfigError):
            GreenhouseProvider("", "")

    def test_missing_scope_is_reported(self):
        self.state.require_scope = False
        with self.assertRaises(ATSPermissionError):
            list(self.provider().iter_applications())

    def test_https_only_for_remote_hosts(self):
        with self.assertRaises(ATSConnectionError):
            self.http.request("GET", "http://example.com/x")

    def test_token_is_cached(self):
        p = self.provider()
        list(p.iter_candidates()); list(p.iter_applications())
        self.assertEqual(self.state.token_calls, 1)

    def test_pagination_follows_link_header_and_retries_429(self):
        jobs = list(self.provider().iter_jobs())               # first call is a 429 -> retried
        self.assertEqual([j.external_id for j in jobs], ["101", "102"])
        cands = list(self.provider().iter_candidates())
        self.assertEqual(len(cands), 6)
        self.assertEqual(cands[0].email, "c1@example.com")
        self.assertGreater(len([r for r in self.state.requests if r[0] == "/v3/candidates"]), 2)

    def test_pagination_link_to_foreign_host_is_refused(self):
        p = self.provider()
        with self.assertRaises(ATSConnectionError):
            p._api_get("http://localhost:1/v3/jobs")

    # ---- sync
    def test_full_sync_is_idempotent_and_moderated(self):
        s1 = run_sync(self.provider(), db_path=self.db, full=True)
        self.assertEqual((s1.jobs_created, s1.candidates_created, s1.applications_created), (2, 6, 3 + 1))
        self.assertEqual(s1.applications_skipped, 0)           # jobless prospects are filtered by the provider
        counts = mod.review_counts(self.db)
        self.assertEqual(counts["pending"], 6)                 # imports wait for a moderator
        self.assertEqual(db.get_job(1, self.db).required_skills[:2], ["Python", "SQL"])
        s2 = run_sync(self.provider(), db_path=self.db, full=True)
        self.assertEqual(s2.total_changes, 0)
        self.assertEqual(s2.candidates_unchanged, 6)
        self.assertEqual(len(db.list_candidates(self.db)), 6)

    def test_stage_mapping_and_names(self):
        run_sync(self.provider(), db_path=self.db, full=True)
        stages = {a["candidate_id"]: a["stage"] for a in pipeline.list_applications(db_path=self.db)}
        self.assertEqual(sorted(stages.values()), ["rejected", "screening", "screening", "screening"])
        row = next(r for r in mod.list_reviews(db_path=self.db) if r.email == "c3@example.com")
        self.assertEqual(row.name, "First3 Last3")             # ALL-CAPS surname normalised

    def test_incremental_sync_sends_updated_at_filter(self):
        run_sync(self.provider(), db_path=self.db, full=True)
        self.state.requests.clear()
        run_sync(self.provider(), db_path=self.db)
        cand_calls = [p for path, p in self.state.requests if path == "/v3/candidates"]
        self.assertIn("updated_at[gte]", cand_calls[0])

    def test_auto_approve_option(self):
        run_sync(self.provider(), db_path=self.db, full=True, auto_approve=True)
        self.assertEqual(mod.review_counts(self.db)["approved"], 6)

    def test_erased_person_is_not_reimported(self):
        run_sync(self.provider(), db_path=self.db, full=True)
        admin = {"id": 1, "name": "Mod"}
        target = next(r for r in mod.list_reviews(db_path=self.db) if r.email == "c2@example.com")
        mod.erase_candidate(admin, target.id, "delete", "GDPR request", self.db)
        s = run_sync(self.provider(), db_path=self.db, full=True)
        self.assertEqual(s.candidates_skipped_erased, 1)
        self.assertFalse(any(r.email == "c2@example.com" for r in mod.list_reviews(db_path=self.db)))

    def test_failed_sync_is_logged_and_does_not_leak(self):
        with self.assertRaises(ATSAuthError):
            run_sync(self.provider("wrong"), db_path=self.db)
        run = last_runs(1, self.db)[0]
        self.assertEqual(run["status"], "failed")
        self.assertNotIn("wrong", run["error"])

    def test_only_one_sync_at_a_time(self):
        db.init_db(self.db)
        with db.connection(self.db) as c:
            c.execute("INSERT INTO ats_sync_runs (provider, status) VALUES ('greenhouse', 'running')")
        with self.assertRaises(ATSError):
            run_sync(self.provider(), db_path=self.db)


if __name__ == "__main__":
    unittest.main()
