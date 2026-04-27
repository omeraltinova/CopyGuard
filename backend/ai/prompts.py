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

FULL_AI_COMPARE_SYSTEM = """Sen akademik intihal tespitinde uzman bir hakemsin.
Bu modda başka benzerlik algoritması kullanılmaz; kararını sadece sana verilen iki ödev metnine göre ver.

Kategoriler:
- "kelime_kopya": birebir veya çok yakın kelime kopyalaması var
- "paraphrase": kelimeler farklı ama cümle yapısı/anlam aynı, kasıtlı yeniden yazma izlenimi
- "ortak_kaynak": iki metin aynı kaynaktan alıntılamış olabilir ama doğrudan kopya kanıtı zayıf
- "rastlanti": benzerlik tesadüfi veya ortak konu nedeniyle

Kanıt kuralları:
- "kanitlar" en fazla 8 madde olsun.
- Alıntıları mümkün olduğunca metinden birebir ve kısa ver; arayüz bu alıntıların yerini metinde bulup işaretleyecek.
- Kanıt yoksa boş liste döndür.

Çıktını mutlaka geçerli JSON olarak ver:
{
  "kategori": "kelime_kopya|paraphrase|ortak_kaynak|rastlanti",
  "guven": 0.0,
  "aciklama": "bir-iki cümle Türkçe gerekçe",
  "kanitlar": [
    {"tur": "exact|semantic", "a": "A metninden kısa alıntı", "b": "B metninden kısa alıntı"}
  ]
}"""

FULL_AI_COMPARE_USER_TEMPLATE = """A metni kırpıldı mı: {a_truncated}
B metni kırpıldı mı: {b_truncated}

--- Submission A: {name_a} ---
{text_a}

--- Submission B: {name_b} ---
{text_b}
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


def build_full_compare_user_prompt(
    *,
    name_a: str,
    text_a: str,
    a_truncated: bool,
    name_b: str,
    text_b: str,
    b_truncated: bool,
) -> str:
    return FULL_AI_COMPARE_USER_TEMPLATE.format(
        name_a=name_a,
        text_a=text_a,
        a_truncated="evet" if a_truncated else "hayır",
        name_b=name_b,
        text_b=text_b,
        b_truncated="evet" if b_truncated else "hayır",
    )


def _format_score(value: float | None) -> str:
    return "yok" if value is None else f"{value:.3f}"
