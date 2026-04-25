from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Iterable

import numpy as np
from datasketch import MinHash, MinHashLSH

DEFAULT_NUM_PERM = 128


@dataclass(frozen=True)
class CandidatePair:
    submission_a: str
    submission_b: str
    score: float


def create_minhash(shingles: Iterable[str], num_perm: int = DEFAULT_NUM_PERM) -> MinHash:
    minhash = MinHash(num_perm=num_perm)
    for shingle in sorted(set(shingles)):
        minhash.update(shingle.encode("utf-8"))
    return minhash


def serialize_minhash(minhash: MinHash) -> bytes:
    buffer = BytesIO()
    np.save(buffer, minhash.hashvalues.astype(np.uint64), allow_pickle=False)
    return buffer.getvalue()


def deserialize_minhash(data: bytes) -> MinHash:
    buffer = BytesIO(data)
    hashvalues = np.load(buffer, allow_pickle=False)
    return MinHash(num_perm=len(hashvalues), hashvalues=hashvalues)


def jaccard_score(left: MinHash, right: MinHash) -> float:
    return float(left.jaccard(right))


def find_candidate_pairs(
    signatures: dict[str, MinHash],
    lsh_threshold: float = 0.5,
    pair_threshold: float = 0.2,
    num_perm: int = DEFAULT_NUM_PERM,
) -> list[CandidatePair]:
    if not signatures:
        return []

    lsh = MinHashLSH(threshold=lsh_threshold, num_perm=num_perm)
    for submission_id, signature in signatures.items():
        lsh.insert(submission_id, signature)

    pairs: dict[tuple[str, str], CandidatePair] = {}
    for submission_id, signature in signatures.items():
        for other_id in lsh.query(signature):
            if other_id == submission_id:
                continue
            left, right = sorted((submission_id, other_id))
            pair_key = (left, right)
            if pair_key in pairs:
                continue
            score = jaccard_score(signatures[left], signatures[right])
            if score >= pair_threshold:
                pairs[pair_key] = CandidatePair(left, right, score)

    return sorted(pairs.values(), key=lambda pair: pair.score, reverse=True)
