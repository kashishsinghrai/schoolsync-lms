"""Pydantic schemas for Mind Maps and Prediction-Based Model Papers."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.assessments import QuestionOptionSchema


class MindMapNodeSchema(BaseModel):
    """Single node inside an interactive chapter concept mind map."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=400)
    parent_id: str | None = Field(default=None, max_length=40)
    level: int = Field(default=0, ge=0, le=3)

    @field_validator("id", "label", "summary")
    @classmethod
    def clean_required(cls, value: str) -> str:
        """Trim surrounding whitespace cleanly."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Mind map node fields cannot be empty.")
        return stripped


class MindMapEdgeSchema(BaseModel):
    """Directed edge linking two nodes inside a chapter mind map."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    source_id: str = Field(min_length=1, max_length=40)
    target_id: str = Field(min_length=1, max_length=40)
    relation_label: str = Field(default="connects", min_length=1, max_length=80)


class GenerateMindMapRequest(BaseModel):
    """Trigger AI draft mind map generation grounded in a school chapter."""

    model_config = ConfigDict(extra="forbid")

    chapter_id: uuid.UUID
    title: str | None = Field(default=None, min_length=2, max_length=180)
    focus_notes: str = Field(default="", max_length=1200)


class UpdateMindMapRequest(BaseModel):
    """Edit nodes/edges/title and optionally verify and publish a mind map."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=180)
    nodes: list[MindMapNodeSchema] | None = Field(default=None, min_length=1, max_length=40)
    edges: list[MindMapEdgeSchema] | None = Field(default=None, max_length=60)
    mark_verified: bool | None = None


class MindMapStaffResponse(BaseModel):
    """Full Mind Map view for School Admin and Teacher review."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    chapter_id: uuid.UUID
    chapter_title: str
    title: str
    nodes: list[MindMapNodeSchema]
    edges: list[MindMapEdgeSchema]
    ai_generated: bool
    human_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MindMapStaffListResponse(BaseModel):
    """Paginated staff Mind Map list."""

    items: list[MindMapStaffResponse]
    total: int
    limit: int
    offset: int


class StudentMindMapItem(BaseModel):
    """Student-visible verified chapter Mind Map."""

    id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    chapter_id: uuid.UUID
    chapter_title: str
    title: str
    nodes: list[MindMapNodeSchema]
    edges: list[MindMapEdgeSchema]
    verified_at: datetime | None


class StudentMindMapListResponse(BaseModel):
    """Paginated list of teacher-verified Mind Maps for consented students."""

    items: list[StudentMindMapItem]
    total: int
    limit: int
    offset: int


class WeightageEntrySchema(BaseModel):
    """Predicted chapter marks weightage row."""

    model_config = ConfigDict(extra="forbid")

    chapter_title: str = Field(min_length=1, max_length=160)
    weightage_percent: int = Field(ge=1, le=100)
    predicted_marks: int = Field(ge=1, le=500)
    trend_note: str = Field(min_length=1, max_length=300)


class ModelPaperQuestionInput(BaseModel):
    """Full question entry including verification key for staff authoring."""

    model_config = ConfigDict(extra="forbid")

    question_no: int = Field(ge=1, le=100)
    prompt: str = Field(min_length=3, max_length=1500)
    question_type: Literal["MCQ", "SHORT_ANSWER"] = "MCQ"
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    marks: int = Field(ge=1, le=50)
    options: list[QuestionOptionSchema] = Field(default_factory=list, max_length=6)
    correct_key: str = Field(min_length=1, max_length=256)
    explanation: str = Field(min_length=1, max_length=1500)
    chapter_title: str = Field(min_length=1, max_length=160)


