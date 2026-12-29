"""Strict Pydantic schemas for plug-and-play AI Gateway inputs and outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictAIModel(BaseModel):
    """Base schema rejecting unexpected extra fields from model responses."""

    model_config = ConfigDict(extra="forbid")


class DoubtDraftInput(StrictAIModel):
    """Sanitized curriculum context for drafting a teacher doubt reply."""

    grade_level: str = Field(min_length=1, max_length=64)
    subject_name: str = Field(min_length=1, max_length=120)
    chapter_title: str = Field(min_length=1, max_length=160)
    lesson_summary: str = Field(default="", max_length=2000)
    sanitized_question: str = Field(min_length=1, max_length=2000)


class DoubtDraftOutput(StrictAIModel):
    """Structured teacher-only draft reply awaiting human review."""

    draft_answer: str = Field(min_length=1, max_length=4000)
    explanation_steps: list[str] = Field(min_length=1, max_length=8)
    suggested_keywords: list[str] = Field(default_factory=list, max_length=10)
    requires_teacher_review: Literal[True] = True


class QuizDifficultyMix(StrictAIModel):
    """Target count breakdown across quiz difficulty levels."""

    easy: int = Field(default=2, ge=0, le=20)
    medium: int = Field(default=2, ge=0, le=20)
    hard: int = Field(default=1, ge=0, le=20)


class QuizQuestionGenerateInput(StrictAIModel):
    """Sanitized inputs for generating unverified draft quiz questions."""

    grade_level: str = Field(min_length=1, max_length=64)
    subject_name: str = Field(min_length=1, max_length=120)
    chapter_title: str = Field(min_length=1, max_length=160)
    question_count: int = Field(default=5, ge=1, le=20)
    difficulty_mix: QuizDifficultyMix = Field(default_factory=QuizDifficultyMix)
    question_types: list[Literal["MCQ", "SHORT_ANSWER", "FILL_BLANK"]] = Field(
        default_factory=lambda: ["MCQ"],
        min_length=1,
        max_length=3,
    )


class QuestionOptionDraft(StrictAIModel):
    """Single choice option returned on MCQ drafts."""

    key: str = Field(min_length=1, max_length=8)
    text: str = Field(min_length=1, max_length=500)


class GeneratedQuestionItem(StrictAIModel):
    """AI-drafted question always flagged human_verified=False until approved."""

    prompt: str = Field(min_length=1, max_length=1500)
    question_type: Literal["MCQ", "SHORT_ANSWER", "FILL_BLANK", "LONG_ANSWER"] = "MCQ"
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    marks: int = Field(default=1, ge=1, le=20)
    options: list[QuestionOptionDraft] = Field(default_factory=list, max_length=6)
    correct_key: str = Field(min_length=1, max_length=256)
    explanation: str = Field(min_length=1, max_length=1500)
    human_verified: Literal[False] = False


class QuizQuestionsGenerateOutput(StrictAIModel):
    """Structured batch of AI-generated quiz questions."""

    items: list[GeneratedQuestionItem] = Field(min_length=1, max_length=20)


class BankQuestionCandidate(StrictAIModel):
    """Minimal PII-free metadata for an existing school question bank item."""

    question_id: str = Field(min_length=1, max_length=64)
    difficulty: Literal["EASY", "MEDIUM", "HARD"]
    marks: int = Field(ge=1, le=50)
    chapter_title: str = Field(min_length=1, max_length=160)


class QuestionPaperBuildInput(StrictAIModel):
    """Sanitized marks blueprint for drafting a question paper."""

    grade_level: str = Field(min_length=1, max_length=64)
    subject_name: str = Field(min_length=1, max_length=120)
    chapter_titles: list[str] = Field(min_length=1, max_length=20)
    total_marks: int = Field(gt=0, le=500)
    easy_marks: int = Field(ge=0, le=500)
    medium_marks: int = Field(ge=0, le=500)
    hard_marks: int = Field(ge=0, le=500)
    available_bank_items: list[BankQuestionCandidate] = Field(default_factory=list, max_length=200)


class PaperItemSelection(StrictAIModel):
    """Bank question chosen for a paper section."""

    question_id: str = Field(min_length=1, max_length=64)
    marks: int = Field(ge=1, le=50)
    difficulty: Literal["EASY", "MEDIUM", "HARD"]
    section_label: str = Field(min_length=1, max_length=32)


class QuestionPaperBuildOutput(StrictAIModel):
    """Balanced paper selection plus optional unverified supplemental drafts."""

    selected_items: list[PaperItemSelection] = Field(default_factory=list, max_length=100)
    supplemental_drafts: list[GeneratedQuestionItem] = Field(default_factory=list, max_length=30)
    total_marks: int = Field(gt=0, le=500)


class LessonSummaryInput(StrictAIModel):
    """Sanitized topic outline for drafting teacher lesson notes."""

    grade_level: str = Field(min_length=1, max_length=64)
    subject_name: str = Field(min_length=1, max_length=120)
    chapter_title: str = Field(min_length=1, max_length=160)
    topic_title: str = Field(min_length=1, max_length=160)
    raw_outline: str = Field(default="", max_length=2000)


class LessonSummaryOutput(StrictAIModel):
    """Editable lesson summary structure returned to the teacher."""

    key_concepts: list[str] = Field(min_length=1, max_length=8)
    simple_summary: str = Field(min_length=1, max_length=2000)
    real_world_example: str = Field(min_length=1, max_length=1000)
    check_prompt: str = Field(min_length=1, max_length=500)


class StudyHintInput(StrictAIModel):
    """Sanitized homework/topic cue for returning a Socratic study hint."""

    grade_level: str = Field(min_length=1, max_length=64)
    subject_name: str = Field(min_length=1, max_length=120)
    chapter_title: str = Field(min_length=1, max_length=160)
    sanitized_task_title: str = Field(min_length=1, max_length=500)


class StudyHintOutput(StrictAIModel):
    """Socratic hint structure with explicit educational disclaimer."""

    socratic_hint: str = Field(min_length=1, max_length=1500)
    steps: list[str] = Field(min_length=1, max_length=6)
    disclaimer: str = Field(min_length=1, max_length=300)
