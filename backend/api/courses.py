from __future__ import annotations

import shutil
from asyncio import to_thread
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.cleanup import delete_assignment_tree
from backend.api.schemas import AssignmentCreate, CourseCreate, CourseUpdate
from backend.api.serializers import serialize_assignment, serialize_course
from backend.config import get_config
from backend.db.models import Assignment, Course, SimilarityPair, Submission
from backend.db.session import get_session

router = APIRouter(prefix="/api/courses", tags=["courses"])


@router.get("")
async def list_courses(session: AsyncSession = Depends(get_session)) -> list[dict]:
    courses = (await session.scalars(select(Course).order_by(Course.created_at.desc()))).all()
    if not courses:
        return []

    course_ids = [c.id for c in courses]
    assignments = (
        await session.scalars(
            select(Assignment)
            .where(Assignment.course_id.in_(course_ids))
            .order_by(Assignment.created_at.desc())
        )
    ).all()

    if assignments:
        assignment_ids = [a.id for a in assignments]
        sub_rows = (
            await session.execute(
                select(Submission.assignment_id, func.count(Submission.id))
                .where(Submission.assignment_id.in_(assignment_ids))
                .group_by(Submission.assignment_id)
            )
        ).all()
        pair_rows = (
            await session.execute(
                select(SimilarityPair.assignment_id, func.count(SimilarityPair.id))
                .where(SimilarityPair.assignment_id.in_(assignment_ids))
                .group_by(SimilarityPair.assignment_id)
            )
        ).all()
        sub_counts = dict(sub_rows)
        pair_counts = dict(pair_rows)
    else:
        sub_counts = {}
        pair_counts = {}

    by_course: dict[str, list[dict]] = {cid: [] for cid in course_ids}
    for assignment in assignments:
        by_course[assignment.course_id].append(
            serialize_assignment(
                assignment,
                submission_count=sub_counts.get(assignment.id, 0),
                pair_count=pair_counts.get(assignment.id, 0),
            )
        )

    return [
        {
            **serialize_course(course, assignment_count=len(by_course[course.id])),
            "assignments": by_course[course.id],
        }
        for course in courses
    ]


@router.post("", status_code=201)
async def create_course(
    payload: CourseCreate, session: AsyncSession = Depends(get_session)
) -> dict:
    course = Course(
        id=str(uuid4()),
        name=payload.name.strip(),
        instructor_name=payload.instructor_name.strip() if payload.instructor_name else None,
    )
    session.add(course)
    await session.commit()
    await session.refresh(course)
    return serialize_course(course)


@router.get("/{course_id}")
async def get_course(course_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    course = await session.get(Course, course_id)
    if course is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ders bulunamadı.", "code": "course_not_found"}
        )

    assignment_rows = await session.execute(
        select(
            Assignment,
            func.count(func.distinct(Submission.id)),
            func.count(func.distinct(SimilarityPair.id)),
        )
        .outerjoin(Submission, Submission.assignment_id == Assignment.id)
        .outerjoin(SimilarityPair, SimilarityPair.assignment_id == Assignment.id)
        .where(Assignment.course_id == course_id)
        .group_by(Assignment.id)
        .order_by(Assignment.created_at.desc())
    )
    resolved = assignment_rows.all()
    return {
        **serialize_course(course, assignment_count=len(resolved)),
        "assignments": [
            serialize_assignment(assignment, submission_count=submissions, pair_count=pairs)
            for assignment, submissions, pairs in resolved
        ],
    }


@router.patch("/{course_id}")
async def update_course(
    course_id: str,
    payload: CourseUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    course = await session.get(Course, course_id)
    if course is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ders bulunamadı.", "code": "course_not_found"}
        )

    if payload.name is not None:
        course.name = payload.name.strip()
    if payload.instructor_name is not None:
        course.instructor_name = payload.instructor_name.strip() or None

    await session.commit()
    await session.refresh(course)
    return serialize_course(course)


@router.delete("/{course_id}", status_code=204)
async def delete_course(course_id: str, session: AsyncSession = Depends(get_session)) -> None:
    course = await session.get(Course, course_id)
    if course is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ders bulunamadı.", "code": "course_not_found"}
        )

    assignment_ids = (
        await session.scalars(select(Assignment.id).where(Assignment.course_id == course_id))
    ).all()

    for assignment_id in assignment_ids:
        upload_dir = get_config().uploads_dir / assignment_id
        if upload_dir.exists():
            await to_thread(shutil.rmtree, upload_dir, ignore_errors=True)

    await delete_assignment_tree(session, assignment_ids)
    await session.execute(delete(Course).where(Course.id == course_id))
    await session.commit()


@router.post("/{course_id}/assignments", status_code=201)
async def create_assignment(
    course_id: str,
    payload: AssignmentCreate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    course = await session.get(Course, course_id)
    if course is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ders bulunamadı.", "code": "course_not_found"}
        )

    assignment = Assignment(
        id=str(uuid4()),
        course_id=course_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        status="draft",
        progress=0.0,
    )
    session.add(assignment)
    await session.commit()
    await session.refresh(assignment)
    return serialize_assignment(assignment)
