import pytest

from backend.ai.llm_judge import parse_judge_response


def test_parse_judge_response_accepts_turkish_schema() -> None:
    result = parse_judge_response(
        '{"kategori":"paraphrase","guven":0.82,"aciklama":"Anlam ayni."}'
    )

    assert result.category == "paraphrase"
    assert result.confidence == 0.82
    assert result.explanation == "Anlam ayni."


def test_parse_judge_response_rejects_unknown_category() -> None:
    with pytest.raises(ValueError):
        parse_judge_response('{"kategori":"belirsiz","guven":0.5,"aciklama":"-"}')
