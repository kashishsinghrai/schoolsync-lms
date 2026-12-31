"""Plug-and-play AI Gateway with mandatory PII scrubbing and strict JSON validation."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.models.enums import AITaskType
from app.models.syllabus import AIGenerationLog
from app.schemas.ai_gateway import (
    BankQuestionCandidate,
    DoubtDraftInput,
    DoubtDraftOutput,
    GeneratedQuestionItem,
    LessonSummaryInput,
    LessonSummaryOutput,
    MindMapEdgeDraft,
    MindMapInput,
    MindMapNodeDraft,
    MindMapOutput,
    ModelPaperQuestionDraft,
    PaperItemSelection,
    PredictionModelPaperInput,
    PredictionModelPaperOutput,
    QuestionOptionDraft,
    QuestionPaperBuildInput,
    QuestionPaperBuildOutput,
    QuizDifficultyMix,
    QuizQuestionGenerateInput,
    QuizQuestionsGenerateOutput,
    StudyHintInput,
    StudyHintOutput,
    WeightageEntryDraft,
)

logger = logging.getLogger("schoolsync.ai_gateway")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_INDIAN_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_INTL_PHONE_RE = re.compile(r"(?<!\d)\+\d{1,3}[\s-]?\d{6,12}(?!\d)")
_CARD_CODE_RE = re.compile(r"\b(?:SS|VS|CARD|CRD)[-_][A-Z0-9-]{3,24}\b", re.IGNORECASE)
_ADMISSION_NO_RE = re.compile(r"\bADM[-/_]?[0-9A-Z]{3,16}\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class PIISanitizationResult:
    """Result of stripping personal identifiers from outbound AI prompts."""

    sanitized_texts: dict[str, str]
    stripped_count: int


def _compile_identifier_patterns(known_identifiers: Iterable[str] | None) -> list[re.Pattern[str]]:
    """Build case-insensitive boundary patterns from exact names, codes, and ID tokens."""
    if not known_identifiers:
        return []
    tokens: set[str] = set()
    for raw in known_identifiers:
        cleaned = raw.strip()
        if len(cleaned) >= 3:
            tokens.add(cleaned)
        # Also split full names into individual parts >= 3 chars so first-name mentions scrub.
        if " " in cleaned:
            for part in cleaned.split():
                part_clean = part.strip(",.;:()[]{}")
                if len(part_clean) >= 3:
                    tokens.add(part_clean)
    # Longest patterns match first so full names redact as a single unit before partial words.
    ordered = sorted(tokens, key=len, reverse=True)
    return [
        re.compile(rf"(?<!\w){re.escape(token)}(?!\w)", re.IGNORECASE)
        for token in ordered
    ]


def sanitize_prompt_inputs(
    fields: dict[str, str],
    *,
    known_identifiers: Iterable[str] | None = None,
) -> PIISanitizationResult:
    """Scrub emails, phone numbers, card codes, admission numbers, and names from prompts."""
    id_patterns = _compile_identifier_patterns(known_identifiers)
    sanitized: dict[str, str] = {}
    total_stripped = 0

    for key, value in fields.items():
        text = value
        count = 0

        for pattern, replacement in (
            (_EMAIL_RE, "[REDACTED_EMAIL]"),
            (_INDIAN_PHONE_RE, "[REDACTED_PHONE]"),
            (_INTL_PHONE_RE, "[REDACTED_PHONE]"),
            (_CARD_CODE_RE, "[REDACTED_CARD]"),
            (_ADMISSION_NO_RE, "[REDACTED_ADMISSION_NO]"),
        ):
            text, hits = pattern.subn(replacement, text)
            count += hits

        for pattern in id_patterns:
            text, hits = pattern.subn("[REDACTED_PERSON]", text)
            count += hits

        sanitized[key] = text
        total_stripped += count

    return PIISanitizationResult(sanitized_texts=sanitized, stripped_count=total_stripped)


class AIGatewayProvider(ABC):
    """Abstract interface implemented by mock and custom OpenAI-compatible providers."""

    provider_name: str
    model_name: str

    @abstractmethod
    def draft_doubt_answer(self, payload: DoubtDraftInput) -> DoubtDraftOutput:
        """Return a teacher-only structured reply draft for a student doubt."""

    @abstractmethod
    def generate_quiz_questions(
        self,
        payload: QuizQuestionGenerateInput,
    ) -> QuizQuestionsGenerateOutput:
        """Return unverified draft quiz questions awaiting teacher review."""

    @abstractmethod
    def build_question_paper(
        self,
        payload: QuestionPaperBuildInput,
    ) -> QuestionPaperBuildOutput:
        """Select question bank items and supplemental drafts matching a marks blueprint."""

    @abstractmethod
    def summarize_lesson(self, payload: LessonSummaryInput) -> LessonSummaryOutput:
        """Return an editable lesson summary draft for teacher Lesson Page."""

    @abstractmethod
    def generate_study_hint(self, payload: StudyHintInput) -> StudyHintOutput:
        """Return a Socratic step hint for Student Study Mode without direct answers."""

    @abstractmethod
    def generate_mind_map(self, payload: MindMapInput) -> MindMapOutput:
        """Return a structured chapter concept mind map awaiting teacher verification."""

    @abstractmethod
    def generate_prediction_model_paper(
        self,
        payload: PredictionModelPaperInput,
    ) -> PredictionModelPaperOutput:
        """Return a board-neutral prediction practice draft awaiting teacher verification."""


class MockAIProvider(AIGatewayProvider):
    """Deterministic zero-network provider so UI, consent, and audit flows work end to end."""

    provider_name = "mock"
    model_name = "vidyasetu-mock-v1"

    def draft_doubt_answer(self, payload: DoubtDraftInput) -> DoubtDraftOutput:
        """Build a deterministic structured doubt draft grounded in the lesson context."""
        summary_ref = (
            f" Refer back to our class note: {payload.lesson_summary[:140]}."
            if payload.lesson_summary
            else ""
        )
        return DoubtDraftOutput(
            draft_answer=(
                f"In {payload.subject_name} ({payload.grade_level}) under chapter "
                f"'{payload.chapter_title}', start by breaking down the core rule behind: "
                f"{payload.sanitized_question[:180]}.{summary_ref} Work step by step and check "
                "units or conditions before finalizing."
            ),
            explanation_steps=[
                f"Identify the concept from {payload.chapter_title}.",
                "Write down the known facts or values given in the question.",
                "Apply the rule carefully and verify whether the answer makes practical sense.",
            ],
            suggested_keywords=[payload.subject_name, payload.chapter_title, "Concept Check"],
            requires_teacher_review=True,
        )

    def generate_quiz_questions(
        self,
        payload: QuizQuestionGenerateInput,
    ) -> QuizQuestionsGenerateOutput:
        """Build deterministic unverified quiz drafts matching requested counts and types."""
        difficulties: list[str] = (
            ["EASY"] * payload.difficulty_mix.easy
            + ["MEDIUM"] * payload.difficulty_mix.medium
            + ["HARD"] * payload.difficulty_mix.hard
        )
        if not difficulties:
            difficulties = ["MEDIUM"]

        items: list[GeneratedQuestionItem] = []
        for idx in range(payload.question_count):
            q_type = payload.question_types[idx % len(payload.question_types)]
            diff = difficulties[idx % len(difficulties)]
            options = (
                [
                    QuestionOptionDraft(
                        key="A",
                        text=f"Core principle of {payload.chapter_title} (Option A)",
                    ),
                    QuestionOptionDraft(key="B", text="Unrelated distracting statement"),
                    QuestionOptionDraft(key="C", text="Partial condition without unit"),
                    QuestionOptionDraft(key="D", text="Reversed cause and effect"),
                ]
                if q_type == "MCQ"
                else []
            )
            items.append(
                GeneratedQuestionItem(
                    prompt=(
                        f"[{payload.grade_level} {payload.subject_name}] Question {idx + 1}: "
                        f"Explain or identify a key idea from '{payload.chapter_title}'."
                    ),
                    question_type=q_type,
                    difficulty=diff,
                    marks=1 if q_type == "MCQ" else 2,
                    options=options,
                    correct_key="A" if q_type == "MCQ" else "Teacher key pending verification",
                    explanation=(
                        f"Connect this directly to the core concept covered in "
                        f"'{payload.chapter_title}'."
                    ),
                    human_verified=False,
                )
            )
        return QuizQuestionsGenerateOutput(items=items)

    def build_question_paper(
        self,
        payload: QuestionPaperBuildInput,
    ) -> QuestionPaperBuildOutput:
        """Greedily pick available bank questions by difficulty quota and draft remaining marks."""
        quotas = {
            "EASY": payload.easy_marks,
            "MEDIUM": payload.medium_marks,
            "HARD": payload.hard_marks,
        }
        selected: list[PaperItemSelection] = []
        remaining = dict(quotas)

        section_map = {"EASY": "Section A", "MEDIUM": "Section B", "HARD": "Section C"}
        for candidate in payload.available_bank_items:
            if candidate.marks <= remaining[candidate.difficulty]:
                selected.append(
                    PaperItemSelection(
                        question_id=candidate.question_id,
                        marks=candidate.marks,
                        difficulty=candidate.difficulty,
                        section_label=section_map[candidate.difficulty],
                    )
                )
                remaining[candidate.difficulty] -= candidate.marks

        drafts: list[GeneratedQuestionItem] = []
        chapter_name = payload.chapter_titles[0]
        for diff in ("EASY", "MEDIUM", "HARD"):
            deficit = remaining[diff]
            if deficit > 0:
                drafts.append(
                    GeneratedQuestionItem(
                        prompt=(
                            f"[{payload.grade_level} {payload.subject_name}] {diff.title()} "
                            f"question on {chapter_name}."
                        ),
                        question_type="SHORT_ANSWER" if diff != "EASY" else "MCQ",
                        difficulty=diff,
                        marks=deficit,
                        options=(
                            [
                                QuestionOptionDraft(
                                    key="A",
                                    text=f"Correct idea for {chapter_name}",
                                ),
                                QuestionOptionDraft(key="B", text="Common misconception"),
                            ]
                            if diff == "EASY"
                            else []
                        ),
                        correct_key="A" if diff == "EASY" else "See textbook explanation",
                        explanation=f"Covers {chapter_name} ({diff.lower()} level).",
                        human_verified=False,
                    )
                )

        return QuestionPaperBuildOutput(
            selected_items=selected,
            supplemental_drafts=drafts,
            total_marks=payload.total_marks,
        )

    def summarize_lesson(self, payload: LessonSummaryInput) -> LessonSummaryOutput:
        """Build a clean structured lesson summary draft grounded in chapter and topic titles."""
        outline_note = (
            f" Notes highlight: {payload.raw_outline[:140]}."
            if payload.raw_outline
            else ""
        )
        return LessonSummaryOutput(
            key_concepts=[
                f"Core meaning of {payload.topic_title}",
                f"How {payload.topic_title} connects to {payload.chapter_title}",
                "Key terms to remember for class discussion",
            ],
            simple_summary=(
                f"Today in {payload.grade_level} {payload.subject_name}, we explored "
                f"'{payload.topic_title}' under chapter '{payload.chapter_title}'.{outline_note} "
                "Students should be able to state the main idea in simple words and apply it "
                "to everyday examples."
            ),
            real_world_example=(
                f"Observe one everyday example around home or school that shows "
                f"'{payload.topic_title}' in action."
            ),
            check_prompt=f"In one sentence, explain why '{payload.topic_title}' matters.",
        )

    def generate_study_hint(self, payload: StudyHintInput) -> StudyHintOutput:
        """Return guided Socratic steps without handing out final answers."""
        return StudyHintOutput(
            socratic_hint=(
                f"Before jumping to the final answer for '{payload.sanitized_task_title}', "
                f"recall the main definition from {payload.chapter_title} and test one step at "
                "a time."
            ),
            steps=[
                f"Re-read what '{payload.sanitized_task_title}' is asking you to find.",
                f"Review your teacher's shared notes for {payload.chapter_title}.",
                "Try solving the first step yourself before checking the next part.",
            ],
            disclaimer=(
                "Study hint only: ask your teacher if you are still unsure after "
                "trying these steps."
            ),
        )

    def generate_mind_map(self, payload: MindMapInput) -> MindMapOutput:
        """Build a hierarchical chapter mind map draft across listed syllabus topics."""
        root_id = "n_root"
        nodes = [
            MindMapNodeDraft(
                id=root_id,
                label=payload.chapter_title[:115],
                summary=(
                    f"{payload.grade_level} {payload.subject_name} overview map for "
                    f"'{payload.chapter_title}'."
                ),
                parent_id=None,
                level=0,
            )
        ]
        edges: list[MindMapEdgeDraft] = []
        topics = [t.strip() for t in payload.topic_titles if t.strip()][:6] or [
            "Core Concepts",
            "Key Formulas & Rules",
            "Real-World Applications",
        ]
        for idx, topic in enumerate(topics, start=1):
            branch_id = f"n_{idx}"
            nodes.append(
                MindMapNodeDraft(
                    id=branch_id,
                    label=topic[:115],
                    summary=(
                        f"Key ideas and examples covering '{topic}' inside "
                        f"'{payload.chapter_title}'."
                    ),
                    parent_id=root_id,
                    level=1,
                )
            )
            edges.append(
                MindMapEdgeDraft(
                    id=f"e_{idx}",
                    source_id=root_id,
                    target_id=branch_id,
                    relation_label="includes",
                )
            )
            check_id = f"n_{idx}_tip"
            nodes.append(
                MindMapNodeDraft(
                    id=check_id,
                    label=f"Revision focus: {topic[:80]}",
                    summary=f"Practice recalling key definitions and solved steps for '{topic}'.",
                    parent_id=branch_id,
                    level=2,
                )
            )
            edges.append(
                MindMapEdgeDraft(
                    id=f"e_{idx}_tip",
                    source_id=branch_id,
                    target_id=check_id,
                    relation_label="reinforces",
                )
            )
        return MindMapOutput(nodes=nodes, edges=edges, human_verified=False)

    def generate_prediction_model_paper(
        self,
        payload: PredictionModelPaperInput,
    ) -> PredictionModelPaperOutput:
        """Build a weighted mock practice model paper grounded in chapter coverage."""
        chapters = [c.strip() for c in payload.chapter_titles if c.strip()][:8] or [
            f"{payload.subject_name} Core Units"
        ]
        n_chapters = len(chapters)
        base_pct = 100 // n_chapters
        pct_remainder = 100 % n_chapters

        weightage: list[WeightageEntryDraft] = []
        running_marks = 0
        for idx, chapter in enumerate(chapters):
            pct = base_pct + (1 if idx < pct_remainder else 0)
            if idx == n_chapters - 1:
                marks_alloc = max(1, payload.total_marks - running_marks)
            else:
                marks_alloc = max(1, round(payload.total_marks * pct / 100))
                if running_marks + marks_alloc >= payload.total_marks:
                    marks_alloc = 1
            running_marks += marks_alloc
            weightage.append(
                WeightageEntryDraft(
                    chapter_title=chapter,
                    weightage_percent=pct,
                    predicted_marks=marks_alloc,
                    trend_note=(
                        f"Weighted focus for {payload.board_name} ({payload.grade_level}) "
                        f"core assessment concepts in {chapter}."
                    ),
                )
            )

        questions: list[ModelPaperQuestionDraft] = []
        remaining = payload.total_marks
        q_no = 1
        while remaining > 0 and q_no <= 20:
            chapter = chapters[(q_no - 1) % n_chapters]
            is_mcq = remaining == 1 or q_no % 3 != 0
            if is_mcq:
                marks = min(2, remaining) if remaining >= 2 and q_no % 2 == 0 else 1
                diff = "EASY" if q_no <= 2 else "MEDIUM"
                options = [
                    QuestionOptionDraft(
                        key="A",
                        text=f"Verified foundational concept from {chapter}",
                    ),
                    QuestionOptionDraft(key="B", text="Partial definition without context"),
                    QuestionOptionDraft(key="C", text="Inverted cause-and-effect claim"),
                    QuestionOptionDraft(key="D", text="Unrelated topic property"),
                ]
                correct_key = "A"
            else:
                marks = min(4, remaining) if q_no < 18 else remaining
                diff = "HARD"
                options = []
                correct_key = f"Explain two core principles and an example from {chapter}."

            if q_no == 20 and remaining > marks:
                marks = remaining

            questions.append(
                ModelPaperQuestionDraft(
                    question_no=q_no,
                    prompt=(
                        f"[{payload.board_name} Practice · {chapter}] "
                        + (
                            f"Identify the statement that accurately reflects '{chapter}'."
                            if is_mcq
                            else f"Outline key steps and reasoning for '{chapter}'."
                        )
                    ),
                    question_type="MCQ" if is_mcq else "SHORT_ANSWER",
                    difficulty=diff,
                    marks=marks,
                    options=options,
                    correct_key=correct_key,
                    explanation=(
                        f"Review core concepts covered in '{chapter}' under {payload.subject_name}."
                    ),
                    chapter_title=chapter,
                )
            )
            remaining -= marks
            q_no += 1

        instructions = [
            f"Practice Draft — Teacher Verified ({payload.board_name}, {payload.grade_level}).",
            f"Suggested practice time: {payload.duration_minutes} minutes.",
            "This prediction model paper is for revision practice only.",
        ]
        return PredictionModelPaperOutput(
            weightage=weightage,
            instructions=instructions,
            questions=questions,
            human_verified=False,
            practice_label="Practice Draft — Teacher Verified",
        )


def _strip_json_fences(raw_text: str) -> str:
    """Remove optional ```json markdown code fences wrapped around LLM JSON output."""
    trimmed = raw_text.strip()
    if trimmed.startswith("```"):
        lines = trimmed.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        trimmed = "\n".join(lines).strip()
    return trimmed


