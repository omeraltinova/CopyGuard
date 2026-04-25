from pathlib import Path

import fitz
from docx import Document

from backend.core.extraction import extract_text


def test_extract_docx_text_reads_paragraphs_and_tables(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.docx"
    document = Document()
    document.add_paragraph("Bu bir paragraf metnidir.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Tablo"
    table.cell(0, 1).text = "Hücre"
    document.save(file_path)

    text = extract_text(file_path)

    assert "Bu bir paragraf metnidir." in text
    assert "Tablo Hücre" in text


def test_extract_pdf_text_reads_page_text(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "PDF icerigi okunuyor.")
    document.save(file_path)
    document.close()

    text = extract_text(file_path)

    assert "PDF icerigi okunuyor." in text
