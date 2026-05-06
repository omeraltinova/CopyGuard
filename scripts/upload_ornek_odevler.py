#!/usr/bin/env python3
"""
Örnek ödev .docx dosyalarını çalışan API üzerinden bir ödeve yükler.
Kullanım (proje kökünden, backend çalışırken):
  .venv/bin/python scripts/upload_ornek_odevler.py
  .venv/bin/python scripts/upload_ornek_odevler.py --base http://127.0.0.1:8000 --title "ödev 1"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "materials" / "sample-assignments"
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000", help="API tabanı")
    ap.add_argument(
        "--title",
        default=None,
        help="Eşleştirilecek ödev başlığı (atlanırsa: 'ödev 1' / odev 1 / veya tek ödev)",
    )
    ap.add_argument("--course", default=None, help="Ders adı (isteğe bağlı, tek dersde yok sayılır)")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    docx_files = sorted(SAMPLES.glob("*.docx"))
    if not docx_files:
        print("Hata: materials/sample-assignments/ altında .docx yok.", file=sys.stderr)
        sys.exit(1)

    with httpx.Client(timeout=120.0) as client:
        r = client.get(f"{base}/api/courses")
        r.raise_for_status()
        courses = r.json()
        if not courses:
            print("Hata: Henüz ders yok. Önce arayüzden ders oluşturun.", file=sys.stderr)
            sys.exit(1)

        target_courses = courses
        if args.course:
            cn = args.course.strip().lower()
            target_courses = [c for c in courses if (c.get("name") or "").lower() == cn]
            if not target_courses:
                print(f"Hata: '{args.course}' adlı ders bulunamadı.", file=sys.stderr)
                sys.exit(1)

        assignment_id: str | None = None
        chosen_title: str | None = None
        for c in target_courses:
            cr = client.get(f"{base}/api/courses/{c['id']}")
            cr.raise_for_status()
            data = cr.json()
            for a in data.get("assignments") or []:
                title = (a.get("title") or "").strip()
                tnorm = title.casefold()
                if args.title:
                    want = args.title.strip().casefold()
                    if tnorm == want or want in tnorm or tnorm in want:
                        assignment_id = a["id"]
                        chosen_title = title
                        break
                else:
                    if tnorm in ("ödev 1", "odev 1", "ödev1", "odev1") or "ödev 1" in tnorm or "odev 1" in tnorm:
                        assignment_id = a["id"]
                        chosen_title = title
                        break
            if assignment_id:
                break

        if not assignment_id and len(target_courses) == 1:
            cr = client.get(f"{base}/api/courses/{target_courses[0]['id']}")
            cr.raise_for_status()
            assigns = cr.json().get("assignments") or []
            if len(assigns) == 1:
                assignment_id = assigns[0]["id"]
                chosen_title = assigns[0].get("title") or ""

        if not assignment_id:
            print(
                "Hata: Eşleşen ödev bulunamadı. --title ile başlık verin veya örnek: --title 'Ödev 1'",
                file=sys.stderr,
            )
            sys.exit(1)

        print(f"Ödev: {chosen_title!r} (id: {assignment_id})")
        print(f"{len(docx_files)} dosya yükleniyor...")

        files = [
            ("files", (p.name, p.read_bytes(), MIME))
            for p in docx_files
        ]
        ur = client.post(f"{base}/api/assignments/{assignment_id}/submissions", files=files)
        if ur.status_code >= 400:
            print(ur.text, file=sys.stderr)
            ur.raise_for_status()
        out = ur.json()
        n = len(out.get("uploaded") or [])
        print(f"Tamam: {n} dosya yüklendi.")


if __name__ == "__main__":
    main()
