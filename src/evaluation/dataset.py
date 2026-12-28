"""Labelled evaluation set for candidate-job matching (Milestone 2).

Every synthetic resume is written for one role. The ground truth is fixed *by construction*, before any
scoring happens:

* "strong" candidates (4 per role) list at least 3 of the role's 4 required skills -> suitable for that role.
* "weak" candidates (2 per role) list at most 2 required skills and little experience -> suitable for NO role.
* a candidate is never suitable for the other roles, except the declared overlap ML Engineer <-> NLP Engineer.
* label hygiene: skills are resampled so that nobody lists 3+ required skills of a role they are not labelled for
  (otherwise the "wrong" label would really be a labelling mistake).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Dict, List

from src.config import DATA_DIR

EVAL_DIR = DATA_DIR / "eval"

ROLES: Dict[str, dict] = {
    "ML Engineer": dict(req=["Python", "Machine Learning", "TensorFlow", "SQL"], pref=["Docker", "AWS"], years=2,
                        extra=["Pandas", "NumPy", "Git", "Statistics", "Deep Learning"],
                        titles=["Machine Learning Engineer", "ML Intern"], proj=["Churn Prediction Model", "Image Classifier"]),
    "Full Stack Developer": dict(req=["JavaScript", "React", "Node.js", "MongoDB"], pref=["TypeScript", "Docker"], years=1,
                        extra=["HTML", "CSS", "Git", "MySQL"],
                        titles=["Full Stack Developer", "Web Developer Intern"], proj=["E-commerce Web App", "Chat Application"]),
    "Data Analyst": dict(req=["Python", "SQL", "Pandas", "Data Visualization"], pref=["Power BI", "Tableau"], years=0,
                        extra=["Excel", "NumPy", "Statistics", "Data Analysis"],
                        titles=["Data Analyst", "Data Analyst Intern"], proj=["Sales Dashboard", "Customer Segmentation Analysis"]),
    "DevOps Engineer": dict(req=["Docker", "Kubernetes", "AWS", "Git"], pref=["Python", "Linux"], years=3,
                        extra=["Jenkins", "Azure", "CI/CD"],
                        titles=["DevOps Engineer", "Systems Engineer"], proj=["CI/CD Pipeline", "Cluster Monitoring Setup"]),
    "Java Backend Developer": dict(req=["Java", "Spring Boot", "MySQL", "Git"], pref=["Docker", "Jenkins"], years=2,
                        extra=["PostgreSQL", "REST API", "JUnit"],
                        titles=["Java Developer", "Backend Developer Intern"], proj=["Banking Service API", "Inventory System"]),
    "Python Developer": dict(req=["Python", "Django", "PostgreSQL", "Git"], pref=["Docker", "Linux"], years=1,
                        extra=["Flask", "HTML", "REST API"],
                        titles=["Python Developer", "Python Intern"], proj=["Blog Platform", "Booking Portal"]),
    "NLP Engineer": dict(req=["Python", "Natural Language Processing", "Deep Learning", "PyTorch"], pref=["Docker", "AWS"], years=2,
                        extra=["spaCy", "Hugging Face", "Git", "NumPy"],
                        titles=["NLP Engineer", "AI Research Intern"], proj=["Sentiment Analyzer", "Question Answering Bot"]),
}
SUITABLE_ALSO = {("ML Engineer", "NLP Engineer"), ("NLP Engineer", "ML Engineer")}
FIRST = ["Aarav", "Diya", "Kiran", "Isha", "Rahul", "Neha", "Karthik", "Pooja", "Suresh", "Anita", "Manoj", "Divya", "Naveen",
         "Shreya", "Ajay", "Bhavana", "Harsha", "Tanvi", "Rohit", "Sowmya", "Varun", "Ritika", "Sanjay", "Nandini", "Prakash",
         "Swathi", "Mohan", "Kavitha", "Ashwin", "Padma", "Girish", "Lavanya", "Deepa", "Yash", "Chaitra", "Vinay", "Megha",
         "Sachin", "Anjali", "Pranav"]
LAST = ["Sharma", "Reddy", "Nair", "Gowda", "Patil", "Kulkarni", "Rao", "Iyer", "Menon", "Shetty", "Joshi", "Bhat", "Naik", "Hegde"]
CITIES = ["Bengaluru", "Mysuru", "Hyderabad", "Pune", "Chennai", "Mangaluru"]


def jobs() -> List[dict]:
    return [dict(title=t, required_skills=r["req"], preferred_skills=r["pref"], min_experience_years=float(r["years"]),
                 education_level="bachelor") for t, r in ROLES.items()]


def _blocks(name, email, phone, city, summary, edu, skills, exp, proj, certs):
    b = [("name", name.upper()), ("contact", f"{email} | {phone} | {city}"), ("heading", "PROFESSIONAL SUMMARY"),
         ("line", summary), ("heading", "EDUCATION")]
    for deg, inst, yrs in edu:
        b += [("bold", deg), ("line", f"{inst} | {yrs}")]
    b += [("heading", "TECHNICAL SKILLS")] + [("line", s) for s in skills]
    if exp:
        b.append(("heading", "EXPERIENCE"))
        for title, comp, dur, bullets in exp:
            b += [("bold", f"{title} | {comp} | {dur}")] + [("bullet", x) for x in bullets]
    b.append(("heading", "PROJECTS"))
    for pn, tech, bl in proj:
        b += [("bold", pn), ("line", f"Technologies: {tech}")] + [("bullet", x) for x in bl]
    if certs:
        b += [("heading", "CERTIFICATIONS")] + [("bullet", c) for c in certs]
    return b


def generate(out_dir: Path = EVAL_DIR, seed: int = 42) -> dict:
    """Write 42 resumes + labels.json + jobs.json into out_dir and return the labels."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from generate_sample_resumes import make_docx, make_pdf          # reuse the project's own file writers
    rng = random.Random(seed)
    res_dir = out_dir / "resumes"
    res_dir.mkdir(parents=True, exist_ok=True)
    for old in res_dir.glob("*"):
        old.unlink()
    names = [f"{f} {l}" for f in FIRST for l in LAST]
    rng.shuffle(names)
    labels: List[dict] = []
    n = 0
    for role, spec in ROLES.items():
        for kind in ["strong"] * 4 + ["weak"] * 2:
            name = names[n]; n += 1
            slug = name.lower().replace(" ", ".")
            for _ in range(200):                                       # resample until the labels are unambiguous
                req = list(spec["req"])
                if kind == "strong":
                    if rng.random() < 0.5:
                        req.remove(rng.choice(req))                  # 3 of 4 required skills
                    have = req + rng.sample(spec["pref"], rng.randint(0, 2)) + rng.sample(spec["extra"], rng.randint(1, 3))
                    years = rng.choice([1, 2, 3, 4, 5])
                else:
                    have = rng.sample(req, rng.randint(1, 2)) + rng.sample(spec["extra"], rng.randint(1, 2))
                    years = rng.choice([0, 0, 1])
                # label hygiene: a candidate must not list 3+ of the required skills of a role they are not labelled for
                clash = any(len(set(have) & set(o["req"])) >= 3 for r2, o in ROLES.items()
                            if r2 != role and (role, r2) not in SUITABLE_ALSO)
                if not clash:
                    break
            rng.shuffle(have)
            start_year = 2026 - years
            exp = []
            if years:
                exp.append((spec["titles"][0], "Apex Technologies", f"Jan {start_year} – Present",
                            [f"Worked on {have[0]} and {have[-1]} for production systems.",
                             f"Delivered features using {', '.join(have[:3])}."]))
            proj = [(p, ", ".join(rng.sample(have, min(3, len(have)))), [f"Built the {p.lower()} end to end."])
                    for p in spec["proj"]]
            blocks = _blocks(name, f"{slug}@example.com", f"+91 9{rng.randint(100000000, 999999999)}", rng.choice(CITIES),
                             f"{'Experienced' if kind == 'strong' else 'Aspiring'} {role.lower()} professional.",
                             [("Bachelor of Engineering in Computer Science", "VTU Institute of Technology", "2018 – 2022")],
                             [f"Skills: {', '.join(have)}"], exp, proj, [])
            fname = f"{slug.replace('.', '_')}.{'pdf' if n % 2 else 'docx'}"
            (make_pdf if fname.endswith(".pdf") else make_docx)(res_dir / fname, blocks)
            suitable = [role] if kind == "strong" else []
            suitable += [b for a, b in SUITABLE_ALSO if a == role and kind == "strong"]
            labels.append(dict(file=fname, name=name, role=role, kind=kind, suitable_for=suitable))
    (out_dir / "labels.json").write_text(json.dumps(labels, indent=2), encoding="utf-8")
    (out_dir / "jobs.json").write_text(json.dumps(jobs(), indent=2), encoding="utf-8")
    return {"candidates": len(labels), "jobs": len(ROLES)}