from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from backend.core.normalize import normalize_text


@dataclass(frozen=True)
class WordToken:
    value: str
    start: int
    end: int


def tokenize_with_offsets(text: str) -> list[WordToken]:
    tokens: list[WordToken] = []
    for match in re.finditer(r"\w+", text, flags=re.UNICODE):
        value = normalize_text(match.group(0))
        if value:
            tokens.append(WordToken(value=value, start=match.start(), end=match.end()))
    return tokens


def find_matching_spans(text_a: str, text_b: str, k: int = 5, max_spans: int = 50) -> list[dict[str, int | str]]:
    tokens_a = tokenize_with_offsets(text_a)
    tokens_b = tokenize_with_offsets(text_b)
    shingles_a = _indexed_shingles(tokens_a, k)
    shingles_b = _indexed_shingles(tokens_b, k)
    raw_spans: list[dict[str, int | str]] = []

    for shingle, b_locations in shingles_b.items():
        a_locations = shingles_a.get(shingle)
        if not a_locations:
            continue
        for a_start, a_end in a_locations:
            for b_start, b_end in b_locations:
                raw_spans.append(
                    {
                        "a_start": a_start,
                        "a_end": a_end,
                        "b_start": b_start,
                        "b_end": b_end,
                        "kind": "exact",
                    }
                )
                if len(raw_spans) >= max_spans * 10:
                    return _merge_exact_spans(raw_spans, max_spans=max_spans)

    return _merge_exact_spans(raw_spans, max_spans=max_spans)


def _indexed_shingles(tokens: list[WordToken], k: int) -> dict[tuple[str, ...], list[tuple[int, int]]]:
    indexed: dict[tuple[str, ...], list[tuple[int, int]]] = defaultdict(list)
    for indexes in _window_indexes(len(tokens), k):
        window = tokens[indexes.start : indexes.stop]
        indexed[tuple(token.value for token in window)].append((window[0].start, window[-1].end))
    return dict(indexed)


def _window_indexes(length: int, k: int) -> Iterable[range]:
    if k < 1 or length == 0:
        return []
    if length < k:
        return [range(0, length)]
    return [range(index, index + k) for index in range(length - k + 1)]


def _merge_exact_spans(
    spans: list[dict[str, int | str]],
    max_spans: int,
) -> list[dict[str, int | str]]:
    if not spans:
        return []

    sorted_spans = sorted(
        spans,
        key=lambda span: (
            int(span["a_start"]),
            int(span["b_start"]),
            int(span["a_end"]),
            int(span["b_end"]),
        ),
    )
    merged: list[dict[str, int | str]] = []

    for span in sorted_spans:
        current = merged[-1] if merged else None
        if current is not None and _can_merge(current, span):
            current["a_end"] = max(int(current["a_end"]), int(span["a_end"]))
            current["b_end"] = max(int(current["b_end"]), int(span["b_end"]))
            continue

        merged.append(dict(span))
        if len(merged) >= max_spans:
            break

    return merged


def _can_merge(left: dict[str, int | str], right: dict[str, int | str]) -> bool:
    return (
        int(right["a_start"]) <= int(left["a_end"]) + 1
        and int(right["b_start"]) <= int(left["b_end"]) + 1
    )
