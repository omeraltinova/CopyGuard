from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import AnalysisRun


async def has_active_analysis(session: AsyncSession, assignment_id: str) -> bool:
    """Return True if the assignment has any queued or running AnalysisRun row.

    Shared helper so endpoints across multiple routers can guard mutating
    operations (delete, reset) while a background analysis task is in flight.
    """
    count = await session.scalar(
        select(func.count(AnalysisRun.id)).where(
            AnalysisRun.assignment_id == assignment_id,
            AnalysisRun.status.in_(["queued", "running"]),
        )
    )
    return bool(count)
