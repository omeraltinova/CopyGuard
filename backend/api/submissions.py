from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api._analysis_state import has_active_analysis
from backend.api.cleanup import delete_submission_and_reset_analysis
from backend.api.schemas import SubmissionUpdate
from backend.api.serializers import serialize_submission, serialize_submission_detail
from backend.config import get_config
from backend.db.models import Assignment, Submission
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
            detail={
                "error": "Dosya yolu güvenlik kontrolünden geçmedi.",
                "code": "invalid_file_path",
            },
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
        raise HTTPException(
            status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"}
        )
    return serialize_submission_detail(submission)


@router.get("/{submission_id}/download")
async def download_submission_file(
    submission_id: str,
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(
            status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"}
        )
    path = _safe_submission_file_path(submission)
    suffix = path.suffix.lower()
    media_type = _FILE_MEDIA_TYPES.get(suffix, "application/octet-stream")
    return FileResponse(
        path,
        filename=submission.filename,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{submission.filename}"'},
    )


@router.patch("/{submission_id}")
async def update_submission(
    submission_id: str,
    payload: SubmissionUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(
            status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"}
        )

    if payload.included_in_analysis is not None:
        submission.included_in_analysis = bool(payload.included_in_analysis)

    await session.commit()
    await session.refresh(submission)
    return serialize_submission(submission)


@router.delete("/{submission_id}", status_code=204)
async def delete_submission(
    submission_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(
            status_code=404, detail={"error": "Dosya bulunamadı.", "code": "submission_not_found"}
        )

    if await has_active_analysis(session, submission.assignment_id):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "Analiz çalışırken dosya silinemez. Önce 'Durdur' butonuna basın.",
                "code": "analysis_in_progress",
            },
        )

    file_path = Path(submission.file_path)
    if file_path.exists():
        file_path.unlink()

    assignment_id = await delete_submission_and_reset_analysis(session, submission)

    assignment = await session.get(Assignment, assignment_id)
    if assignment is not None:
        assignment.status = "draft"
        assignment.progress = 0.0
        assignment.analyzed_at = None

    await session.commit()
