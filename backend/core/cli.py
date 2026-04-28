from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.core.extraction import SUPPORTED_EXTENSIONS, extract_text, should_skip_file
from backend.core.matcher import find_matching_spans
from backend.core.minhash import create_minhash, find_candidate_pairs
from backend.core.normalize import normalize_text
from backend.core.preprocessing import clean_corpus_texts
from backend.core.shingling import word_shingles


@dataclass(frozen=True)
class SubmissionDocument:
    id: str
    filename: str
    text: str
    normalized_text: str


def analyze_folder(folder_path: str | Path, k: int = 5) -> dict[str, object]:
    folder = Path(folder_path)
    if not folder.is_dir():
        raise ValueError("Geçerli bir klasör yolu verilmelidir.")

    documents = _load_documents(folder)
    signatures = {
        document.id: create_minhash(word_shingles(document.normalized_text, k=k))
        for document in documents
    }
    document_map = {document.id: document for document in documents}
    candidates = find_candidate_pairs(signatures, lsh_threshold=0.2, pair_threshold=0.2)

    pairs = []
    for candidate in candidates:
        document_a = document_map[candidate.submission_a]
        document_b = document_map[candidate.submission_b]
        pairs.append(
            {
                "submission_a": asdict(document_a),
                "submission_b": asdict(document_b),
                "minhash_score": candidate.score,
                "matched_spans": find_matching_spans(document_a.text, document_b.text, k=k),
            }
        )

    return {
        "document_count": len(documents),
        "pair_count": len(pairs),
        "pairs": pairs,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    result = analyze_folder(args.folder, k=args.k)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def _load_documents(folder: Path) -> list[SubmissionDocument]:
    raw_documents: list[tuple[Path, str]] = []

    for file_path in sorted(folder.iterdir()):
        if (
            not file_path.is_file()
            or should_skip_file(file_path)
            or file_path.suffix.lower() not in SUPPORTED_EXTENSIONS
        ):
            continue
        text = extract_text(file_path)
        if len(text.strip()) < 100:
            continue
        raw_documents.append((file_path, text))

    documents: list[SubmissionDocument] = []
    for (file_path, _), text in zip(
        raw_documents, clean_corpus_texts([text for _, text in raw_documents]), strict=True
    ):
        documents.append(
            SubmissionDocument(
                id=file_path.stem,
                filename=file_path.name,
                text=text,
                normalized_text=normalize_text(text),
            )
        )

    return documents


if __name__ == "__main__":
    main()
