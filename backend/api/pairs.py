from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.api.schemas import PairUpdate
from backend.api.reports import pair_html_report
from backend.api.serializers import serialize_pair
from backend.db.models import SimilarityPair
from backend.db.session import get_session

router = APIRouter(prefix="/api/pairs", tags=["pairs"])


@router.get("/{pair_id}")
async def get_pair(pair_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    pair = await _get_pair(session, pair_id)
    return {
        **serialize_pair(pair),
        "submission_a_text": pair.submission_a.extracted_text,
        "submission_b_text": pair.submission_b.extracted_text,
    }


@router.get("/{pair_id}/report.html", response_class=HTMLResponse)
async def get_pair_report(pair_id: str, session: AsyncSession = Depends(get_session)) -> HTMLResponse:
    pair = await _get_pair(session, pair_id)
    return HTMLResponse(
        pair_html_report(
            serialize_pair(pair),
            pair.submission_a.extracted_text,
            pair.submission_b.extracted_text,
        )
    )


@router.patch("/{pair_id}")
async def update_pair(
    pair_id: str,
    payload: PairUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    pair = await _get_pair(session, pair_id)
    if payload.reviewed is not None:
        pair.reviewed = payload.reviewed
    if payload.flagged is not None:
        pair.flagged = payload.flagged
    await session.commit()
    await session.refresh(pair)
    pair = await _get_pair(session, pair_id)
    return serialize_pair(pair)


async def _get_pair(session: AsyncSession, pair_id: str) -> SimilarityPair:
    pair = await session.scalar(
        select(SimilarityPair)
        .options(selectinload(SimilarityPair.submission_a), selectinload(SimilarityPair.submission_b))
        .where(SimilarityPair.id == pair_id)
    )
    if pair is None:
        raise HTTPException(status_code=404, detail={"error": "Eşleşme bulunamadı.", "code": "pair_not_found"})
    return pair
