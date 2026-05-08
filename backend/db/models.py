from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    instructor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
    )


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (Index("ix_assignments_course_id", "course_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    analyzed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    course: Mapped[Course] = relationship(back_populates="assignments")
    submissions: Mapped[list[Submission]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
    )
    similarity_pairs: Mapped[list[SimilarityPair]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
    )
    analysis_runs: Mapped[list[AnalysisRun]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
    )


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (Index("ix_analysis_runs_assignment_created", "assignment_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id"))
    mode: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    settings_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    pair_count: Mapped[int] = mapped_column(Integer, default=0)
    skip_llm: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    assignment: Mapped[Assignment] = relationship(back_populates="analysis_runs")
    similarity_pairs: Mapped[list[SimilarityPair]] = relationship(
        back_populates="analysis_run",
        cascade="all, delete-orphan",
    )


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (Index("ix_submissions_assignment_id", "assignment_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id"))
    student_name: Mapped[str] = mapped_column(String(255))
    filename: Mapped[str] = mapped_column(String(512))
    file_path: Mapped[str] = mapped_column(Text)
    extracted_text: Mapped[str] = mapped_column(Text)
    minhash_signature: Mapped[bytes | None] = mapped_column(nullable=True)
    sections_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    topic_cluster: Mapped[int | None] = mapped_column(Integer, nullable=True)
    topic_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    included_in_analysis: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())

    assignment: Mapped[Assignment] = relationship(back_populates="submissions")
    chunks: Mapped[list[EmbeddingChunk]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )


class EmbeddingChunk(Base):
    __tablename__ = "embedding_chunks"
    __table_args__ = (Index("ix_embedding_chunks_submission_id", "submission_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    submission_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    sentence_index: Mapped[int]
    sentence_text: Mapped[str] = mapped_column(Text)
    char_start: Mapped[int]
    char_end: Mapped[int]
    embedding: Mapped[bytes]

    submission: Mapped[Submission] = relationship(back_populates="chunks")


class SimilarityPair(Base):
    __tablename__ = "similarity_pairs"
    __table_args__ = (
        Index(
            "ix_similarity_pairs_assignment_scores",
            "assignment_id",
            "minhash_score",
            "embedding_score",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id"))
    run_id: Mapped[str | None] = mapped_column(ForeignKey("analysis_runs.id"), nullable=True)
    submission_a_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    submission_b_id: Mapped[str] = mapped_column(ForeignKey("submissions.id"))
    minhash_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    embedding_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    document_semantic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    tfidf_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    chunk_overlap_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    llm_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    llm_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    llm_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    matched_spans: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_section_semantic: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_section_ngram: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_section_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    section_breakdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    hybrid_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_band: Mapped[str | None] = mapped_column(String(16), nullable=True)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)

    assignment: Mapped[Assignment] = relationship(back_populates="similarity_pairs")
    analysis_run: Mapped[AnalysisRun | None] = relationship(back_populates="similarity_pairs")
    submission_a: Mapped[Submission] = relationship(foreign_keys=[submission_a_id])
    submission_b: Mapped[Submission] = relationship(foreign_keys=[submission_b_id])


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
