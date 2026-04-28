from __future__ import annotations

from pathlib import Path

import fitz
from docx import Document
from pptx import Presentation

SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".pptx", ".md", ".txt"}


def should_skip_file(filename: str | Path) -> bool:
    name = Path(filename).name
    return name.startswith(".") or name.startswith("~$")


def extract_text(file_path: str | Path) -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix == ".pptx":
        return extract_pptx_text(path)
    if suffix in {".md", ".txt"}:
        return extract_plain_text(path)

    raise ValueError("Desteklenmeyen dosya formatı. .docx, .pdf, .pptx, .md veya .txt kabul edilir.")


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
            text = _best_pdf_page_text(page)
            if text:
                parts.append(text)

    return "\n".join(parts)


def _best_pdf_page_text(page) -> str:
    plain = page.get_text("text").strip()
    blocks = _pdf_blocks_text(page)
    if not blocks:
        return plain

    # PyMuPDF's plain text can interleave multi-column pages. Blocks preserve
    # x/y positions, so prefer them when they recover at least as much text.
    if len(blocks) >= int(len(plain) * 0.95):
        return blocks
    return plain


def _pdf_blocks_text(page) -> str:
    blocks: list[tuple[float, float, str]] = []
    for block in page.get_text("blocks"):
        if len(block) < 5:
            continue
        x0, y0, _x1, _y1, text = block[:5]
        cleaned = " ".join(str(text).split())
        if cleaned:
            blocks.append((float(y0), float(x0), cleaned))
    blocks.sort(key=lambda item: (round(item[0] / 8), item[1]))
    return "\n".join(text for _, _, text in blocks)


def extract_pptx_text(file_path: str | Path) -> str:
    presentation = Presentation(str(file_path))
    parts: list[str] = []

    for slide in presentation.slides:
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text.strip()
                if text:
                    parts.append(text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        parts.append(" ".join(cells))

        if getattr(slide, "has_notes_slide", False):
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(notes)

    return "\n".join(parts)


def extract_plain_text(file_path: str | Path) -> str:
    return Path(file_path).read_text(encoding="utf-8")
