"""Reads PRD documents from various sources into plain text."""
from __future__ import annotations
import re
import zipfile
from pathlib import Path


def read_document(source: str) -> str:
    """Read a document from a file path or raw text string."""
    path = Path(source)
    if path.exists():
        suffix = path.suffix.lower()
        if suffix == ".docx":
            return _read_docx(path)
        elif suffix == ".pdf":
            return _read_pdf(path)
        elif suffix in (".md", ".txt", ".rst"):
            return path.read_text(encoding="utf-8")
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
    # Treat as raw text if not a path
    return source


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        with z.open("word/document.xml") as f:
            xml = f.read().decode("utf-8")
    # Strip XML tags, collapse whitespace
    text = re.sub(r"<[^>]+>", " ", xml)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _read_pdf(path: Path) -> str:
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
        return "\n\n".join(pages)
    except ImportError:
        raise ImportError(
            "pdfplumber required for PDF support: pip install pdfplumber"
        )
