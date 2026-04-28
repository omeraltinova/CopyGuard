from __future__ import annotations

from pathlib import Path

import fitz
from docx import Document

SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".md", ".txt"}


def extract_text(file_path: str | Path) -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix in {".md", ".txt"}:
        return extract_plain_text(path)

    raise ValueError("Desteklenmeyen dosya formatı. .docx, .pdf, .md veya .txt kabul edilir.")


def extract_docx_text(file_path: str | Path) -> str:
    document = Document(str(file_path))
    parts: list[str] = []

    parts.extend(paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip())

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" ".join(cells))

    return "\n".join(parts)


def extract_pdf_text(file_path: str | Path) -> str:
    parts: list[str] = []

    with fitz.open(file_path) as document:
        for page in document:
            text = page.get_text("text").strip()
            if text:
                parts.append(text)

    return "\n".join(parts)


def extract_plain_text(file_path: str | Path) -> str:
    return Path(file_path).read_text(encoding="utf-8")
