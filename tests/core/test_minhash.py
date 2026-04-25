from backend.core.minhash import (
    create_minhash,
    deserialize_minhash,
    find_candidate_pairs,
    jaccard_score,
    serialize_minhash,
)
from backend.core.shingling import word_shingles


def test_minhash_roundtrip_preserves_jaccard() -> None:
    signature = create_minhash(word_shingles("bir iki üç dört beş altı yedi"))
    restored = deserialize_minhash(serialize_minhash(signature))
    assert jaccard_score(signature, restored) == 1.0


def test_find_candidate_pairs_returns_suspicious_pairs() -> None:
    signatures = {
        "a": create_minhash(word_shingles("bir iki üç dört beş altı yedi sekiz")),
        "b": create_minhash(word_shingles("bir iki üç dört beş altı yedi dokuz")),
        "c": create_minhash(word_shingles("tamamen farklı başka konu anlatımı burada")),
    }

    pairs = find_candidate_pairs(signatures, lsh_threshold=0.2, pair_threshold=0.2)

    assert pairs
    assert pairs[0].submission_a == "a"
    assert pairs[0].submission_b == "b"
    assert pairs[0].score >= 0.2
