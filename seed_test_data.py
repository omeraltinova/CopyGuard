"""Seed database with test course, assignment, submissions and run MinHash analysis.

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

SAMPLE_DIR = Path(__file__).resolve().parent / "ornek-odevler"

STUDENTS = {
    "yapay_zeka_original.docx": "Ahmet Yilmaz",
    "yapay_zeka_kopya.docx": "Mehmet Demir",
    "veri_yapilari.docx": "Ayse Kaya",
}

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

        assignment = Assignment(
            id=str(uuid4()),
            course_id=course.id,
            title="Yapay Zeka ve Veri Yapilari",
            status="draft",
            progress=0.0,
        )
        session.add(assignment)
        await session.commit()
        print(f"Odev: {assignment.title} ({assignment.id[:8]}...)")

        upload_dir = config.uploads_dir / assignment.id
        upload_dir.mkdir(parents=True, exist_ok=True)

        for filename in ["yapay_zeka_original.docx", "yapay_zeka_kopya.docx", "veri_yapilari.docx"]:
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

            session.add(Submission(
                id=sid,
                assignment_id=assignment.id,
                student_name=STUDENTS.get(filename, "Bilinmeyen"),
                filename=filename,
                file_path=str(dest),
                extracted_text=text,
                minhash_signature=sig,
            ))
            print(f"  + {filename} -> {STUDENTS.get(filename)}")

        await session.commit()
        print(f"\n3 dosya yuklendi. Simdi analiz baslatiliyor...\n")

        # run analysis inline (same logic as orchestrator)
        from backend.pipeline.orchestrator import run_analysis
        await run_analysis(assignment.id)

        print(f"Analiz tamamlandi!")
        print(f"UI: http://127.0.0.1:8000")
        print(f"  Test Dersi -> Yapay Zeka ve Veri Yapilari -> 1 supheli cift gormelisiniz.")

if __name__ == "__main__":
    asyncio.run(seed())
