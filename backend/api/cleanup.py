from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import AnalysisRun, Assignment, EmbeddingChunk, SimilarityPair, Submission


async def delete_assignment_tree(session: AsyncSession, assignment_ids: Sequence[str]) -> None:
    ids = list(dict.fromkeys(assignment_ids))
    if not ids:
        return

    submission_ids = (
        await session.scalars(select(Submission.id).where(Submission.assignment_id.in_(ids)))
    ).all()
    if submission_ids:
        await session.execute(
            delete(EmbeddingChunk).where(EmbeddingChunk.submission_id.in_(submission_ids))
        )

    await session.execute(delete(SimilarityPair).where(SimilarityPair.assignment_id.in_(ids)))
    await session.execute(delete(AnalysisRun).where(AnalysisRun.assignment_id.in_(ids)))
    await session.execute(delete(Submission).where(Submission.assignment_id.in_(ids)))
    await session.execute(delete(Assignment).where(Assignment.id.in_(ids)))


async def delete_submission_and_reset_analysis(
    session: AsyncSession,
    submission: Submission,
) -> str:
    assignment_id = submission.assignment_id
    await session.execute(
        delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id)
    )
    await session.execute(delete(AnalysisRun).where(AnalysisRun.assignment_id == assignment_id))
    await session.execute(
        delete(EmbeddingChunk).where(EmbeddingChunk.submission_id == submission.id)
    )
    await session.execute(delete(Submission).where(Submission.id == submission.id))
    return assignment_id