class CustomLLMProvider(AIGatewayProvider):
    """OpenAI-compatible client skeleton for local vLLM/Ollama or custom institutional endpoints."""

    provider_name = "custom_llm"

    def __init__(
        self,
        *,
        base_url: str,
        model_name: str,
        api_key: str | None = None,
        timeout_seconds: int = 20,
        http_client: httpx.Client | None = None,
    ) -> None:
        """Store validated endpoint URL, model identifier, timeout, and optional API key."""
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self._api_key = api_key
        self.timeout_seconds = timeout_seconds
        self._http_client = http_client

    def _invoke_structured[OutputT: BaseModel](
        self,
        *,
        task_label: str,
        payload: BaseModel,
        output_cls: type[OutputT],
    ) -> OutputT:
        """Send sanitized payload to chat completions endpoint and validate strict JSON output."""
        endpoint = f"{self.base_url}/v1/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        schema_json = json.dumps(output_cls.model_json_schema())
        body = {
            "model": self.model_name,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"You are an educational assistant for task '{task_label}'. "
                        "Respond strictly with valid JSON matching this schema and no extra text: "
                        f"{schema_json}"
                    ),
                },
                {
                    "role": "user",
                    "content": payload.model_dump_json(),
                },
            ],
        }

        try:
            if self._http_client is not None:
                response = self._http_client.post(
                    endpoint,
                    headers=headers,
                    json=body,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(endpoint, headers=headers, json=body)
            response.raise_for_status()
            data = response.json()
            raw_content = data["choices"][0]["message"]["content"]
            return output_cls.model_validate_json(_strip_json_fences(raw_content))
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValidationError) as exc:
            logger.warning(
                "Custom LLM call failed (provider=%s, model=%s, task=%s, exc_type=%s)",
                self.provider_name,
                self.model_name,
                task_label,
                type(exc).__name__,
            )
            raise AppError(
                503,
                "AI_PROVIDER_UNAVAILABLE",
                "AI assistant is temporarily unavailable; please continue manually.",
            ) from exc

    def draft_doubt_answer(self, payload: DoubtDraftInput) -> DoubtDraftOutput:
        """Draft teacher doubt response via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="draft_doubt_answer",
            payload=payload,
            output_cls=DoubtDraftOutput,
        )

    def generate_quiz_questions(
        self,
        payload: QuizQuestionGenerateInput,
    ) -> QuizQuestionsGenerateOutput:
        """Generate unverified quiz drafts via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="generate_quiz_questions",
            payload=payload,
            output_cls=QuizQuestionsGenerateOutput,
        )

    def build_question_paper(
        self,
        payload: QuestionPaperBuildInput,
    ) -> QuestionPaperBuildOutput:
        """Build paper draft via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="build_question_paper",
            payload=payload,
            output_cls=QuestionPaperBuildOutput,
        )

    def summarize_lesson(self, payload: LessonSummaryInput) -> LessonSummaryOutput:
        """Draft lesson summary notes via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="summarize_lesson",
            payload=payload,
            output_cls=LessonSummaryOutput,
        )

    def generate_study_hint(self, payload: StudyHintInput) -> StudyHintOutput:
        """Generate Socratic study hint via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="generate_study_hint",
            payload=payload,
            output_cls=StudyHintOutput,
        )

    def generate_mind_map(self, payload: MindMapInput) -> MindMapOutput:
        """Draft a chapter mind map via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="generate_mind_map",
            payload=payload,
            output_cls=MindMapOutput,
        )

    def generate_prediction_model_paper(
        self,
        payload: PredictionModelPaperInput,
    ) -> PredictionModelPaperOutput:
        """Draft a prediction-based practice paper via configured custom LLM endpoint."""
        return self._invoke_structured(
            task_label="generate_prediction_model_paper",
            payload=payload,
            output_cls=PredictionModelPaperOutput,
        )


