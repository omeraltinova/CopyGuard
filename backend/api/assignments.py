from __future__ import annotations

import re
import shutil
from asyncio import to_thread
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.api.schemas import AssignmentUpdate
from backend.api.serializers import serialize_assignment, serialize_pair, serialize_submission
from backend.config import get_config
from backend.core.extraction import SUPPORTED_EXTENSIONS, extract_text
from backend.core.minhash import create_minhash, serialize_minhash
from backend.core.normalize import normalize_text
from backend.core.shingling import word_shingles
from backend.db.models import Assignment, SimilarityPair, Submission
from backend.db.session import get_session
from backend.pipeline.orchestrator import run_analysis

router = APIRouter(prefix="/api/assignments", tags=["assignments"])


@router.get("/{assignment_id}")
async def get_assignment(assignment_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})

    submissions = (
        await session.scalars(
            select(Submission)
            .where(Submission.assignment_id == assignment_id)
            .order_by(Submission.uploaded_at.desc())
        )
    ).all()
    pair_count = await session.scalar(
        select(func.count(SimilarityPair.id)).where(SimilarityPair.assignment_id == assignment_id)
    )
    return {
        **serialize_assignment(assignment, submission_count=len(submissions), pair_count=pair_count or 0),
        "submissions": [serialize_submission(submission) for submission in submissions],
    }


@router.patch("/{assignment_id}")
async def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})

    if payload.title is not None:
        assignment.title = payload.title.strip()
    if payload.description is not None:
        assignment.description = payload.description.strip() or None

    await session.commit()
    await session.refresh(assignment)
    return serialize_assignment(assignment)


@router.delete("/{assignment_id}", status_code=204)
async def delete_assignment(assignment_id: str, session: AsyncSession = Depends(get_session)) -> None:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})
    upload_dir = get_config().uploads_dir / assignment_id
    if upload_dir.exists():
        await to_thread(shutil.rmtree, upload_dir, ignore_errors=True)
    await session.execute(delete(Assignment).where(Assignment.id == assignment_id))
    await session.commit()


@router.post("/{assignment_id}/submissions", status_code=201)
async def upload_submissions(
    assignment_id: str,
    files: list[UploadFile] = File(...),
    student_name: str | None = Form(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})

    uploaded: list[dict] = []
    for file in files:
        filename = Path(file.filename or "odev").name
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail={"error": "Sadece .docx ve .pdf dosyaları yüklenebilir.", "code": "unsupported_file"},
            )

        submission_id = str(uuid4())
        safe_name = _safe_filename(filename)
        upload_dir = get_config().uploads_dir / assignment_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{submission_id}_{safe_name}"
        content = await file.read()
        await to_thread(file_path.write_bytes, content)

        try:
            extracted_text = await to_thread(extract_text, file_path)
        except Exception as exc:
            if file_path.exists():
                file_path.unlink()
            raise HTTPException(
                status_code=400,
                detail={"error": f"Dosya okunamadı: {filename}", "code": "extraction_failed"},
            ) from exc

        normalized = normalize_text(extracted_text)
        shingles = word_shingles(normalized)
        minhash_signature = serialize_minhash(create_minhash(shingles)) if shingles else None
        submission = Submission(
            id=submission_id,
            assignment_id=assignment_id,
            student_name=(student_name.strip() if student_name else Path(filename).stem),
            filename=filename,
            file_path=str(file_path),
            extracted_text=extracted_text,
            minhash_signature=minhash_signature,
        )
        session.add(submission)
        uploaded.append(serialize_submission(submission))

    assignment.status = "draft"
    assignment.progress = 0.0
    await session.execute(delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id))
    await session.commit()
    return {"uploaded": uploaded}


@router.post("/{assignment_id}/analyze", status_code=202)
async def analyze_assignment(
    assignment_id: str,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})

    submission_count = await session.scalar(
        select(func.count(Submission.id)).where(Submission.assignment_id == assignment_id)
    )
    if (submission_count or 0) < 2:
        raise HTTPException(
            status_code=400,
            detail={"error": "Analiz için en az iki dosya yükleyin.", "code": "not_enough_submissions"},
        )

    assignment.status = "analyzing"
    assignment.progress = 0.0
    await session.commit()
    background_tasks.add_task(run_analysis, assignment_id)
    return {"status": "analyzing", "assignment_id": assignment_id}


@router.get("/{assignment_id}/status")
async def get_assignment_status(assignment_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})
    return {
        "id": assignment.id,
        "status": assignment.status,
        "progress": assignment.progress,
        "analyzed_at": assignment.analyzed_at.isoformat() if assignment.analyzed_at else None,
    }


@router.get("/{assignment_id}/pairs")
async def list_assignment_pairs(assignment_id: str, session: AsyncSession = Depends(get_session)) -> list[dict]:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"})

    pairs = (
        await session.scalars(
            select(SimilarityPair)
            .options(selectinload(SimilarityPair.submission_a), selectinload(SimilarityPair.submission_b))
            .where(SimilarityPair.assignment_id == assignment_id)
            .order_by(SimilarityPair.minhash_score.desc())
        )
    ).all()
    return [serialize_pair(pair) for pair in pairs]


def _safe_filename(filename: str) -> str:
    return re.sub(r"[^\w. -]", "_", filename, flags=re.UNICODE).strip() or "odev"
