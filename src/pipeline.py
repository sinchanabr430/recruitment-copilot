"""Orchestrates the full resume -> structured profile pipeline."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import BinaryIO, List, Optional, Union

from src.config import MIN_TEXT_CHARS, SUPPORTED_EXTENSIONS
from src.models.profile import CandidateProfile
from src.parsing.certifications import parse_certifications
from src.parsing.cleaner import clean_text
from src.parsing.common import total_experience_years
from src.parsing.contact import extract_contact
from src.parsing.education import parse_education
from src.parsing.experience import parse_experience
from src.parsing.extractor import ResumeParsingError, extract_document
from src.parsing.projects import parse_projects
from src.parsing.sectioner import split_sections
from src.parsing.skills import get_skill_extractor

logger = logging.getLogger(__name__)
__all__ = ["parse_resume", "parse_folder", "ResumeParsingError"]


def parse_resume(source: Union[str, Path, BinaryIO], filename: Optional[str] = None) -> CandidateProfile:
    """Parse one PDF/DOCX resume into a CandidateProfile."""
    doc = extract_document(source, filename)
    text = clean_text(doc.text)
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeParsingError(
            "No readable text found. The file may be a scanned image (OCR is not supported in Milestone 1).")

    name = filename or (Path(source).name if isinstance(source, (str, Path)) else getattr(source, "name", None))
    sections = split_sections(text)
    warnings: List[str] = []

    contact = extract_contact(text, sections.get("header", ""), doc.links)
    # drop URLs / e-mails first so "github.com/x" is not mistaken for the skill "GitHub"
    body = "\n".join(v for k, v in sections.items() if k != "header") if len(sections) > 1 else text
    skill_text = re.sub(r"\S*(?:@|://|linkedin\.com|github\.com)\S*", " ", body)
    skills, by_category, additional = get_skill_extractor().extract(skill_text, sections.get("skills", ""))
    education = parse_education(sections.get("education", ""))
    experience = parse_experience(sections.get("experience", ""))
    projects = parse_projects(sections.get("projects", ""))
    certifications = parse_certifications(sections.get("certifications", ""))
    summary = " ".join(sections.get("summary", "").split())[:600] or None

    for label, value in (("name", contact["name"]), ("email", contact["email"]), ("phone", contact["phone"]),
                         ("skills", skills), ("education", education)):
        if not value:
            warnings.append(f"Could not extract {label}.")
    if not experience and not projects:
        warnings.append("No experience or projects section detected.")

    profile = CandidateProfile(
        **contact,
        summary=summary,
        skills=skills,
        skill_categories=by_category,
        additional_skills=additional,
        education=education,
        experience=experience,
        projects=projects,
        certifications=certifications,
        total_experience_years=total_experience_years([e.duration for e in experience]),
        source_file=Path(name).name if name else None,
        warnings=warnings,
    )
    profile.compute_completeness()
    logger.info("Parsed %s (completeness %.0f%%)", profile.source_file, profile.completeness * 100)
    return profile


def parse_folder(folder: Union[str, Path]) -> List[CandidateProfile]:
    """Parse every supported resume in a folder; failures are logged, not raised."""
    profiles = []
    for path in sorted(Path(folder).iterdir()):
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            try:
                profiles.append(parse_resume(path))
            except ResumeParsingError as exc:
                logger.error("Skipping %s: %s", path.name, exc)
    return profiles
