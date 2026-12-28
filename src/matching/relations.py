"""Skill relationships used for fair matching.

IMPLIES  : having the key skill fully satisfies each listed (more generic) skill.
RELATED  : skills in the same group are partially interchangeable (50 % credit).
"""
from typing import Dict, List, Set

_DL = ["Machine Learning", "Deep Learning", "Neural Networks"]
IMPLIES: Dict[str, List[str]] = {
    "scikit-learn": ["Machine Learning"], "XGBoost": ["Machine Learning"],
    "TensorFlow": _DL, "PyTorch": _DL, "Keras": _DL,
    "Convolutional Neural Networks": _DL, "Deep Learning": ["Machine Learning", "Neural Networks"],
    "Neural Networks": ["Machine Learning"],
    "OpenCV": ["Computer Vision", "Image Processing"], "Image Segmentation": ["Computer Vision", "Image Processing"],
    "YOLO": ["Computer Vision", "Deep Learning"],
    "NLTK": ["Natural Language Processing"], "spaCy": ["Natural Language Processing"],
    "Hugging Face": ["Natural Language Processing", "Deep Learning"],
    "LangChain": ["Large Language Models", "Generative AI"],
    "Large Language Models": ["Generative AI", "Natural Language Processing"],
    "Retrieval-Augmented Generation": ["Generative AI", "Large Language Models"],
    "Prompt Engineering": ["Generative AI"],
    "Pandas": ["Data Analysis", "Data Preprocessing"], "NumPy": ["Data Analysis"],
    "Matplotlib": ["Data Visualization"], "Seaborn": ["Data Visualization"], "Plotly": ["Data Visualization"],
    "Power BI": ["Data Visualization", "Data Analysis"], "Tableau": ["Data Visualization", "Data Analysis"],
    "MySQL": ["SQL"], "PostgreSQL": ["SQL"], "SQLite": ["SQL"], "SQL Server": ["SQL"], "Oracle": ["SQL"],
    "Flask": ["REST API"], "FastAPI": ["REST API"], "Spring Boot": ["Java", "REST API"],
    "React": ["JavaScript", "HTML", "CSS"], "Angular": ["JavaScript", "TypeScript", "HTML", "CSS"],
    "Vue.js": ["JavaScript"], "Node.js": ["JavaScript"], "jQuery": ["JavaScript"], "TypeScript": ["JavaScript"],
    "Tailwind CSS": ["CSS"], "Bootstrap": ["CSS", "HTML"],
    "GitHub": ["Git"], "GitLab": ["Git"], "Jenkins": ["CI/CD"],
    "Pytest": ["Unit Testing"], "JUnit": ["Unit Testing"],
}

RELATED_GROUPS: List[Set[str]] = [
    {"TensorFlow", "PyTorch", "Keras"}, {"MySQL", "PostgreSQL", "SQL Server", "SQLite", "Oracle"},
    {"React", "Angular", "Vue.js"}, {"Django", "Flask", "FastAPI"}, {"AWS", "Azure", "GCP"},
    {"Power BI", "Tableau"}, {"Matplotlib", "Seaborn", "Plotly"}, {"Java", "C#", "Kotlin"},
    {"C", "C++"}, {"Docker", "Kubernetes"}, {"NLTK", "spaCy"}, {"Pytest", "JUnit", "Selenium"},
    {"Git", "GitHub", "GitLab"}, {"JavaScript", "TypeScript"}, {"MongoDB", "Redis", "Firebase"},
]

_IMPLIES_L = {k.lower(): [v.lower() for v in vals] for k, vals in IMPLIES.items()}
_GROUPS_L = [{s.lower() for s in g} for g in RELATED_GROUPS]


def implied_by(required: str, have: Set[str]):
    """Return the candidate skill (lower-case) that implies `required`, or None."""
    req = required.lower()
    for skill in sorted(have):
        if req in _IMPLIES_L.get(skill, ()):
            return skill
    return None


def related_to(required: str, have: Set[str]):
    """Return a candidate skill (lower-case) in the same group as `required`, or None."""
    req = required.lower()
    for group in _GROUPS_L:
        if req in group:
            for skill in sorted(have):
                if skill in group and skill != req:
                    return skill
    return None
