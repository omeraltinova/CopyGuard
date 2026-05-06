"""Seed database with test courses, assignments, submissions and run MinHash analysis.

Usage:  uv run python seed_test_data.py  (backend kapaliyken calistir)
Sonra:  uv run python -m backend.main     (UI'dan gormek icin)
"""

import asyncio
from pathlib import Path
from uuid import uuid4

from backend.config import get_config
from backend.core.extraction import extract_text
from backend.core.minhash import create_minhash, serialize_minhash
from backend.core.normalize import normalize_text
from backend.core.shingling import word_shingles
from backend.db.models import Assignment, Course, Submission
from backend.db.session import get_session_factory, init_database

SAMPLE_DIR = Path(__file__).resolve().parent / "materials" / "sample-assignments"

# Her odev: baslik + (dosya -> ogrenci adi) eslemesi
ASSIGNMENTS: list[tuple[str, dict[str, str]]] = [
    (
        "Yapay Zeka ve Veri Yapilari",
        {
            "yapay_zeka_original.docx":   "Ahmet Yilmaz",
            "yapay_zeka_kopya.docx":      "Mehmet Demir",
            "yapay_zeka_paraphrase.docx": "Elif Arslan",
            "yapay_zeka_kismi.docx":      "Can Yildiz",
            "veri_yapilari.docx":         "Ayse Kaya",
            "algoritma_bagimsiz.docx":    "Mert Yildirim",
        },
    ),
    (
        "Iklim Degisikligi Arastirmasi",
        {
            "iklim_degisikligi_original.docx":     "Zeynep Sahin",
            "iklim_degisikligi_kopya.docx":        "Cem Aksoy",
            "iklim_degisikligi_ortak_kaynak.docx": "Pinar Demir",
        },
    ),
]


async def _add_submissions(session, assignment_id: str, files: dict[str, str], upload_dir: Path) -> None:
    upload_dir.mkdir(parents=True, exist_ok=True)
    for filename, student in files.items():
        src = SAMPLE_DIR / filename
        if not src.exists():
            print(f"  [!] {filename} bulunamadi, atlaniyor")
            continue

        sid = str(uuid4())
        dest = upload_dir / f"{sid}_{filename}"
        dest.write_bytes(src.read_bytes())

        text = extract_text(dest)
        norm = normalize_text(text)
        shingles = word_shingles(norm)
        sig = serialize_minhash(create_minhash(shingles)) if shingles else None

        session.add(
            Submission(
                id=sid,
                assignment_id=assignment_id,
                student_name=student,
                filename=filename,
                file_path=str(dest),
                extracted_text=text,
                minhash_signature=sig,
            )
        )
        print(f"  + {filename} -> {student}")


async def seed() -> None:
    print("Veritabani hazirlaniyor...")
    await init_database()
    factory = get_session_factory()
    config = get_config()

    async with factory() as session:
        course = Course(id=str(uuid4()), name="Test Dersi")
        session.add(course)
        await session.commit()
        print(f"Ders: {course.name} ({course.id[:8]}...)")

        from backend.pipeline.orchestrator import run_analysis

        for title, files in ASSIGNMENTS:
            assignment = Assignment(
                id=str(uuid4()),
                course_id=course.id,
                title=title,
                status="draft",
                progress=0.0,
            )
            session.add(assignment)
            await session.commit()
            print(f"\nOdev: {assignment.title} ({assignment.id[:8]}...)")

            await _add_submissions(
                session,
                assignment.id,
                files,
                config.uploads_dir / assignment.id,
            )
            await session.commit()

            print(f"  ... analiz baslatiliyor ({len(files)} dosya)")
            await run_analysis(assignment.id)
            print("  ... analiz tamamlandi")

    print("\nTum odevler hazirlandi.")
    print("UI: http://127.0.0.1:8000")
    print("  -> Test Dersi altindaki iki odevi acip supheli ciftleri inceleyebilirsin.")


if __name__ == "__main__":
    asyncio.run(seed())
