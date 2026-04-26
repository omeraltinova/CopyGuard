from __future__ import annotations

JUDGE_SYSTEM = """Sen akademik intihal tespitinde uzman bir hakemsin.
Sana iki ödevden alınmış metin parçaları verilecek. Bu iki metni karşılaştırıp
aşağıdaki kategorilerden birine sınıflandır:

- "kelime_kopya": birebir veya çok yakın kelime kopyalaması var
- "paraphrase": kelimeler farklı ama cümle yapısı/anlam aynı, kasıtlı yeniden yazma izlenimi
- "ortak_kaynak": iki metin aynı kaynaktan alıntılamış olabilir ama doğrudan kopya kanıtı zayıf
- "rastlanti": benzerlik tesadüfi veya ortak konu nedeniyle

Çıktını mutlaka geçerli JSON olarak ver:
{
  "kategori": "kelime_kopya|paraphrase|ortak_kaynak|rastlanti",
  "guven": 0.0,
  "aciklama": "bir-iki cümle Türkçe gerekçe"
}"""


JUDGE_USER_TEMPLATE = """MinHash benzerliği: {minhash_score}
Embedding benzerliği: {embedding_score}

--- Submission A ---
{text_a}

--- Submission B ---
{text_b}

--- Eşleşen pasajlar ---
{matched_excerpts}
"""


def build_judge_user_prompt(
    text_a: str,
    text_b: str,
    matched_excerpts: str,
    minhash_score: float | None,
    embedding_score: float | None,
) -> str:
    return JUDGE_USER_TEMPLATE.format(
        minhash_score=_format_score(minhash_score),
        embedding_score=_format_score(embedding_score),
        text_a=text_a,
        text_b=text_b,
        matched_excerpts=matched_excerpts or "Yok",
    )


def _format_score(value: float | None) -> str:
    return "yok" if value is None else f"{value:.3f}"
