from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import delete, select

from backend.core.matcher import find_matching_spans
from backend.core.minhash import deserialize_minhash, find_candidate_pairs
from backend.db.models import Assignment, SimilarityPair, Submission
from backend.db.session import get_session_factory


async def run_analysis(assignment_id: str) -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        assignment = await session.get(Assignment, assignment_id)
        if assignment is None:
            return

        assignment.status = "analyzing"
        assignment.progress = 0.05
        await session.commit()

        try:
            submissions = (
                await session.scalars(
                    select(Submission)
                    .where(Submission.assignment_id == assignment_id)
                    .order_by(Submission.uploaded_at.asc())
                )
            ).all()

            await session.execute(delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id))
            await session.commit()

            signatures = {
                submission.id: deserialize_minhash(submission.minhash_signature)
                for submission in submissions
                if submission.minhash_signature is not None
            }
            submission_map = {submission.id: submission for submission in submissions}

            if len(signatures) < 2:
                assignment.status = "completed"
                assignment.progress = 1.0
                assignment.analyzed_at = datetime.now(timezone.utc)
                await session.commit()
                return

            candidates = find_candidate_pairs(
                signatures,
                lsh_threshold=0.2,
                pair_threshold=0.2,
            )
            total = max(len(candidates), 1)

            for index, candidate in enumerate(candidates, start=1):
                submission_a = submission_map[candidate.submission_a]
                submission_b = submission_map[candidate.submission_b]
                spans = find_matching_spans(submission_a.extracted_text, submission_b.extracted_text)
                pair = SimilarityPair(
                    id=str(uuid4()),
                    assignment_id=assignment_id,
                    submission_a_id=submission_a.id,
                    submission_b_id=submission_b.id,
                    minhash_score=candidate.score,
                    embedding_score=None,
                    matched_spans=json.dumps(spans, ensure_ascii=False),
                    reviewed=False,
                    flagged=candidate.score >= 0.3,
                )
                session.add(pair)
                assignment.progress = min(0.95, 0.1 + 0.85 * (index / total))
                await session.commit()

            assignment.status = "completed"
            assignment.progress = 1.0
            assignment.analyzed_at = datetime.now(timezone.utc)
            await session.commit()
        except Exception:
            assignment.status = "failed"
            assignment.progress = 0.0
            await session.commit()
            raise
