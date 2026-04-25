from pathlib import Path

from docx import Document

from backend.core.cli import analyze_folder


def test_analyze_folder_returns_candidate_pairs(tmp_path: Path) -> None:
    repeated_text = " ".join(["Bu bölüm algoritma analizi için temel kavramları açıklar"] * 8)
    other_text = " ".join(["Bu bölüm algoritma analizi için temel kavramları açıklar"] * 7)

    _write_docx(tmp_path / "ogrenci-a.docx", repeated_text)
    _write_docx(tmp_path / "ogrenci-b.docx", other_text)

    result = analyze_folder(tmp_path)

    assert result["document_count"] == 2
    assert result["pair_count"] == 1
    assert result["pairs"][0]["minhash_score"] >= 0.2
    assert result["pairs"][0]["matched_spans"]


def _write_docx(path: Path, text: str) -> None:
    document = Document()
    document.add_paragraph(text)
    document.save(path)
