"""Seed one demo course, one ödev, and sample submissions for UI testing (preview, bulk select).

Run while the backend is stopped (same DB file as the app):
  uv run python scripts/seed_demo_ders.py
or:
  .venv/bin/python scripts/seed_demo_ders.py

Then start the app and open http://127.0.0.1:8000 — pick \"Demo Ders (AI)\" and the demo ödev.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from uuid import uuid4

from backend.config import get_config
from backend.core.extraction import extract_text
from backend.core.minhash import create_minhash, serialize_minhash
from backend.core.normalize import normalize_text
from backend.core.preprocessing import clean_corpus_texts
from backend.core.sections import detect_sections
from backend.core.shingling import word_shingles
from backend.db.models import Assignment, Course, Submission
from backend.db.session import get_session_factory, init_database

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "materials" / "sample-assignments"

# At least two files so analysis can run later
FILES: dict[str, str] = {
    "yapay_zeka_original.docx": "Ahmet Yilmaz",
    "yapay_zeka_kopya.docx": "Mehmet Demir",
    "yapay_zeka_paraphrase.docx": "Elif Arslan",
}


async def main() -> None:
    await init_database()
    cfg = get_config()
    factory = get_session_factory()

    staged: list[tuple[str, str, Path, str, str]] = []

    async with factory() as session:
        course = Course(
            id=str(uuid4()),
            name="Demo Ders (AI)",
            instructor_name="Demo Öğretim",
        )
        session.add(course)
        assignment = Assignment(
            id=str(uuid4()),
            course_id=course.id,
            title="Demo Ödev — test dosyaları",
            description="Önizleme, toplu seçim ve analiz için örnek gönderiler.",
            status="draft",
            progress=0.0,
        )
        session.add(assignment)
        await session.flush()

        upload_dir = cfg.uploads_dir / assignment.id
        upload_dir.mkdir(parents=True, exist_ok=True)

        for filename, student in FILES.items():
            src = SAMPLE_DIR / filename
            if not src.exists():
                print(f"[!] Atlanıyor (bulunamadı): {filename}")
                continue
            sid = str(uuid4())
            dest = upload_dir / f"{sid}_{filename}"
            dest.write_bytes(src.read_bytes())
            raw_text = extract_text(dest)
            staged.append((sid, filename, dest, student, raw_text))

        if len(staged) < 2:
            raise SystemExit(
                "En az 2 örnek dosya gerekli. `materials/sample-assignments/` içeriğini kontrol edin."
            )

        cleaned_list = clean_corpus_texts([s[4] for s in staged])
        for (sid, filename, dest, student, _), extracted_text in zip(staged, cleaned_list, strict=True):
            normalized = normalize_text(extracted_text)
            shingles = word_shingles(normalized)
            sig = serialize_minhash(create_minhash(shingles)) if shingles else None
            sections = detect_sections(extracted_text)
            session.add(
                Submission(
                    id=sid,
                    assignment_id=assignment.id,
                    student_name=student,
                    filename=filename,
                    file_path=str(dest.resolve()),
                    extracted_text=extracted_text,
                    minhash_signature=sig,
                    sections_json=json.dumps(sections, ensure_ascii=False) if sections else None,
                )
            )
        await session.commit()

        out_course = course.name
        out_cid = course.id
        out_title = assignment.title
        out_aid = assignment.id
        n = len(staged)

    print()
    print("Veri eklendi.")
    print(f"  Ders:     {out_course}")
    print(f"  Ders ID:  {out_cid}")
    print(f"  Ödev:     {out_title}")
    print(f"  Ödev ID:  {out_aid}")
    print(f"  Dosya:    {n} adet")
    print()
    print("Sonraki adım: backend’i başlatıp http://127.0.0.1:8000 üzerinden sol menüden bu dersi ve ödevi seç.")


if __name__ == "__main__":
    asyncio.run(main())
