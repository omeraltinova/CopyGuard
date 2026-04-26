from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import Assignment, SimilarityPair, Submission
from backend.db.session import get_session

router = APIRouter(prefix="/api/submissions", tags=["submissions"])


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
