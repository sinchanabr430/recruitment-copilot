"""Unit + integration tests for Milestone 1 (run: pytest -q)."""
import sqlite3
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path

from docx import Document

from src.models.profile import CandidateProfile
from src.parsing.cleaner import clean_text
from src.parsing.common import total_experience_years
from src.parsing.contact import extract_contact, extract_email, extract_name, extract_phone
from src.parsing.education import parse_education
from src.parsing.experience import parse_experience
from src.parsing.extractor import ResumeParsingError, extract_text
from src.parsing.projects import parse_projects
from src.parsing.sectioner import split_sections
from src.parsing.skills import get_skill_extractor
from src.pipeline import parse_resume
from src.storage import db

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "sample_resumes"


class CleanerTests(unittest.TestCase):
    def test_bullets_and_cid_glyphs(self):
        out = clean_text("•  Built   API\n(cid:127) Did X\n\n\n\nEnd")
        self.assertEqual(out, "- Built API\n- Did X\n\nEnd")


class ContactTests(unittest.TestCase):
    def test_email(self):
        self.assertEqual(extract_email("Mail: John.Doe@Example.com."), "john.doe@example.com")

    def test_phone_formats(self):
        self.assertEqual(extract_phone("call +91 98765 43210 now"), "+91 98765 43210")
        self.assertEqual(extract_phone("9876543210"), "9876543210")
        self.assertIsNone(extract_phone("2021 - 2025 CGPA 9.25"))

    def test_name(self):
        self.assertEqual(extract_name(["RESUME", "JOHN DOE", "john@x.com"]), "John Doe")
        self.assertEqual(extract_name(["priya@x.com", "Priya Sharma"]), "Priya Sharma")

    def test_links(self):
        c = extract_contact("x", "A B\nlinkedin.com/in/a-b github.com/ab", [])
        self.assertEqual(c["linkedin"], "https://linkedin.com/in/a-b")
        self.assertEqual(c["github"], "https://github.com/ab")


class SectionTests(unittest.TestCase):
    def test_split(self):
        s = split_sections("Jane\nEDUCATION\nB.E.\nTechnical Skills:\nPython\nAchievements\nWon")
        self.assertEqual(s["education"], "B.E.")
        self.assertEqual(s["skills"], "Python")
        self.assertIn("other", s)


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.ex = get_skill_extractor()

    def test_aliases_and_case(self):
        found = self.ex.find("Used sklearn, NodeJS and POSTGRES; wrote C++ and C# code")
        for skill in ("scikit-learn", "Node.js", "PostgreSQL", "C++", "C#"):
            self.assertIn(skill, found)
        self.assertNotIn("C", found)          # 'C' must not match inside C++ / C#

    def test_ambiguous_only_in_skills_section(self):
        skills, _, _ = self.ex.extract("I will go and excel in the R&D team", "")
        self.assertNotIn("Go", skills); self.assertNotIn("Excel", skills); self.assertNotIn("R", skills)
        skills, _, _ = self.ex.extract("", "Languages: Python, R, Go")
        self.assertIn("R", skills); self.assertIn("Go", skills)

    def test_additional_skills(self):
        _, _, extra = self.ex.extract("", "Tools: Python, VS Code, Obsidian")
        self.assertIn("VS Code", extra); self.assertNotIn("Python", extra)


class EducationTests(unittest.TestCase):
    def test_two_entries(self):
        text = ("B.E. in Computer Science | 2020 – 2024\nABC Institute of Technology | CGPA: 9.1\n"
                "Pre-University (Science) – XYZ PU College | 2018 – 2020 | 90%")
        edu = parse_education(text)
        self.assertEqual(len(edu), 2)
        self.assertEqual(edu[0].score, "CGPA: 9.1")
        self.assertEqual(edu[0].year, "2020 – 2024")
        self.assertEqual(edu[1].institution, "XYZ PU College")


class ExperienceTests(unittest.TestCase):
    def test_entries_and_wrapped_bullets(self):
        text = ("Data Intern at Acme Corp | Jan 2023 – Mar 2023\n- Built dashboards using Power BI and\nautomated weekly reports for the team.\n"
                "Developer\nBeta Ltd\n2021 – 2022\n- Wrote APIs.")
        exp = parse_experience(text)
        self.assertEqual(len(exp), 2)
        self.assertEqual((exp[0].title, exp[0].company), ("Data Intern", "Acme Corp"))
        self.assertEqual(len(exp[0].description), 1)
        self.assertEqual((exp[1].title, exp[1].company), ("Developer", "Beta Ltd"))

    def test_total_years_merges_overlap(self):
        years = total_experience_years(["Jan 2020 – Dec 2020", "Jun 2020 – Jun 2021"], today=date(2025, 1, 1))
        self.assertEqual(years, 1.5)


class ProjectTests(unittest.TestCase):
    def test_projects(self):
        text = "Chatbot | Python, Flask\n- Answers queries.\nVision App\nTech Stack: OpenCV, Keras\n- Detects leaves."
        p = parse_projects(text)
        self.assertEqual([x.name for x in p], ["Chatbot", "Vision App"])
        self.assertIn("Flask", p[0].technologies)
        self.assertIn("OpenCV", p[1].technologies)


class EndToEndTests(unittest.TestCase):
    def test_sample_files(self):
        for name, email in [("priya_sharma.pdf", "priya.sharma@example.com"),
                            ("rahul_verma.docx", "rahul.verma92@example.org"),
                            ("ananya_rao.pdf", "ananya.rao@example.com")]:
            with self.subTest(file=name):
                profile = parse_resume(SAMPLES / name)
                self.assertEqual(profile.email, email)
                self.assertTrue(profile.skills)
                self.assertGreaterEqual(profile.completeness, 0.83)
                CandidateProfile.from_dict(profile.to_dict())      # round-trip

    def test_file_like_upload(self):
        data = (SAMPLES / "rahul_verma.docx").read_bytes()
        profile = parse_resume(BytesIO(data), filename="upload.docx")
        self.assertEqual(profile.name, "Rahul Verma")
        self.assertEqual(profile.source_file, "upload.docx")

    def test_errors(self):
        with self.assertRaises(ResumeParsingError):
            extract_text(BytesIO(b"hello"), filename="x.txt")
        with self.assertRaises(ResumeParsingError):
            extract_text(BytesIO(b""), filename="x.pdf")
        with self.assertRaises(ResumeParsingError):
            extract_text(BytesIO(b"not a real pdf"), filename="x.pdf")
        empty = BytesIO(); Document().save(empty)
        with self.assertRaises(ResumeParsingError):
            parse_resume(BytesIO(empty.getvalue()), filename="empty.docx")


class StorageTests(unittest.TestCase):
    def test_save_update_list_get_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.db"
            profile = parse_resume(SAMPLES / "priya_sharma.pdf")
            cid = db.save_profile(profile, path)
            self.assertEqual(db.save_profile(profile, path), cid)          # upsert, no duplicate
            self.assertEqual(len(db.list_candidates(path)), 1)
            self.assertEqual(db.get_profile(cid, path).email, profile.email)
            db.delete_candidate(cid, path)
            self.assertEqual(db.list_candidates(path), [])


if __name__ == "__main__":
    unittest.main()
