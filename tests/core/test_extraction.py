from pathlib import Path

import fitz
from docx import Document
from pptx import Presentation
from pptx.util import Inches

from backend.core.extraction import extract_text, should_skip_file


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


def test_skip_hidden_and_lock_files() -> None:
    assert should_skip_file(".DS_Store")
    assert should_skip_file("~$odev.docx")
    assert not should_skip_file("odev.docx")


def test_extract_pptx_text_reads_slide_text_and_tables(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = "Sunum Başlığı"
    textbox = slide.shapes.add_textbox(Inches(1), Inches(1.5), Inches(4), Inches(1))
    textbox.text = "Slayt içeriği okunuyor."
    table = slide.shapes.add_table(1, 2, Inches(1), Inches(2.5), Inches(4), Inches(1)).table
    table.cell(0, 0).text = "Tablo"
    table.cell(0, 1).text = "Hücre"
    presentation.save(file_path)

    text = extract_text(file_path)

    assert "Sunum Başlığı" in text
    assert "Slayt içeriği okunuyor." in text
    assert "Tablo Hücre" in text


def test_extract_plain_text_reads_markdown_and_txt(tmp_path: Path) -> None:
    markdown_path = tmp_path / "sample.md"
    txt_path = tmp_path / "sample.txt"
    markdown_path.write_text("# Başlık\nMarkdown içeriği", encoding="utf-8")
    txt_path.write_text("Düz metin içeriği", encoding="utf-8")

    assert "Markdown içeriği" in extract_text(markdown_path)
    assert "Düz metin içeriği" in extract_text(txt_path)
