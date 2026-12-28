"""Stage 1: read PDF / DOCX files and return raw text (+ hyperlinks)."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, List, Optional, Union

from src.config import MAX_FILE_MB, SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


class ResumeParsingError(Exception):
    """Raised when a resume cannot be read or parsed."""


@dataclass
class ExtractedDocument:
    text: str
    links: List[str] = field(default_factory=list)
    page_count: int = 1


def _read_bytes(source: Union[str, Path, BinaryIO], filename: Optional[str]):
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise ResumeParsingError(f"File not found: {path}")
        return path.read_bytes(), filename or path.name
    data = source.getvalue() if hasattr(source, "getvalue") else source.read()
    name = filename or getattr(source, "name", None)
    if not name:
        raise ResumeParsingError("A filename is required to detect the file type.")
    return data, Path(name).name


def extract_document(source: Union[str, Path, BinaryIO], filename: Optional[str] = None) -> ExtractedDocument:
    """Extract text from a PDF or DOCX (path or file-like object)."""
    data, name = _read_bytes(source, filename)
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        hint = " Please convert legacy .doc files to .docx." if ext == ".doc" else ""
        raise ResumeParsingError(f"Unsupported file type '{ext}'. Upload a PDF or DOCX.{hint}")
    if len(data) == 0:
        raise ResumeParsingError("The file is empty.")
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise ResumeParsingError(f"File is larger than {MAX_FILE_MB} MB.")
    try:
        return _extract_pdf(data) if ext == ".pdf" else _extract_docx(data)
    except ResumeParsingError:
        raise
    except Exception as exc:  # corrupted / encrypted files etc.
        logger.warning("Failed to read %s: %s", name, exc)
        raise ResumeParsingError(f"Could not read '{name}': {exc}") from exc


def extract_text(source: Union[str, Path, BinaryIO], filename: Optional[str] = None) -> str:
    return extract_document(source, filename).text


# ------------------------------------------------------------------ PDF
def _extract_pdf(data: bytes) -> ExtractedDocument:
    import pdfplumber

    pages, links = [], []
    with pdfplumber.open(BytesIO(data)) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text(x_tolerance=2, y_tolerance=3) or "")
            for h in getattr(page, "hyperlinks", None) or []:
                if h.get("uri"):
                    links.append(h["uri"])
        count = len(pdf.pages)
    text = "\n".join(pages)
    if not text.strip():                       # fallback extractor
        try:
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(data))
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception:
            text = ""
    return ExtractedDocument(text=text, links=links, page_count=count)


# ------------------------------------------------------------------ DOCX
def _extract_docx(data: bytes) -> ExtractedDocument:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(BytesIO(data))
    lines: List[str] = []

    for section in doc.sections:               # contact info is often in the page header
        for p in section.header.paragraphs:
            if p.text.strip():
                lines.append(p.text)

    for child in doc.element.body.iterchildren():   # keep paragraphs/tables in document order
        tag = child.tag.split("}")[-1]
        if tag == "p":
            lines.append(Paragraph(child, doc).text)
        elif tag == "tbl":
            for row in Table(child, doc).rows:
                seen = []
                for cell in row.cells:
                    if any(cell._tc is s for s in seen):    # merged cells repeat
                        continue
                    seen.append(cell._tc)
                    lines.extend(p.text for p in cell.paragraphs)

    links = []
    try:
        for rel in doc.part.rels.values():
            if "hyperlink" in rel.reltype and rel.is_external:
                links.append(rel.target_ref)
    except Exception:
        pass
    return ExtractedDocument(text="\n".join(lines), links=links)
