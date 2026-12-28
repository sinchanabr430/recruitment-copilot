"""Generate DUMMY resumes (PDF + DOCX) with ground-truth JSON for testing/evaluation.

Usage:  python scripts/generate_sample_resumes.py
All people/companies are fictional. Never commit real resumes.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sample_resumes"

# block kinds: name | contact | heading | line | bold | bullet
SAMPLES = [
    {
        "file": "priya_sharma.pdf",
        "blocks": [
            ("name", "PRIYA SHARMA"),
            ("contact", "priya.sharma@example.com | +91 98765 43210 | linkedin.com/in/priya-sharma-dev | github.com/priyasharma-dev"),
            ("contact", "Bengaluru, Karnataka"),
            ("heading", "PROFESSIONAL SUMMARY"),
            ("line", "Final-year computer science student with hands-on experience in machine learning and web development."),
            ("heading", "EDUCATION"),
            ("line", "B.Tech in Computer Science and Engineering | 2021 – 2025"),
            ("line", "Visvesvaraya Technological University, Belagavi | CGPA: 8.9/10"),
            ("line", "Pre-University (Science) – Sri Vidya PU College, Hubballi | 2019 – 2021 | 92%"),
            ("heading", "TECHNICAL SKILLS"),
            ("line", "Languages: Python, Java, SQL, JavaScript"),
            ("line", "Machine Learning: scikit-learn, TensorFlow, Keras, OpenCV, Pandas, NumPy"),
            ("line", "Web & Tools: React, Flask, Git, Docker, MySQL"),
            ("heading", "EXPERIENCE"),
            ("bold", "Data Science Intern | Zenith Analytics | Jun 2024 – Aug 2024"),
            ("bullet", "Built a churn prediction model using scikit-learn that reached 87% accuracy on test data."),
            ("bullet", "Automated data cleaning with Pandas, cutting preparation time by 40%."),
            ("bold", "Web Developer Intern at TechNova Solutions | Jan 2024 – Mar 2024"),
            ("bullet", "Developed responsive pages using React and Tailwind CSS."),
            ("heading", "PROJECTS"),
            ("bold", "Resume Parser | Python, spaCy, Streamlit"),
            ("bullet", "Extracts candidate details from PDF and DOCX resumes."),
            ("bullet", "Stores structured profiles in SQLite."),
            ("bold", "Plant Disease Detection"),
            ("line", "Technologies: Python, TensorFlow, OpenCV"),
            ("bullet", "CNN-based classifier for leaf disease images with 94% test accuracy."),
            ("heading", "CERTIFICATIONS"),
            ("bullet", "AWS Certified Cloud Practitioner – Amazon Web Services"),
            ("bullet", "Google Data Analytics Professional Certificate"),
        ],
        "truth": {
            "name": "Priya Sharma", "email": "priya.sharma@example.com", "phone": "+91 98765 43210",
            "skills": ["Python", "Java", "SQL", "JavaScript", "Machine Learning", "Convolutional Neural Networks",
                       "scikit-learn", "TensorFlow", "Keras", "OpenCV", "Pandas", "NumPy", "React", "Flask",
                       "Git", "Docker", "MySQL", "Tailwind CSS", "Data Preprocessing", "Streamlit", "spaCy",
                       "SQLite", "AWS", "Data Analysis"],
            "n_education": 2, "n_experience": 2, "n_projects": 2, "n_certifications": 2,
        },
    },
    {
        "file": "rahul_verma.docx",
        "blocks": [
            ("name", "Rahul Verma"),
            ("contact", "Pune, Maharashtra"),
            ("contact", "Email: rahul.verma92@example.org   Phone: 9123456780"),
            ("contact", "LinkedIn: https://www.linkedin.com/in/rahulverma   GitHub: https://github.com/rahulv"),
            ("heading", "OBJECTIVE"),
            ("line", "Backend developer with 3 years of experience building REST APIs and cloud services."),
            ("heading", "WORK EXPERIENCE"),
            ("bold", "Senior Software Engineer"),
            ("line", "Brightwave Technologies Pvt. Ltd."),
            ("line", "Mar 2022 – Present"),
            ("bullet", "Designed REST APIs using Django and PostgreSQL serving 50k daily users."),
            ("bullet", "Set up CI/CD pipelines with Jenkins and Docker on AWS."),
            ("bold", "Software Engineer"),
            ("line", "Orbit Systems"),
            ("line", "Jul 2020 – Feb 2022"),
            ("bullet", "Maintained Java microservices and wrote unit tests with JUnit."),
            ("heading", "EDUCATION"),
            ("bold", "Bachelor of Engineering in Information Technology"),
            ("line", "Savitribai Phule Pune University"),
            ("line", "2016 – 2020 | 8.1 CGPA"),
            ("heading", "SKILLS"),
            ("line", "Python, Java, Django, PostgreSQL, Docker, AWS, Jenkins, Git, Linux, REST API, Communication, Teamwork"),
            ("heading", "CERTIFICATIONS"),
            ("line", "Certified Kubernetes Application Developer (CKAD)"),
            ("line", "Microsoft Azure Fundamentals (AZ-900)"),
            ("heading", "PROJECTS"),
            ("bold", "Inventory Management System"),
            ("line", "Built with Django, PostgreSQL and Docker."),
            ("bullet", "Role-based access, REST endpoints, and automated tests."),
        ],
        "truth": {
            "name": "Rahul Verma", "email": "rahul.verma92@example.org", "phone": "9123456780",
            "skills": ["Python", "Java", "Django", "PostgreSQL", "Docker", "AWS", "Jenkins", "Git", "Linux",
                       "REST API", "Communication", "Teamwork", "CI/CD", "JUnit", "Azure", "Kubernetes", "Unit Testing"],
            "n_education": 1, "n_experience": 2, "n_projects": 1, "n_certifications": 2,
        },
    },
    {
        "file": "ananya_rao.pdf",
        "blocks": [
            ("name", "ANANYA RAO"),
            ("contact", "ananya.rao@example.com  |  +91-90000-12345  |  github.com/ananya-rao  |  linkedin.com/in/ananya-rao-ai"),
            ("heading", "CAREER OBJECTIVE"),
            ("line", "AI & ML student seeking an internship to apply NLP and computer vision skills."),
            ("heading", "EDUCATION"),
            ("bold", "Bachelor of Engineering – Artificial Intelligence & Machine Learning"),
            ("line", "Karnataka Institute of Technology, Hubballi"),
            ("line", "2022 – 2026    CGPA: 9.25"),
            ("line", "Pre-University (PCMB), Government PU College, Dharwad | 2020 – 2022 | 95.2%"),
            ("heading", "TECHNICAL SKILLS"),
            ("line", "Programming: Python, C, C++, SQL"),
            ("line", "AI/ML: Machine Learning, Deep Learning, NLP, Computer Vision"),
            ("line", "Libraries: NumPy, Pandas, Matplotlib, scikit-learn, PyTorch, OpenCV, NLTK"),
            ("line", "Tools: Git, GitHub, Jupyter Notebook, Streamlit, VS Code"),
            ("line", "Soft Skills: Problem Solving, Communication"),
            ("heading", "INTERNSHIPS"),
            ("bold", "AI Intern – Lumina Labs | Jun 2025 – Jul 2025"),
            ("bullet", "Built a language translation web app using React and Flask with a public translation API."),
            ("heading", "PROJECTS"),
            ("bold", "Fungal Disease Detection in Plants"),
            ("line", "Tech Stack: Python, OpenCV, scikit-learn"),
            ("bullet", "Leaf segmentation, feature extraction and severity classification."),
            ("bold", "Smart Chatbot for College Queries"),
            ("line", "Technologies: Python, NLTK, Flask"),
            ("bullet", "Intent classification chatbot with 90% accuracy."),
            ("heading", "CERTIFICATIONS"),
            ("bullet", "Deep Learning Specialization – Coursera"),
            ("bullet", "Python for Everybody – University of Michigan"),
            ("heading", "ACHIEVEMENTS"),
            ("bullet", "Ranked 2nd in college hackathon 2025"),
        ],
        "truth": {
            "name": "Ananya Rao", "email": "ananya.rao@example.com", "phone": "+91-90000-12345",
            "skills": ["Python", "C", "C++", "SQL", "Machine Learning", "Deep Learning",
                       "Natural Language Processing", "Computer Vision", "NumPy", "Pandas", "Matplotlib",
                       "scikit-learn", "PyTorch", "OpenCV", "NLTK", "Git", "GitHub", "Jupyter Notebook",
                       "Streamlit", "Problem Solving", "Communication", "React", "Flask", "Feature Extraction"],
            "n_education": 2, "n_experience": 1, "n_projects": 2, "n_certifications": 2,
        },
    },
]


def make_pdf(path: Path, blocks):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 50
    style = {"name": ("Helvetica-Bold", 18), "contact": ("Helvetica", 9), "heading": ("Helvetica-Bold", 12),
             "line": ("Helvetica", 10), "bold": ("Helvetica-Bold", 10), "bullet": ("Helvetica", 10)}
    for kind, text in blocks:
        font, size = style[kind]
        if kind == "heading":
            y -= 8
        if kind == "bullet":
            text = "\u2022 " + text
        c.setFont(font, size)
        # naive wrapping so long bullets wrap like a real resume
        words, line = text.split(), ""
        for w in words:
            if c.stringWidth(line + " " + w, font, size) > width - 100:
                c.drawString(50, y, line.strip()); y -= size + 4
                line = ("   " if kind == "bullet" else "") + w
            else:
                line += " " + w
        c.drawString(50, y, line.strip()); y -= size + 4
    c.save()


def make_docx(path: Path, blocks):
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    for kind, text in blocks:
        if kind == "name":
            r = doc.add_paragraph().add_run(text); r.bold = True; r.font.size = Pt(18)
        elif kind == "heading":
            r = doc.add_paragraph().add_run(text); r.bold = True; r.font.size = Pt(12)
        elif kind == "bold":
            doc.add_paragraph().add_run(text).bold = True
        elif kind == "bullet":
            doc.add_paragraph("\u2022 " + text)
        else:
            doc.add_paragraph(text)
    doc.save(str(path))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for s in SAMPLES:
        path = OUT / s["file"]
        (make_pdf if path.suffix == ".pdf" else make_docx)(path, s["blocks"])
        (OUT / (path.stem + ".truth.json")).write_text(json.dumps(s["truth"], indent=2), encoding="utf-8")
        print("created", path.relative_to(ROOT))


if __name__ == "__main__":
    sys.exit(main())
