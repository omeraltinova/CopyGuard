from __future__ import annotations


def word_shingles(text: str, k: int = 5) -> set[str]:
    if k < 1:
        raise ValueError("Shingle boyutu en az 1 olmalıdır.")

    words = text.split()
    if not words:
        return set()
    if len(words) < k:
        return {" ".join(words)}

    return {" ".join(words[index : index + k]) for index in range(len(words) - k + 1)}
