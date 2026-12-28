"""Load demo data so every portal has something to show (safe to run more than once).

    python scripts/seed_demo.py

Creates three demo accounts, a few job postings and the dummy resumes from data/sample_resumes.
All demo accounts use the password  Demo@12345
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.auth.service import AuthError, create_admin_user, register_user  # noqa: E402
from src.config import SAMPLES_DIR, SUPPORTED_EXTENSIONS  # noqa: E402
from src.jobs.service import build_job  # noqa: E402
from src.pipeline import ResumeParsingError, parse_resume  # noqa: E402
from src.storage import db  # noqa: E402

PASSWORD = "Demo@12345"
ACCOUNTS = {
    "admin": ("Demo Admin", "admin@demo.com"),
    "recruiter": ("Demo Recruiter", "recruiter@demo.com"),
    "candidate": ("Demo Candidate", "candidate@demo.com"),
}
JOBS = [
    ("Machine Learning Engineer", "Nimbus Labs", "Bengaluru", ["Python", "Machine Learning", "TensorFlow", "SQL"],
     ["Docker", "AWS"], 2, "Bachelor's"),
    ("Full Stack Developer", "Orbit Systems", "Mysuru", ["JavaScript", "React", "Node.js", "MongoDB"],
     ["TypeScript", "Docker"], 1, "Bachelor's"),
    ("Data Analyst", "Brightwave Analytics", "Remote", ["Python", "SQL", "Pandas", "Data Visualization"],
     ["Power BI", "Excel"], 0, "Bachelor's"),
    ("DevOps Engineer", "Cloudline", "Hyderabad", ["Docker", "Kubernetes", "AWS", "Git"],
     ["Python"], 3, "Bachelor's"),
]


def main() -> int:
    db.init_db()
    users = {}
    for role, (name, email) in ACCOUNTS.items():
        try:
            users[role] = (create_admin_user if role == "admin" else
                           lambda n, e, p, r=role: register_user(n, e, p, r))(name, email, PASSWORD)
            print(f"[ OK ] created {role:<9} {email}")
        except AuthError:
            print(f"[SKIP] {role:<9} {email} already exists")
            users[role] = None

    recruiter = db.get_user_by_email(ACCOUNTS["recruiter"][1])
    if not db.list_jobs(recruiter_id=recruiter["id"]):
        for title, company, loc, req, pref, years, edu in JOBS:
            db.create_job(build_job(title, company, loc, "", req, pref, years, edu, recruiter["id"]))
        print(f"[ OK ] {len(JOBS)} jobs posted")

    files = sorted(f for f in SAMPLES_DIR.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS)
    candidate = db.get_user_by_email(ACCOUNTS["candidate"][1])
    for i, f in enumerate(files):
        try:
            profile = parse_resume(f)
        except ResumeParsingError as exc:
            print(f"[FAIL] {f.name}: {exc}")
            continue
        # the first sample resume belongs to the demo candidate account, the rest to the talent pool
        db.save_profile(profile, user_id=candidate["id"] if i == 0 else None)
        print(f"[ OK ] resume loaded: {profile.name or f.name}")

    ids = [c["id"] for c in db.list_candidates()]
    jobs = db.list_jobs(recruiter_id=recruiter["id"])
    for job, cid in zip(jobs, ids):                       # a few applications so charts are not empty
        db.apply_to_job(job.id, cid)
    print(f"\nDone. Demo password for all accounts: {PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