def build_ai_gateway(app_settings: Settings) -> AIGatewayProvider:
    """Instantiate configured AI Gateway provider cleanly from validated Settings."""
    app_settings.validate_ai_gateway_settings()
    if app_settings.ai_provider == "custom_llm":
        assert app_settings.custom_llm_url is not None  # noqa: S101
        api_key = (
            app_settings.custom_llm_api_key.get_secret_value()
            if app_settings.custom_llm_api_key is not None
            else None
        )
        return CustomLLMProvider(
            base_url=app_settings.custom_llm_url,
            model_name=app_settings.custom_llm_model,
            api_key=api_key,
            timeout_seconds=app_settings.ai_request_timeout_seconds,
        )
    return MockAIProvider()


def record_ai_generation_log(
    db: Session,
    *,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    task_type: AITaskType,
    provider_name: str,
    model_name: str,
    status: str,
    latency_ms: int,
    pii_stripped_fields: int,
    request_id: str | None = None,
) -> AIGenerationLog:
    """Persist an append-only PII-free AI Gateway execution trace."""
    row = AIGenerationLog(
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        task_type=task_type,
        provider_name=provider_name,
        model_name=model_name,
        status=status,
        latency_ms=max(0, latency_ms),
        pii_stripped_fields=max(0, pii_stripped_fields),
        request_id=request_id,
    )
    db.add(row)
    return row


