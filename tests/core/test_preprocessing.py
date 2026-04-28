from backend.core.preprocessing import clean_extracted_text, remove_common_boilerplate


def test_clean_extracted_text_removes_cover_page_block() -> None:
    text = """
Üniversite Ödevi
Hazırlayan: Ayşe Kaya
Ders: Yapay Zeka

Giriş
Bu bölüm gerçek ödev içeriğidir.
"""

    cleaned = clean_extracted_text(text)

    assert "Hazırlayan" not in cleaned
    assert "Bu bölüm gerçek ödev içeriğidir." in cleaned


def test_clean_extracted_text_strips_bibliography_tail() -> None:
    text = """
Ana metin burada yer alır.

Kaynakça
[1] Bir kaynak
"""

    cleaned = clean_extracted_text(text)

    assert "Ana metin" in cleaned
    assert "Bir kaynak" not in cleaned


def test_clean_extracted_text_repairs_hyphenated_line_breaks_and_page_artifacts() -> None:
    text = """
Bu cümlede algo-
ritma kelimesi bölünmüş.
Sayfa 2
Page 3 of 5
42
Son satır.
"""

    cleaned = clean_extracted_text(text)

    assert "algoritma" in cleaned
    assert "Sayfa 2" not in cleaned
    assert "Page 3 of 5" not in cleaned
    assert "42" not in cleaned
    assert "Son satır." in cleaned


def test_remove_common_boilerplate_removes_lines_shared_by_most_documents() -> None:
    common = "Bu ödev Yapay Zeka dersi kapsamında hazırlanmıştır."
    texts = [
        f"{common}\nÖğrenci A özgün paragrafı.",
        f"{common}\nÖğrenci B özgün paragrafı.",
        f"{common}\nÖğrenci C özgün paragrafı.",
    ]

    cleaned = remove_common_boilerplate(texts)

    assert all(common not in text for text in cleaned)
    assert "Öğrenci A özgün paragrafı." in cleaned[0]
    assert "Öğrenci B özgün paragrafı." in cleaned[1]
    assert "Öğrenci C özgün paragrafı." in cleaned[2]


def test_remove_common_boilerplate_keeps_two_document_matches() -> None:
    common = "Bu satır iki dosyada ortak olsa da kopya sinyali olabilir."
    texts = [f"{common}\nA", f"{common}\nB"]

    cleaned = remove_common_boilerplate(texts)

    assert cleaned == texts
