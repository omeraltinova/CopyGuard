from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from backend.core.cli import analyze_folder
from backend.eval.metrics import pair_metrics
from backend.eval.synthetic import GROUND_TRUTH, sample_directory


def run_benchmark(folder: Path, threshold: float = 0.2) -> dict:
    result = analyze_folder(folder)
    predicted = {
        (pair["submission_a"]["id"], pair["submission_b"]["id"])
        for pair in result["pairs"]
        if pair["minhash_score"] >= threshold
    }
    metrics = pair_metrics(predicted, GROUND_TRUTH)
    return {
        "document_count": result["document_count"],
        "threshold": threshold,
        "predicted_pairs": sorted([list(pair) for pair in predicted]),
        "ground_truth_pairs": sorted([list(pair) for pair in GROUND_TRUTH]),
        "metrics": asdict(metrics),
    }


def format_markdown(report: dict) -> str:
    metrics = report["metrics"]
    lines = [
        "# Benchmark Sonucu",
        "",
        f"- Dokuman sayisi: {report['document_count']}",
        f"- MinHash esigi: {report['threshold']}",
        "",
        "| precision | recall | F1 | TP | FP | FN |",
        "|---:|---:|---:|---:|---:|---:|",
        (
            f"| {metrics['precision']:.3f} | {metrics['recall']:.3f} | {metrics['f1']:.3f} | "
            f"{metrics['true_positive']} | {metrics['false_positive']} | {metrics['false_negative']} |"
        ),
        "",
        "## Tahmin Edilen Ciftler",
    ]
    lines.extend(f"- `{left}` <-> `{right}`" for left, right in report["predicted_pairs"])
    lines.extend(["", "## Ground Truth"])
    lines.extend(f"- `{left}` <-> `{right}`" for left, right in report["ground_truth_pairs"])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=sample_directory())
    parser.add_argument("--threshold", type=float, default=0.2)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    report = run_benchmark(args.folder, args.threshold)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(report))


if __name__ == "__main__":
    main()
