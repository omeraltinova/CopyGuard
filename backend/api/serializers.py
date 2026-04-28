from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from backend.core.scoring import hybrid_similarity_score, risk_band
from backend.db.models import AnalysisRun, Assignment, Course, Setting, SimilarityPair, Submission


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def serialize_course(course: Course, assignment_count: int = 0) -> dict[str, Any]:
    return {
        "id": course.id,
        "name": course.name,
        "instructor_name": course.instructor_name,
        "created_at": iso(course.created_at),
        "updated_at": iso(course.updated_at),
        "assignment_count": assignment_count,
    }


def serialize_assignment(
    assignment: Assignment,
    submission_count: int = 0,
    pair_count: int = 0,
    run_count: int = 0,
) -> dict[str, Any]:
    return {
        "id": assignment.id,
        "course_id": assignment.course_id,
        "title": assignment.title,
        "description": assignment.description,
        "status": assignment.status,
        "progress": assignment.progress,
        "created_at": iso(assignment.created_at),
        "analyzed_at": iso(assignment.analyzed_at),
        "submission_count": submission_count,
        "pair_count": pair_count,
        "run_count": run_count,
    }


def serialize_submission(submission: Submission) -> dict[str, Any]:
    return {
        "id": submission.id,
        "assignment_id": submission.assignment_id,
        "student_name": submission.student_name,
        "filename": submission.filename,
        "uploaded_at": iso(submission.uploaded_at),
        "text_length": len(submission.extracted_text or ""),
        "topic_cluster": submission.topic_cluster,
        "topic_keywords": json.loads(submission.topic_keywords or "[]"),
    }


def serialize_pair(pair: SimilarityPair) -> dict[str, Any]:
    hybrid_score = pair.hybrid_score if pair.hybrid_score is not None else hybrid_similarity_score(
        minhash_score=pair.minhash_score,
        document_semantic_score=pair.document_semantic_score,
        embedding_score=pair.embedding_score,
        tfidf_score=pair.tfidf_score,
        chunk_overlap_score=pair.chunk_overlap_score,
        max_section_semantic=pair.max_section_semantic,
        max_section_ngram=pair.max_section_ngram,
    )
    band = pair.risk_band or risk_band(hybrid_score)
    return {
        "id": pair.id,
        "assignment_id": pair.assignment_id,
        "run_id": pair.run_id,
        "submission_a_id": pair.submission_a_id,
        "submission_b_id": pair.submission_b_id,
        "submission_a_name": pair.submission_a.student_name if pair.submission_a else None,
        "submission_b_name": pair.submission_b.student_name if pair.submission_b else None,
        "submission_a_filename": pair.submission_a.filename if pair.submission_a else None,
        "submission_b_filename": pair.submission_b.filename if pair.submission_b else None,
        "minhash_score": pair.minhash_score,
        "embedding_score": pair.embedding_score,
        "document_semantic_score": pair.document_semantic_score,
        "tfidf_score": pair.tfidf_score,
        "chunk_overlap_score": pair.chunk_overlap_score,
        "llm_category": pair.llm_category,
        "llm_confidence": pair.llm_confidence,
        "llm_explanation": pair.llm_explanation,
        "matched_spans": json.loads(pair.matched_spans or "[]"),
        "max_section_semantic": pair.max_section_semantic,
        "max_section_ngram": pair.max_section_ngram,
        "max_section_label": pair.max_section_label,
        "section_breakdown": json.loads(pair.section_breakdown or "[]"),
        "hybrid_score": hybrid_score,
        "risk_band": band,
        "reviewed": pair.reviewed,
        "flagged": pair.flagged,
    }


def serialize_analysis_run(run: AnalysisRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "assignment_id": run.assignment_id,
        "mode": run.mode,
        "status": run.status,
        "progress": run.progress,
        "model": run.model,
        "error_message": run.error_message,
        "pair_count": run.pair_count,
        "created_at": iso(run.created_at),
        "started_at": iso(run.started_at),
        "completed_at": iso(run.completed_at),
    }


def serialize_settings(rows: list[Setting]) -> dict[str, Any]:
    return {row.key: json.loads(row.value) for row in rows}
