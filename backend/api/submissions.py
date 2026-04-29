from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.serializers import serialize_submission_detail
from backend.config import get_config
from backend.db.models import Assignment, SimilarityPair, Submission
from backend.db.session import get_session

router = APIRouter(prefix="/api/submissions", tags=["submissions"])

_FILE_MEDIA_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}


def _safe_submission_file_path(submission: Submission) -> Path:
    cfg = get_config()
    base = cfg.uploads_dir.resolve()
    raw = Path(submission.file_path)
    path = raw.resolve() if raw.is_absolute() else (base / raw).resolve()
    try:
        path.relative_to(base)
    except ValueError as exc:
        raise HTTPException(
            status_code=403,
            detail={"error": "Dosya yolu güvenlik kontrolünden geçmedi.", "code": "invalid_file_path"},
        ) from exc
    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail={"error": "Dosya diskte bulunamadı.", "code": "file_missing"},
        )
    return path


@router.get("/{submission_id}")
async def get_submission(submission_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"})
    return serialize_submission_detail(submission)


@router.get("/{submission_id}/download")
async def download_submission_file(
    submission_id: str,
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"})
    path = _safe_submission_file_path(submission)
    suffix = path.suffix.lower()
    media_type = _FILE_MEDIA_TYPES.get(suffix, "application/octet-stream")
    return FileResponse(
        path,
        filename=submission.filename,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{submission.filename}"'},
    )


@router.delete("/{submission_id}", status_code=204)
async def delete_submission(submission_id: str, session: AsyncSession = Depends(get_session)) -> None:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"})

    file_path = Path(submission.file_path)
    if file_path.exists():
        file_path.unlink()

    assignment_id = submission.assignment_id
    await session.execute(
        delete(SimilarityPair).where(
            or_(
                SimilarityPair.submission_a_id == submission_id,
                SimilarityPair.submission_b_id == submission_id,
            )
        )
    )
    await session.execute(delete(Submission).where(Submission.id == submission_id))

    assignment = await session.get(Assignment, assignment_id)
    if assignment is not None:
        assignment.status = "draft"
        assignment.progress = 0.0

    await session.commit()
