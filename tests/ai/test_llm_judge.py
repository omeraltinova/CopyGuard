import pytest

from backend.ai.llm_judge import parse_judge_response


def test_parse_judge_response_accepts_turkish_schema() -> None:
    result = parse_judge_response(
        '{"kategori":"paraphrase","guven":0.82,"aciklama":"Anlam ayni."}'
    )

    assert result.category == "paraphrase"
    assert result.confidence == 0.82
    assert result.explanation == "Anlam ayni."


def test_parse_judge_response_accepts_full_ai_evidence() -> None:
    result = parse_judge_response(
        """
        {
          "kategori":"kelime_kopya",
          "guven":0.91,
          "aciklama":"Birebir pasaj var.",
          "kanitlar":[
            {"tur":"exact","a":"A metninden alinti","b":"B metninden alinti"}
          ]
        }
        """
    )

    assert result.category == "kelime_kopya"
    assert result.evidence[0].kind == "exact"
    assert result.evidence[0].text_a == "A metninden alinti"
    assert result.evidence[0].text_b == "B metninden alinti"


def test_parse_judge_response_rejects_unknown_category() -> None:
    with pytest.raises(ValueError):
        parse_judge_response('{"kategori":"belirsiz","guven":0.5,"aciklama":"-"}')