class GenerateModelPaperRequest(BaseModel):
    """Trigger AI draft prediction model paper generation for a section and subject."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    title: str | None = Field(default=None, min_length=2, max_length=180)
    board_name: str | None = Field(default=None, max_length=80)
    duration_minutes: int = Field(default=45, ge=5, le=240)
    total_marks: int = Field(default=20, ge=5, le=500)
    chapter_titles: list[str] | None = Field(default=None, max_length=20)
    focus_notes: str = Field(default="", max_length=1200)


class UpdateModelPaperRequest(BaseModel):
    """Edit practice paper metadata, weightage, or questions and verify/unverify."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=180)
    board_name: str | None = Field(default=None, min_length=2, max_length=80)
    duration_minutes: int | None = Field(default=None, ge=5, le=240)
    weightage: list[WeightageEntrySchema] | None = Field(default=None, min_length=1, max_length=20)
    instructions: list[str] | None = Field(default=None, min_length=1, max_length=8)
    questions: list[ModelPaperQuestionInput] | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )
    mark_verified: bool | None = None


class ModelPaperStaffResponse(BaseModel):
    """Full prediction model paper view for Teacher and School Admin."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    title: str
    board_name: str
    duration_minutes: int
    total_marks: int
    practice_label: str
    weightage: list[WeightageEntrySchema]
    instructions: list[str]
    questions: list[ModelPaperQuestionInput]
    ai_generated: bool
    human_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ModelPaperStaffListResponse(BaseModel):
    """Paginated staff Prediction Model Paper list."""

    items: list[ModelPaperStaffResponse]
    total: int
    limit: int
    offset: int


class StudentModelPaperQuestionView(BaseModel):
    """Practice paper question shown to students strictly without answer keys."""

    question_no: int
    prompt: str
    question_type: Literal["MCQ", "SHORT_ANSWER"]
    difficulty: Literal["EASY", "MEDIUM", "HARD"]
    marks: int
    options: list[QuestionOptionSchema]
    chapter_title: str


class StudentModelPaperListItem(BaseModel):
    """Verified prediction model paper card summary shown to consented students."""

    id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    title: str
    board_name: str
    duration_minutes: int
    total_marks: int
    question_count: int
    practice_label: str
    weightage: list[WeightageEntrySchema]
    verified_at: datetime | None


class StudentModelPaperListResponse(BaseModel):
    """Paginated list of verified practice prediction papers for students."""

    items: list[StudentModelPaperListItem]
    total: int
    limit: int
    offset: int


class StudentModelPaperDetailResponse(BaseModel):
    """Interactive timed practice paper omitting answer keys until submission."""

    id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    title: str
    board_name: str
    duration_minutes: int
    total_marks: int
    practice_label: str
    weightage: list[WeightageEntrySchema]
    instructions: list[str]
    questions: list[StudentModelPaperQuestionView]
    verified_at: datetime | None


class PracticePaperAnswerItem(BaseModel):
    """Single student response for checking a prediction model paper."""

    model_config = ConfigDict(extra="forbid")

    question_no: int = Field(ge=1, le=100)
    selected_answer: str = Field(max_length=1000)


class SubmitModelPaperPracticeRequest(BaseModel):
    """Student practice submission payload."""

    model_config = ConfigDict(extra="forbid")

    answers: list[PracticePaperAnswerItem] = Field(min_length=1, max_length=100)


class PracticeQuestionFeedbackItem(BaseModel):
    """Per-question feedback revealed strictly after practice submission."""

    question_no: int
    prompt: str
    question_type: Literal["MCQ", "SHORT_ANSWER"]
    submitted_answer: str | None
    correct_key: str
    is_correct: bool
    marks_awarded: int
    max_marks: int
    explanation: str


class SubmitModelPaperPracticeResponse(BaseModel):
    """Practice score and post-submit answer explanations."""

    paper_id: uuid.UUID
    title: str
    practice_label: str
    earned_marks: int
    total_marks: int
    percentage: int
    results: list[PracticeQuestionFeedbackItem]


class SchoolChapterChoiceItem(BaseModel):
    """Minimal chapter metadata for School Admin Mind Map picker dropdowns."""

    id: uuid.UUID
    section_id: uuid.UUID
    subject_id: uuid.UUID
    class_name: str
    section_name: str
    subject_name: str
    title: str
    sequence_no: int


class SchoolChapterChoiceListResponse(BaseModel):
    """Paginated school syllabus chapter choices."""

    items: list[SchoolChapterChoiceItem]
    total: int
    limit: int
    offset: int