def execute_ai_lesson_summary(
    db: Session,
    gateway: AIGatewayProvider,
    *,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_title: str,
    topic_title: str,
    raw_outline: str,
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> LessonSummaryOutput:
    """Run PII sanitization, invoke summarize_lesson, and log execution status without PII."""
    sanitized = sanitize_prompt_inputs(
        {"raw_outline": raw_outline, "topic_title": topic_title},
        known_identifiers=known_identifiers,
    )
    payload = LessonSummaryInput(
        grade_level=grade_level,
        subject_name=subject_name,
        chapter_title=chapter_title,
        topic_title=sanitized.sanitized_texts["topic_title"] or topic_title,
        raw_outline=sanitized.sanitized_texts["raw_outline"],
    )
    started = time.monotonic()
    try:
        output = gateway.summarize_lesson(payload)
    except AppError:
        latency_ms = int((time.monotonic() - started) * 1000)
        record_ai_generation_log(
            db,
            school_id=school_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            task_type=AITaskType.LESSON_SUMMARY,
            provider_name=gateway.provider_name,
            model_name=gateway.model_name,
            status="FALLBACK",
            latency_ms=latency_ms,
            pii_stripped_fields=sanitized.stripped_count,
            request_id=request_id,
        )
        db.commit()
        raise

    latency_ms = int((time.monotonic() - started) * 1000)
    record_ai_generation_log(
        db,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        task_type=AITaskType.LESSON_SUMMARY,
        provider_name=gateway.provider_name,
        model_name=gateway.model_name,
        status="SUCCESS",
        latency_ms=latency_ms,
        pii_stripped_fields=sanitized.stripped_count,
        request_id=request_id,
    )
    return output


def execute_ai_doubt_draft(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_title: str,
    lesson_summary: str,
    raw_question: str,
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[DoubtDraftOutput, int, str, str, str]:
    """Scrub personal identifiers, request a teacher-only doubt reply draft, and log metadata."""
    sanitized = sanitize_prompt_inputs(
        {
            "lesson_summary": lesson_summary,
            "raw_question": raw_question,
        },
        known_identifiers=known_identifiers,
    )
    payload = DoubtDraftInput(
        grade_level=grade_level,
        subject_name=subject_name,
        chapter_title=chapter_title,
        lesson_summary=sanitized.sanitized_texts["lesson_summary"][:2000],
        sanitized_question=sanitized.sanitized_texts["raw_question"][:2000],
    )

    started = time.perf_counter()
    used_provider = ai_gateway.provider_name
    used_model = ai_gateway.model_name
    ai_status = "SUCCESS"
    try:
        output = ai_gateway.draft_doubt_answer(payload)
    except (AppError, httpx.HTTPError, ValidationError, ValueError):
        logger.warning(
            "AI doubt draft provider failed (%s); falling back to deterministic mock draft.",
            ai_gateway.provider_name,
        )
        fallback = MockAIProvider()
        output = fallback.draft_doubt_answer(payload)
        used_provider = fallback.provider_name
        used_model = fallback.model_name
        ai_status = "FALLBACK"

    latency_ms = max(0, int((time.perf_counter() - started) * 1000))
    db.add(
        AIGenerationLog(
            school_id=school_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            task_type=AITaskType.DOUBT_DRAFT,
            provider_name=used_provider,
            model_name=used_model,
            status=ai_status,
            latency_ms=latency_ms,
            pii_stripped_fields=sanitized.stripped_count,
            request_id=request_id[:64] if request_id else None,
        )
    )
    db.flush()
    return output, sanitized.stripped_count, used_provider, used_model, ai_status


def _execute_gateway_with_fallback[TOut](
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    task_type: AITaskType,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    stripped_count: int,
    request_id: str | None,
    primary_call: object,
    fallback_call: object,
) -> tuple[TOut, str, str, str]:
    """Execute an AI task with MockAIProvider fallback and PII-free ledger persistence."""
    started = time.perf_counter()
    used_provider = ai_gateway.provider_name
    used_model = ai_gateway.model_name
    ai_status = "SUCCESS"
    try:
        output = primary_call()  # type: ignore[operator]
    except (AppError, httpx.HTTPError, ValidationError, ValueError):
        logger.warning(
            "AI provider failed on %s (%s); falling back to deterministic mock.",
            task_type.value,
            ai_gateway.provider_name,
        )
        fallback = MockAIProvider()
        output = fallback_call(fallback)  # type: ignore[operator]
        used_provider = fallback.provider_name
        used_model = fallback.model_name
        ai_status = "FALLBACK"

    latency_ms = max(0, int((time.perf_counter() - started) * 1000))
    db.add(
        AIGenerationLog(
            school_id=school_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            task_type=task_type,
            provider_name=used_provider,
            model_name=used_model,
            status=ai_status,
            latency_ms=latency_ms,
            pii_stripped_fields=max(0, stripped_count),
            request_id=request_id[:64] if request_id else None,
        )
    )
    db.flush()
    return output, used_provider, used_model, ai_status


def execute_ai_quiz_generate(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_title: str,
    question_count: int,
    difficulty_mix: QuizDifficultyMix,
    question_types: list[str],
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[QuizQuestionsGenerateOutput, int]:
    """Scrub curriculum labels and draft unverified quiz questions via AI Gateway."""
    sanitized = sanitize_prompt_inputs(
        {
            "grade_level": grade_level,
            "subject_name": subject_name,
            "chapter_title": chapter_title,
        },
        known_identifiers=known_identifiers,
    )
    valid_types = [t for t in question_types if t in {"MCQ", "SHORT_ANSWER", "FILL_BLANK"}]
    payload = QuizQuestionGenerateInput(
        grade_level=sanitized.sanitized_texts["grade_level"] or grade_level,
        subject_name=sanitized.sanitized_texts["subject_name"] or subject_name,
        chapter_title=sanitized.sanitized_texts["chapter_title"] or chapter_title,
        question_count=question_count,
        difficulty_mix=difficulty_mix,
        question_types=valid_types or ["MCQ"],  # type: ignore[arg-type]
    )
    output, _, _, _ = _execute_gateway_with_fallback(
        db,
        ai_gateway=ai_gateway,
        task_type=AITaskType.QUIZ_GENERATE,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        stripped_count=sanitized.stripped_count,
        request_id=request_id,
        primary_call=lambda: ai_gateway.generate_quiz_questions(payload),
        fallback_call=lambda fb: fb.generate_quiz_questions(payload),
    )
    return output, sanitized.stripped_count


def execute_ai_question_paper_draft(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_titles: list[str],
    total_marks: int,
    easy_marks: int,
    medium_marks: int,
    hard_marks: int,
    available_bank_items: list[BankQuestionCandidate],
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[QuestionPaperBuildOutput, int]:
    """Scrub prompt labels and draft a difficulty-weighted paper with Mock fallback."""
    chapter_fields = {f"chapter_{idx}": title for idx, title in enumerate(chapter_titles)}
    sanitized = sanitize_prompt_inputs(
        {"grade_level": grade_level, "subject_name": subject_name, **chapter_fields},
        known_identifiers=known_identifiers,
    )
    clean_chapters = [
        sanitized.sanitized_texts[f"chapter_{idx}"] or title
        for idx, title in enumerate(chapter_titles)
    ]
    payload = QuestionPaperBuildInput(
        grade_level=sanitized.sanitized_texts["grade_level"] or grade_level,
        subject_name=sanitized.sanitized_texts["subject_name"] or subject_name,
        chapter_titles=clean_chapters or ["Core Syllabus"],
        total_marks=total_marks,
        easy_marks=easy_marks,
        medium_marks=medium_marks,
        hard_marks=hard_marks,
        available_bank_items=available_bank_items[:200],
    )
    output, _, _, _ = _execute_gateway_with_fallback(
        db,
        ai_gateway=ai_gateway,
        task_type=AITaskType.QUESTION_PAPER,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        stripped_count=sanitized.stripped_count,
        request_id=request_id,
        primary_call=lambda: ai_gateway.build_question_paper(payload),
        fallback_call=lambda fb: fb.build_question_paper(payload),
    )
    return output, sanitized.stripped_count


def execute_ai_study_hint(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_title: str,
    raw_task_title: str,
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[StudyHintOutput, int]:
    """Scrub student/task identifiers and return a Socratic Study Mode hint."""
    sanitized = sanitize_prompt_inputs(
        {
            "grade_level": grade_level,
            "subject_name": subject_name,
            "chapter_title": chapter_title,
            "task_title": raw_task_title,
        },
        known_identifiers=known_identifiers,
    )
    raw_task = sanitized.sanitized_texts["task_title"] or "Current Study Task"
    payload = StudyHintInput(
        grade_level=sanitized.sanitized_texts["grade_level"] or grade_level,
        subject_name=sanitized.sanitized_texts["subject_name"] or subject_name,
        chapter_title=sanitized.sanitized_texts["chapter_title"] or chapter_title,
        sanitized_task_title=raw_task[:500],
    )
    output, _, _, _ = _execute_gateway_with_fallback(
        db,
        ai_gateway=ai_gateway,
        task_type=AITaskType.STUDY_HINT,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        stripped_count=sanitized.stripped_count,
        request_id=request_id,
        primary_call=lambda: ai_gateway.generate_study_hint(payload),
        fallback_call=lambda fb: fb.generate_study_hint(payload),
    )
    return output, sanitized.stripped_count


def execute_ai_mind_map(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    chapter_title: str,
    topic_titles: list[str],
    focus_notes: str = "",
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[MindMapOutput, int]:
    """Scrub curriculum labels and generate a draft chapter mind map with Mock fallback."""
    topic_fields = {f"topic_{idx}": title for idx, title in enumerate(topic_titles)}
    sanitized = sanitize_prompt_inputs(
        {
            "grade_level": grade_level,
            "subject_name": subject_name,
            "chapter_title": chapter_title,
            "focus_notes": focus_notes,
            **topic_fields,
        },
        known_identifiers=known_identifiers,
    )
    clean_topics = [
        sanitized.sanitized_texts[f"topic_{idx}"] or title
        for idx, title in enumerate(topic_titles)
    ]
    payload = MindMapInput(
        grade_level=sanitized.sanitized_texts["grade_level"] or grade_level,
        subject_name=sanitized.sanitized_texts["subject_name"] or subject_name,
        chapter_title=sanitized.sanitized_texts["chapter_title"] or chapter_title,
        topic_titles=clean_topics[:24],
        focus_notes=sanitized.sanitized_texts["focus_notes"][:1200],
    )
    output, _, _, _ = _execute_gateway_with_fallback(
        db,
        ai_gateway=ai_gateway,
        task_type=AITaskType.MIND_MAP,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        stripped_count=sanitized.stripped_count,
        request_id=request_id,
        primary_call=lambda: ai_gateway.generate_mind_map(payload),
        fallback_call=lambda fb: fb.generate_mind_map(payload),
    )
    return output, sanitized.stripped_count


def execute_ai_prediction_model_paper(
    db: Session,
    *,
    ai_gateway: AIGatewayProvider,
    school_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    grade_level: str,
    subject_name: str,
    board_name: str,
    chapter_titles: list[str],
    total_marks: int,
    duration_minutes: int,
    focus_notes: str = "",
    known_identifiers: Iterable[str] | None = None,
    request_id: str | None = None,
) -> tuple[PredictionModelPaperOutput, int]:
    """Scrub prompt inputs and draft a prediction model paper with Mock fallback."""
    chapter_fields = {f"chapter_{idx}": title for idx, title in enumerate(chapter_titles)}
    sanitized = sanitize_prompt_inputs(
        {
            "grade_level": grade_level,
            "subject_name": subject_name,
            "board_name": board_name,
            "focus_notes": focus_notes,
            **chapter_fields,
        },
        known_identifiers=known_identifiers,
    )
    clean_chapters = [
        sanitized.sanitized_texts[f"chapter_{idx}"] or title
        for idx, title in enumerate(chapter_titles)
    ]
    payload = PredictionModelPaperInput(
        grade_level=sanitized.sanitized_texts["grade_level"] or grade_level,
        subject_name=sanitized.sanitized_texts["subject_name"] or subject_name,
        board_name=sanitized.sanitized_texts["board_name"] or "General",
        chapter_titles=clean_chapters[:20] or ["Core Units"],
        total_marks=total_marks,
        duration_minutes=duration_minutes,
        focus_notes=sanitized.sanitized_texts["focus_notes"][:1200],
    )
    output, _, _, _ = _execute_gateway_with_fallback(
        db,
        ai_gateway=ai_gateway,
        task_type=AITaskType.PREDICTION_MODEL_PAPER,
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        stripped_count=sanitized.stripped_count,
        request_id=request_id,
        primary_call=lambda: ai_gateway.generate_prediction_model_paper(payload),
        fallback_call=lambda fb: fb.generate_prediction_model_paper(payload),
    )
    return output, sanitized.stripped_count
