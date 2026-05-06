from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = PROJECT_ROOT / "materials" / "sample-assignments"

GROUND_TRUTH: set[tuple[str, str]] = {
    ("yapay_zeka_original", "yapay_zeka_kopya"),
    ("yapay_zeka_original", "yapay_zeka_kismi"),
    ("yapay_zeka_original", "yapay_zeka_paraphrase"),
    ("iklim_degisikligi_original", "iklim_degisikligi_kopya"),
}


def sample_directory() -> Path:
    return SAMPLE_DIR
