import tempfile
import unittest
from pathlib import Path

from src.auth.service import register_user
from src.models.profile import CandidateProfile
from src.storage import db


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_recruiter_upload_is_linked_by_email(self):
        cid = db.save_profile(CandidateProfile(name="Kavya", email="Kavya.Nair@example.com", source_file="k.pdf"), self.db)
        user = register_user("Kavya", "kavya.nair@example.com", "password123", "candidate", self.db)
        self.assertIsNone(db.get_candidate_by_user(user.id, self.db))
        self.assertTrue(db.link_profile_to_user(user.id, user.email, self.db))
        self.assertEqual(db.get_candidate_by_user(user.id, self.db)[0], cid)
        self.assertFalse(db.link_profile_to_user(user.id, user.email, self.db))      # already linked

    def test_other_email_is_not_linked_and_profiles_are_not_stolen(self):
        db.save_profile(CandidateProfile(name="A", email="a@example.com", source_file="a.pdf"), self.db)
        other = register_user("B", "b@example.com", "password123", "candidate", self.db)
        self.assertFalse(db.link_profile_to_user(other.id, other.email, self.db))
        owner = register_user("A", "a@example.com", "password123", "candidate", self.db)
        self.assertTrue(db.link_profile_to_user(owner.id, owner.email, self.db))
        twin = register_user("A2", "a2@example.com", "password123", "candidate", self.db)
        self.assertFalse(db.link_profile_to_user(twin.id, "a@example.com", self.db))   # profile already taken


if __name__ == "__main__":
    unittest.main()
