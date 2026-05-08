from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CourseCreate(BaseModel):
    name: str = Field(min_length=1)
    instructor_name: str | None = None


class CourseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    instructor_name: str | None = None


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None


class AssignmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = None


class AnalysisRequest(BaseModel):
    mode: Literal["hybrid", "full_ai", "both"] = "hybrid"
    skip_llm: bool = False


class SubmissionUpdate(BaseModel):
    included_in_analysis: bool | None = None


class PairUpdate(BaseModel):
    reviewed: bool | None = None
    flagged: bool | None = None


class SettingsUpdate(BaseModel):
    llm: dict | None = None
    embedding: dict | None = None
    thresholds: dict | None = None
    scoring: dict | None = None
    clustering: dict | None = None
