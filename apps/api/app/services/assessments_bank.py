"""Services for Study Hints setting, question bank, quizzes, and question papers."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import SchoolClass, Section, StudentEnrolment
from app.models.assessments import (
    QuestionBankItem,
    QuestionPaper,
    QuestionPaperItem,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from app.models.enums import (
    ConsentType,
    EnrolmentStatus,
    PaperApprovalStatus,
    PublishStatus,
    QuestionDifficulty,
    QuestionType,
    QuizAttemptStatus,
    UserRole,
)
from app.models.school import School
from app.models.syllabus import SectionSubjectAssignment, Subject, SyllabusChapter, SyllabusTopic
from app.models.user import User
from app.schemas.ai_gateway import BankQuestionCandidate, QuizDifficultyMix
from app.schemas.assessments import (
    CreateQuestionBankRequest,
    CreateQuestionPaperRequest,
    CreateQuizRequest,
    DraftAIQuestionPaperRequest,
    GenerateAIQuizRequest,
    ParentQuizSummary,
    ParentQuizTrendItem,
    QuestionBankItemResponse,
    QuestionBankListResponse,
    QuestionOptionSchema,
    QuestionPaperItemView,
    QuestionPaperListResponse,
    QuestionPaperResponse,
    QuizAttemptQuestionResult,
    QuizAttemptSubmitResponse,
    QuizListResponse,
    QuizQuestionStaffItem,
    QuizStaffResponse,
    ReorderQuestionPaperRequest,
    ReviewQuestionPaperRequest,
    StudentQuizDetailResponse,
    StudentQuizListItem,
    StudentQuizListResponse,
    StudentQuizQuestionView,
    StudyHintsSettingResponse,
    SubmitQuizAttemptRequest,
    UpdateQuestionBankRequest,
    UpdateStudyHintsSettingRequest,
)
from app.services.ai_gateway import (
    AIGatewayProvider,
    execute_ai_question_paper_draft,
    execute_ai_quiz_generate,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.syllabus import (
    _assert_actor_section_subject_access,
    _require_school_id,
    _resolve_active_student_enrolment,
)


def _extract_options(raw_options: list[dict[str, str]] | None) -> list[QuestionOptionSchema]:
    if not raw_options:
        return []
    return [
        QuestionOptionSchema(key=str(item.get("key", "")), text=str(item.get("text", "")))
        for item in raw_options
        if item.get("key") is not None and item.get("text") is not None
    ]


def _extract_correct_key(raw_answer: dict[str, Any] | None) -> str | None:
    if not raw_answer:
        return None
    val = raw_answer.get("key")
    return str(val) if val is not None else None


def _assert_teacher_class_subject_access(
    db: Session,
    *,
    actor: User,
    school_id: uuid.UUID,
    class_id: uuid.UUID,
    subject_id: uuid.UUID,
) -> tuple[SchoolClass, Subject]:
    school_class = db.execute(
        select(SchoolClass).where(SchoolClass.school_id == school_id, SchoolClass.id == class_id)
    ).scalar_one_or_none()
    if school_class is None:
        raise AppError(404, "CLASS_NOT_FOUND", "Class not found.")

    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    if actor.role == UserRole.SCHOOL_ADMIN:
        return school_class, subject
    if actor.role != UserRole.TEACHER:
        raise AppError(403, "FORBIDDEN", "Teacher or school admin role required.")

    assigned_section = (
        db.execute(
            select(SectionSubjectAssignment.id)
            .join(
                Section,
                (Section.school_id == SectionSubjectAssignment.school_id)
                & (Section.id == SectionSubjectAssignment.section_id),
            )
            .where(
                SectionSubjectAssignment.school_id == school_id,
                Section.class_id == class_id,
                SectionSubjectAssignment.subject_id == subject_id,
                SectionSubjectAssignment.teacher_id == actor.id,
                SectionSubjectAssignment.is_active.is_(True),
            )
            .limit(1)
        ).scalar_one_or_none()
        is not None
    )
    if not assigned_section:
        raise AppError(
            403,
            "TEACHER_NOT_ASSIGNED_TO_SECTION",
            "You are not assigned to teach this subject for this class.",
        )
    return school_class, subject


def get_study_hints_setting(db: Session, *, school_admin: User) -> StudyHintsSettingResponse:
    """Return whether Study Mode AI hints are enabled for the school."""
    school_id = _require_school_id(school_admin)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    return StudyHintsSettingResponse(ai_study_hints_enabled=bool(school.ai_study_hints_enabled))


def update_study_hints_setting(
    db: Session,
    *,
    school_admin: User,
    payload: UpdateStudyHintsSettingRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudyHintsSettingResponse:
    """Enable or disable Study Mode AI hints for the school and record an audit entry."""
    school_id = _require_school_id(school_admin)
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    before_flag = bool(school.ai_study_hints_enabled)
    school.ai_study_hints_enabled = payload.ai_study_hints_enabled
    db.flush()

    record_audit_log(
        db,
        action="SCHOOL_STUDY_HINTS_UPDATED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"ai_study_hints_enabled": before_flag},
        after_state={"ai_study_hints_enabled": payload.ai_study_hints_enabled},
    )
    db.commit()
    return StudyHintsSettingResponse(ai_study_hints_enabled=bool(school.ai_study_hints_enabled))


def _hydrate_question_bank_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    items: list[QuestionBankItem],
) -> list[QuestionBankItemResponse]:
    if not items:
        return []
    class_ids = {item.class_id for item in items}
    subject_ids = {item.subject_id for item in items}
    chapter_ids = {item.chapter_id for item in items if item.chapter_id is not None}

    class_names = {
        cid: name
        for cid, name in db.execute(
            select(SchoolClass.id, SchoolClass.name).where(
                SchoolClass.school_id == school_id,
                SchoolClass.id.in_(class_ids),
            )
        ).all()
    }
    subject_names = {
        sid: name
        for sid, name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all()
    }
    chapter_titles = (
        {
            chid: title
            for chid, title in db.execute(
                select(SyllabusChapter.id, SyllabusChapter.title).where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.id.in_(chapter_ids),
                )
            ).all()
        }
        if chapter_ids
        else {}
    )
    return [
        QuestionBankItemResponse(
            id=item.id,
            class_id=item.class_id,
            class_name=class_names.get(item.class_id, "Class"),
            subject_id=item.subject_id,
            subject_name=subject_names.get(item.subject_id, "Subject"),
            chapter_id=item.chapter_id,
            chapter_title=chapter_titles.get(item.chapter_id) if item.chapter_id else None,
            question_type=item.question_type,
            difficulty=item.difficulty,
            marks=item.marks,
            prompt_text=item.prompt_text,
            options=_extract_options(item.options_json),
            correct_key=_extract_correct_key(item.correct_answer_json),
            explanation_text=item.explanation_text,
            ai_generated=item.ai_generated,
            human_verified=item.human_verified,
            created_at=item.created_at,
        )
        for item in items
    ]


def list_question_bank(
    db: Session,
    *,
    actor: User,
    class_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    difficulty: QuestionDifficulty | None,
    human_verified: bool | None,
    limit: int,
    offset: int,
) -> QuestionBankListResponse:
    """List paginated school-scoped question bank entries."""
    school_id = _require_school_id(actor)
    filters: list[Any] = [QuestionBankItem.school_id == school_id]
    if actor.role == UserRole.TEACHER:
        assigned_pairs = db.execute(
            select(Section.class_id, SectionSubjectAssignment.subject_id)
            .join(
                Section,
                (Section.school_id == SectionSubjectAssignment.school_id)
                & (Section.id == SectionSubjectAssignment.section_id),
            )
            .where(
                SectionSubjectAssignment.school_id == school_id,
                SectionSubjectAssignment.teacher_id == actor.id,
                SectionSubjectAssignment.is_active.is_(True),
            )
            .distinct()
        ).all()
        if not assigned_pairs:
            return QuestionBankListResponse(items=[], total=0, limit=limit, offset=offset)
        allowed_classes = {cid for cid, _ in assigned_pairs}
        allowed_subjects = {sid for _, sid in assigned_pairs}
        filters.append(QuestionBankItem.class_id.in_(allowed_classes))
        filters.append(QuestionBankItem.subject_id.in_(allowed_subjects))

    if class_id is not None:
        filters.append(QuestionBankItem.class_id == class_id)
    if subject_id is not None:
        filters.append(QuestionBankItem.subject_id == subject_id)
    if difficulty is not None:
        filters.append(QuestionBankItem.difficulty == difficulty)
    if human_verified is not None:
        filters.append(QuestionBankItem.human_verified.is_(human_verified))

    total = int(
        db.execute(select(func.count(QuestionBankItem.id)).where(*filters)).scalar_one()
    )
    rows = list(
        db.execute(
            select(QuestionBankItem)
            .where(*filters)
            .order_by(QuestionBankItem.created_at.desc(), QuestionBankItem.id.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return QuestionBankListResponse(
        items=_hydrate_question_bank_items(db, school_id=school_id, items=rows),
        total=total,
        limit=limit,
        offset=offset,
    )


def create_question_bank_item(
    db: Session,
    *,
    actor: User,
    payload: CreateQuestionBankRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionBankItemResponse:
    """Create a manually authored and verified question bank entry."""
    school_id = _require_school_id(actor)
    _assert_teacher_class_subject_access(
        db,
        actor=actor,
        school_id=school_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
    )
    if payload.chapter_id is not None:
        chapter = db.execute(
            select(SyllabusChapter).where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.id == payload.chapter_id,
                SyllabusChapter.subject_id == payload.subject_id,
            )
        ).scalar_one_or_none()
        if chapter is None:
            raise AppError(404, "CHAPTER_NOT_FOUND", "Syllabus chapter not found for subject.")

    item = QuestionBankItem(
        school_id=school_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        question_type=payload.question_type,
        difficulty=payload.difficulty,
        marks=payload.marks,
        prompt_text=payload.prompt_text,
        options_json=[opt.model_dump() for opt in payload.options] if payload.options else None,
        correct_answer_json={"key": payload.correct_key} if payload.correct_key else None,
        explanation_text=payload.explanation_text,
        ai_generated=False,
        human_verified=True,
        created_by_id=actor.id,
        verified_by_id=actor.id,
    )
    db.add(item)
    db.flush()

    record_audit_log(
        db,
        action="QUESTION_BANK_CREATED",
        entity_type="question_bank_item",
        entity_id=item.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"subject_id": item.subject_id, "difficulty": item.difficulty.value},
    )
    db.commit()
    return _hydrate_question_bank_items(db, school_id=school_id, items=[item])[0]


def update_question_bank_item(
    db: Session,
    *,
    actor: User,
    item_id: uuid.UUID,
    payload: UpdateQuestionBankRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionBankItemResponse:
    """Update a bank question or mark an AI draft as human-verified."""
    school_id = _require_school_id(actor)
    item = db.execute(
        select(QuestionBankItem)
        .where(QuestionBankItem.school_id == school_id, QuestionBankItem.id == item_id)
        .with_for_update()
    ).scalar_one_or_none()
    if item is None:
        raise AppError(404, "QUESTION_NOT_FOUND", "Question bank item not found.")

    _assert_teacher_class_subject_access(
        db,
        actor=actor,
        school_id=school_id,
        class_id=item.class_id,
        subject_id=item.subject_id,
    )

    if payload.difficulty is not None:
        item.difficulty = payload.difficulty
    if payload.marks is not None:
        item.marks = payload.marks
    if payload.prompt_text is not None:
        stripped_prompt = payload.prompt_text.strip()
        if len(stripped_prompt) < 3:
            raise AppError(400, "INVALID_PROMPT", "Question text must be at least 3 characters.")
        item.prompt_text = stripped_prompt
    if payload.options is not None:
        item.options_json = [opt.model_dump() for opt in payload.options]
    if payload.correct_key is not None:
        cleaned_key = payload.correct_key.strip()
        item.correct_answer_json = {"key": cleaned_key} if cleaned_key else None
    if payload.explanation_text is not None:
        item.explanation_text = payload.explanation_text.strip() or None

    if item.question_type == QuestionType.MCQ:
        opts = item.options_json or []
        key = _extract_correct_key(item.correct_answer_json)
        opt_keys = {str(opt.get("key", "")).upper() for opt in opts}
        if len(opts) < 2 or not key or key.upper() not in opt_keys:
            raise AppError(
                400,
                "INVALID_MCQ_OPTIONS",
                "MCQ questions require at least 2 options matching the answer key.",
            )

    if payload.mark_verified:
        item.human_verified = True
        item.verified_by_id = actor.id

    db.flush()
    record_audit_log(
        db,
        action="QUESTION_BANK_UPDATED",
        entity_type="question_bank_item",
        entity_id=item.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"human_verified": item.human_verified},
    )
    db.commit()
    return _hydrate_question_bank_items(db, school_id=school_id, items=[item])[0]


def _hydrate_staff_quiz(db: Session, *, school_id: uuid.UUID, quiz: Quiz) -> QuizStaffResponse:
    sec_row = db.execute(
        select(Section.name, SchoolClass.name, Subject.name)
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .join(Subject, (Subject.school_id == quiz.school_id) & (Subject.id == quiz.subject_id))
        .where(Section.school_id == school_id, Section.id == quiz.section_id)
    ).one()
    sec_name, class_name, subject_name = sec_row

    links = db.execute(
        select(QuizQuestion, QuestionBankItem)
        .join(
            QuestionBankItem,
            (QuestionBankItem.school_id == QuizQuestion.school_id)
            & (QuestionBankItem.id == QuizQuestion.question_id),
        )
        .where(QuizQuestion.school_id == school_id, QuizQuestion.quiz_id == quiz.id)
        .order_by(QuizQuestion.sequence_no.asc())
    ).all()

    questions: list[QuizQuestionStaffItem] = []
    total_marks = 0
    unverified_count = 0
    for link, item in links:
        effective_marks = link.marks_override if link.marks_override is not None else item.marks
        total_marks += effective_marks
        if not item.human_verified:
            unverified_count += 1
        questions.append(
            QuizQuestionStaffItem(
                question_id=item.id,
                sequence_no=link.sequence_no,
                marks=effective_marks,
                question_type=item.question_type,
                difficulty=item.difficulty,
                prompt_text=item.prompt_text,
                options=_extract_options(item.options_json),
                correct_key=_extract_correct_key(item.correct_answer_json),
                explanation_text=item.explanation_text,
                ai_generated=item.ai_generated,
                human_verified=item.human_verified,
            )
        )

    return QuizStaffResponse(
        id=quiz.id,
        section_id=quiz.section_id,
        class_name=class_name,
        section_name=sec_name,
        subject_id=quiz.subject_id,
        subject_name=subject_name,
        topic_id=quiz.topic_id,
        title=quiz.title,
        quiz_type=quiz.quiz_type,
        quiz_date=quiz.quiz_date,
        status=quiz.status,
        published_at=quiz.published_at,
        total_marks=total_marks,
        unverified_count=unverified_count,
        questions=questions,
    )


def list_staff_quizzes(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> QuizListResponse:
    """List section quizzes accessible to the caller (school-scoped)."""
    school_id = _require_school_id(actor)
    if section_id is not None:
        _assert_actor_section_subject_access(
            db,
            actor=actor,
            section_id=section_id,
            subject_id=subject_id,
        )

    filters: list[Any] = [Quiz.school_id == school_id]
    if actor.role == UserRole.TEACHER and section_id is None:
        assigned_sec_ids = list(
            db.execute(
                select(SectionSubjectAssignment.section_id).where(
                    SectionSubjectAssignment.school_id == school_id,
                    SectionSubjectAssignment.teacher_id == actor.id,
                    SectionSubjectAssignment.is_active.is_(True),
                )
            ).scalars()
        )
        if not assigned_sec_ids:
            return QuizListResponse(items=[], total=0, limit=limit, offset=offset)
        filters.append(Quiz.section_id.in_(assigned_sec_ids))

    if section_id is not None:
        filters.append(Quiz.section_id == section_id)
    if subject_id is not None:
        filters.append(Quiz.subject_id == subject_id)

    total = int(db.execute(select(func.count(Quiz.id)).where(*filters)).scalar_one())
    quizzes = list(
        db.execute(
            select(Quiz)
            .where(*filters)
            .order_by(Quiz.quiz_date.desc(), Quiz.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return QuizListResponse(
        items=[_hydrate_staff_quiz(db, school_id=school_id, quiz=q) for q in quizzes],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_quiz(
    db: Session,
    *,
    actor: User,
    payload: CreateQuizRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuizStaffResponse:
    """Create a DRAFT quiz linking existing question bank items cleanly."""
    school_id = _require_school_id(actor)
    _, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
    )
    if payload.topic_id is not None:
        topic = db.execute(
            select(SyllabusTopic).where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.id == payload.topic_id,
            )
        ).scalar_one_or_none()
        if topic is None:
            raise AppError(404, "TOPIC_NOT_FOUND", "Syllabus topic not found.")

    dedup_ids = list(dict.fromkeys(payload.question_ids))
    bank_items = {
        row.id: row
        for row in db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.school_id == school_id,
                QuestionBankItem.id.in_(dedup_ids),
            )
        ).scalars()
    }
    if len(bank_items) != len(dedup_ids):
        raise AppError(404, "QUESTION_NOT_FOUND", "One or more question bank items were not found.")

    for qid in dedup_ids:
        item = bank_items[qid]
        if item.class_id != school_class.id or item.subject_id != payload.subject_id:
            raise AppError(
                400,
                "QUESTION_SCOPE_MISMATCH",
                "Question bank item belongs to a different class or subject.",
            )

    quiz = Quiz(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        title=payload.title,
        quiz_type=payload.quiz_type,
        quiz_date=payload.quiz_date,
        status=PublishStatus.DRAFT,
        created_by_id=actor.id,
    )
    db.add(quiz)
    db.flush()

    for seq, qid in enumerate(dedup_ids, start=1):
        db.add(
            QuizQuestion(
                school_id=school_id,
                quiz_id=quiz.id,
                question_id=qid,
                sequence_no=seq,
            )
        )

    record_audit_log(
        db,
        action="QUIZ_CREATED",
        entity_type="quiz",
        entity_id=quiz.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"question_count": len(dedup_ids), "status": PublishStatus.DRAFT.value},
    )
    db.commit()
    return _hydrate_staff_quiz(db, school_id=school_id, quiz=quiz)


def generate_ai_quiz_draft(
    db: Session,
    *,
    actor: User,
    ai_gateway: AIGatewayProvider,
    payload: GenerateAIQuizRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuizStaffResponse:
    """Draft AI quiz questions marked human_verified=False and return a DRAFT quiz."""
    school_id = _require_school_id(actor)
    school, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
    )
    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == payload.subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    chapter_title = "Core Topic"
    if payload.chapter_id is not None:
        chapter = db.execute(
            select(SyllabusChapter).where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.id == payload.chapter_id,
            )
        ).scalar_one_or_none()
        if chapter is None:
            raise AppError(404, "CHAPTER_NOT_FOUND", "Syllabus chapter not found.")
        chapter_title = chapter.title

    generated, stripped_count = execute_ai_quiz_generate(
        db,
        ai_gateway=ai_gateway,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        chapter_title=chapter_title,
        question_count=payload.question_count,
        difficulty_mix=QuizDifficultyMix(
            easy=payload.easy_count,
            medium=payload.medium_count,
            hard=payload.hard_count,
        ),
        question_types=list(payload.question_types),
        known_identifiers=[item for item in (school.name, actor.full_name) if item],
        request_id=request_id,
    )

    quiz = Quiz(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        subject_id=subject.id,
        topic_id=payload.topic_id,
        title=payload.title,
        quiz_type=payload.quiz_type,
        quiz_date=payload.quiz_date,
        status=PublishStatus.DRAFT,
        created_by_id=actor.id,
    )
    db.add(quiz)
    db.flush()

    for seq, draft in enumerate(generated.items, start=1):
        # Always enforce human_verified=False on AI drafts so unreviewed items cannot publish.
        bank_item = QuestionBankItem(
            school_id=school_id,
            class_id=school_class.id,
            subject_id=subject.id,
            chapter_id=payload.chapter_id,
            question_type=QuestionType(draft.question_type),
            difficulty=QuestionDifficulty(draft.difficulty),
            marks=draft.marks,
            prompt_text=draft.prompt,
            options_json=(
                [opt.model_dump() for opt in draft.options] if draft.options else None
            ),
            correct_answer_json={"key": draft.correct_key},
            explanation_text=draft.explanation,
            ai_generated=True,
            human_verified=False,
            created_by_id=actor.id,
            verified_by_id=None,
        )
        db.add(bank_item)
        db.flush()
        db.add(
            QuizQuestion(
                school_id=school_id,
                quiz_id=quiz.id,
                question_id=bank_item.id,
                sequence_no=seq,
            )
        )

    record_audit_log(
        db,
        action="QUIZ_AI_DRAFTED",
        entity_type="quiz",
        entity_id=quiz.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "generated_count": len(generated.items),
            "pii_stripped_fields": stripped_count,
        },
    )
    db.commit()
    return _hydrate_staff_quiz(db, school_id=school_id, quiz=quiz)


def publish_quiz(
    db: Session,
    *,
    actor: User,
    quiz_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuizStaffResponse:
    """Publish a DRAFT quiz only after every linked question has human_verified=True."""
    school_id = _require_school_id(actor)
    quiz = db.execute(
        select(Quiz)
        .where(Quiz.school_id == school_id, Quiz.id == quiz_id)
        .with_for_update()
    ).scalar_one_or_none()
    if quiz is None:
        raise AppError(404, "QUIZ_NOT_FOUND", "Quiz not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=quiz.section_id,
        subject_id=quiz.subject_id,
    )
    if quiz.status != PublishStatus.DRAFT:
        raise AppError(409, "INVALID_QUIZ_STATUS", "Quiz has already been published.")

    linked_items = list(
        db.execute(
            select(QuestionBankItem)
            .join(
                QuizQuestion,
                (QuizQuestion.school_id == QuestionBankItem.school_id)
                & (QuizQuestion.question_id == QuestionBankItem.id),
            )
            .where(QuizQuestion.school_id == school_id, QuizQuestion.quiz_id == quiz.id)
        ).scalars()
    )
    if not linked_items:
        raise AppError(409, "QUIZ_EMPTY", "Add at least one question before publishing.")

    if any(not item.human_verified for item in linked_items):
        raise AppError(
            409,
            "UNVERIFIED_QUESTIONS_PRESENT",
            "Review and verify every AI-generated question before publishing this quiz.",
        )

    quiz.status = PublishStatus.PUBLISHED
    quiz.published_at = datetime.now(UTC)
    db.flush()

    record_audit_log(
        db,
        action="QUIZ_PUBLISHED",
        entity_type="quiz",
        entity_id=quiz.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"status": PublishStatus.PUBLISHED.value},
    )
    db.commit()
    return _hydrate_staff_quiz(db, school_id=school_id, quiz=quiz)


def _compute_quiz_attempt_response(
    *,
    quiz: Quiz,
    attempt: QuizAttempt,
    linked: list[tuple[QuizQuestion, QuestionBankItem]],
) -> QuizAttemptSubmitResponse:
    max_score_val = attempt.max_score if attempt.max_score is not None else Decimal("1")
    auto_score_val = attempt.auto_score if attempt.auto_score is not None else Decimal("0")
    pct = (
        int(((auto_score_val / max_score_val) * Decimal("100")).quantize(Decimal("1")))
        if max_score_val > 0
        else 0
    )

    results: list[QuizAttemptQuestionResult] = []
    for link, item in linked:
        q_marks = link.marks_override if link.marks_override is not None else item.marks
        submitted_raw = attempt.answers_json.get(str(item.id))
        submitted_ans = str(submitted_raw).strip() if submitted_raw is not None else None
        correct_key = _extract_correct_key(item.correct_answer_json)
        is_correct: bool | None = None
        awarded = Decimal("0.00")
        if correct_key is not None and item.question_type in (
            QuestionType.MCQ,
            QuestionType.FILL_BLANK,
        ):
            is_correct = bool(
                submitted_ans is not None
                and submitted_ans.casefold() == correct_key.strip().casefold()
            )
            if is_correct:
                awarded = Decimal(q_marks)
        results.append(
            QuizAttemptQuestionResult(
                question_id=item.id,
                sequence_no=link.sequence_no,
                submitted_answer=submitted_ans,
                correct_key=correct_key,
                is_correct=is_correct,
                awarded_marks=awarded,
                max_marks=q_marks,
                explanation_text=item.explanation_text,
            )
        )

    return QuizAttemptSubmitResponse(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        status=attempt.status,
        auto_score=auto_score_val,
        max_score=max_score_val,
        percentage=pct,
        submitted_at=attempt.submitted_at or attempt.updated_at,
        results=results,
    )


def list_student_quizzes(
    db: Session,
    *,
    student: User,
    limit: int,
    offset: int,
) -> StudentQuizListResponse:
    """List PUBLISHED quizzes for the consented student's active section without answer keys."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=student.id,
    )
    if enrolment is None:
        return StudentQuizListResponse(items=[], total=0, limit=limit, offset=offset)

    section, _, _ = enrolment
    filters = [
        Quiz.school_id == school_id,
        Quiz.section_id == section.id,
        Quiz.status.in_((PublishStatus.PUBLISHED, PublishStatus.LOCKED)),
    ]
    total = int(db.execute(select(func.count(Quiz.id)).where(*filters)).scalar_one())
    quizzes = list(
        db.execute(
            select(Quiz)
            .where(*filters)
            .order_by(Quiz.quiz_date.desc(), Quiz.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    if not quizzes:
        return StudentQuizListResponse(items=[], total=total, limit=limit, offset=offset)

    quiz_ids = [q.id for q in quizzes]
    subj_ids = {q.subject_id for q in quizzes}
    subject_names = {
        sid: name
        for sid, name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subj_ids),
            )
        ).all()
    }
    stats_map: dict[uuid.UUID, tuple[int, int]] = defaultdict(lambda: (0, 0))
    for qid, q_marks, override_marks in db.execute(
        select(QuizQuestion.quiz_id, QuestionBankItem.marks, QuizQuestion.marks_override)
        .join(
            QuestionBankItem,
            (QuestionBankItem.school_id == QuizQuestion.school_id)
            & (QuestionBankItem.id == QuizQuestion.question_id),
        )
        .where(QuizQuestion.school_id == school_id, QuizQuestion.quiz_id.in_(quiz_ids))
    ).all():
        cnt, score_sum = stats_map[qid]
        stats_map[qid] = (cnt + 1, score_sum + (override_marks or q_marks))

    attempt_map = {
        att.quiz_id: att
        for att in db.execute(
            select(QuizAttempt).where(
                QuizAttempt.school_id == school_id,
                QuizAttempt.student_id == student.id,
                QuizAttempt.quiz_id.in_(quiz_ids),
            )
        ).scalars()
    }

    items = []
    for quiz in quizzes:
        q_count, total_marks = stats_map[quiz.id]
        att = attempt_map.get(quiz.id)
        items.append(
            StudentQuizListItem(
                id=quiz.id,
                section_id=quiz.section_id,
                subject_id=quiz.subject_id,
                subject_name=subject_names.get(quiz.subject_id, "Subject"),
                title=quiz.title,
                quiz_type=quiz.quiz_type,
                quiz_date=quiz.quiz_date,
                question_count=q_count,
                total_marks=total_marks,
                attempt_status=att.status if att else None,
                auto_score=att.auto_score if att else None,
                max_score=att.max_score if att else None,
                submitted_at=att.submitted_at if att else None,
            )
        )
    return StudentQuizListResponse(items=items, total=total, limit=limit, offset=offset)


def _load_published_quiz_for_student(
    db: Session,
    *,
    school_id: uuid.UUID,
    student: User,
    quiz_id: uuid.UUID,
) -> tuple[Quiz, str, list[tuple[QuizQuestion, QuestionBankItem]]]:
    quiz = db.execute(
        select(Quiz).where(
            Quiz.school_id == school_id,
            Quiz.id == quiz_id,
            Quiz.status.in_((PublishStatus.PUBLISHED, PublishStatus.LOCKED)),
        )
    ).scalar_one_or_none()
    if quiz is None:
        raise AppError(404, "QUIZ_NOT_FOUND", "Published quiz not found.")

    enrolled = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == quiz.section_id,
            StudentEnrolment.student_id == student.id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if enrolled is None:
        raise AppError(403, "FORBIDDEN", "You are not enrolled in this quiz section.")

    subject_name = db.execute(
        select(Subject.name).where(Subject.school_id == school_id, Subject.id == quiz.subject_id)
    ).scalar_one()

    links = list(
        db.execute(
            select(QuizQuestion, QuestionBankItem)
            .join(
                QuestionBankItem,
                (QuestionBankItem.school_id == QuizQuestion.school_id)
                & (QuestionBankItem.id == QuizQuestion.question_id),
            )
            .where(QuizQuestion.school_id == school_id, QuizQuestion.quiz_id == quiz.id)
            .order_by(QuizQuestion.sequence_no.asc())
        ).all()
    )
    return quiz, subject_name, [(link, item) for link, item in links]


def get_student_quiz_detail(
    db: Session,
    *,
    student: User,
    quiz_id: uuid.UUID,
) -> StudentQuizDetailResponse:
    """Return student quiz questions without answer keys until attempt is SUBMITTED."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    quiz, subject_name, linked = _load_published_quiz_for_student(
        db,
        school_id=school_id,
        student=student,
        quiz_id=quiz_id,
    )

    attempt = db.execute(
        select(QuizAttempt).where(
            QuizAttempt.school_id == school_id,
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.student_id == student.id,
        )
    ).scalar_one_or_none()

    total_marks = sum(
        (link.marks_override if link.marks_override is not None else item.marks)
        for link, item in linked
    )
    question_views = [
        StudentQuizQuestionView(
            question_id=item.id,
            sequence_no=link.sequence_no,
            question_type=item.question_type,
            difficulty=item.difficulty,
            marks=link.marks_override if link.marks_override is not None else item.marks,
            prompt_text=item.prompt_text,
            options=_extract_options(item.options_json),
        )
        for link, item in linked
    ]
    submitted_result = (
        _compute_quiz_attempt_response(quiz=quiz, attempt=attempt, linked=linked)
        if attempt is not None and attempt.status == QuizAttemptStatus.SUBMITTED
        else None
    )
    return StudentQuizDetailResponse(
        id=quiz.id,
        subject_id=quiz.subject_id,
        subject_name=subject_name,
        title=quiz.title,
        quiz_type=quiz.quiz_type,
        quiz_date=quiz.quiz_date,
        total_marks=total_marks,
        questions=question_views,
        attempt=submitted_result,
    )


def submit_student_quiz(
    db: Session,
    *,
    student: User,
    quiz_id: uuid.UUID,
    payload: SubmitQuizAttemptRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuizAttemptSubmitResponse:
    """Idempotently auto-score and lock a student quiz submission."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    quiz, _, linked = _load_published_quiz_for_student(
        db,
        school_id=school_id,
        student=student,
        quiz_id=quiz_id,
    )

    attempt = db.execute(
        select(QuizAttempt)
        .where(
            QuizAttempt.school_id == school_id,
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()

    normalized_answers = {
        str(k): str(v).strip()
        for k, v in payload.answers.items()
        if str(v).strip()
    }
    if attempt is not None and attempt.status == QuizAttemptStatus.SUBMITTED:
        if (
            payload.client_request_id
            and attempt.client_request_id == payload.client_request_id
            and attempt.answers_json == normalized_answers
        ):
            return _compute_quiz_attempt_response(quiz=quiz, attempt=attempt, linked=linked)
        raise AppError(
            409,
            "QUIZ_ALREADY_SUBMITTED",
            "You have already submitted answers for this quiz.",
        )

    if quiz.status == PublishStatus.LOCKED:
        raise AppError(403, "QUIZ_LOCKED", "This quiz is closed for new submissions.")

    max_score = Decimal("0.00")
    auto_score = Decimal("0.00")
    valid_qids = {str(item.id): (link, item) for link, item in linked}
    filtered_answers = {k: v for k, v in normalized_answers.items() if k in valid_qids}

    for qid_str, (link, item) in valid_qids.items():
        q_marks = Decimal(link.marks_override if link.marks_override is not None else item.marks)
        max_score += q_marks
        correct_key = _extract_correct_key(item.correct_answer_json)
        submitted_ans = filtered_answers.get(qid_str)
        if (
            correct_key is not None
            and submitted_ans is not None
            and item.question_type in (QuestionType.MCQ, QuestionType.FILL_BLANK)
            and submitted_ans.casefold() == correct_key.strip().casefold()
        ):
            auto_score += q_marks

    now = datetime.now(UTC)
    if attempt is None:
        attempt = QuizAttempt(
            school_id=school_id,
            quiz_id=quiz.id,
            student_id=student.id,
            answers_json=filtered_answers,
            auto_score=auto_score,
            max_score=max_score,
            status=QuizAttemptStatus.SUBMITTED,
            submitted_at=now,
            client_request_id=payload.client_request_id,
        )
        db.add(attempt)
    else:
        attempt.answers_json = filtered_answers
        attempt.auto_score = auto_score
        attempt.max_score = max_score
        attempt.status = QuizAttemptStatus.SUBMITTED
        attempt.submitted_at = now
        attempt.client_request_id = payload.client_request_id

    try:
        db.flush()
    except IntegrityError as exc:
        raise AppError(
            409,
            "QUIZ_ALREADY_SUBMITTED",
            "Quiz submission already recorded.",
        ) from exc

    record_audit_log(
        db,
        action="QUIZ_ATTEMPT_SUBMITTED",
        entity_type="quiz_attempt",
        entity_id=attempt.id,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": student.id,
            "quiz_id": quiz.id,
            "auto_score": str(auto_score),
            "max_score": str(max_score),
        },
    )
    db.commit()
    return _compute_quiz_attempt_response(quiz=quiz, attempt=attempt, linked=linked)


def _hydrate_question_paper(
    db: Session,
    *,
    school_id: uuid.UUID,
    paper: QuestionPaper,
) -> QuestionPaperResponse:
    sec_name, class_name, subject_name = db.execute(
        select(Section.name, SchoolClass.name, Subject.name)
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .join(Subject, (Subject.school_id == paper.school_id) & (Subject.id == paper.subject_id))
        .where(Section.school_id == school_id, Section.id == paper.section_id)
    ).one()

    links = db.execute(
        select(QuestionPaperItem, QuestionBankItem)
        .join(
            QuestionBankItem,
            (QuestionBankItem.school_id == QuestionPaperItem.school_id)
            & (QuestionBankItem.id == QuestionPaperItem.question_id),
        )
        .where(
            QuestionPaperItem.school_id == school_id,
            QuestionPaperItem.paper_id == paper.id,
        )
        .order_by(QuestionPaperItem.sequence_no.asc())
    ).all()

    items_view: list[QuestionPaperItemView] = []
    unverified_count = 0
    for link, q_item in links:
        if not q_item.human_verified:
            unverified_count += 1
        items_view.append(
            QuestionPaperItemView(
                question_id=q_item.id,
                sequence_no=link.sequence_no,
                marks=link.marks,
                section_label=link.section_label,
                question_type=q_item.question_type,
                difficulty=q_item.difficulty,
                prompt_text=q_item.prompt_text,
                ai_generated=q_item.ai_generated,
                human_verified=q_item.human_verified,
            )
        )

    return QuestionPaperResponse(
        id=paper.id,
        section_id=paper.section_id,
        class_name=class_name,
        section_name=sec_name,
        subject_id=paper.subject_id,
        subject_name=subject_name,
        title=paper.title,
        total_marks=paper.total_marks,
        easy_marks=paper.easy_marks,
        medium_marks=paper.medium_marks,
        hard_marks=paper.hard_marks,
        status=paper.status,
        ai_assisted=paper.ai_assisted,
        unverified_count=unverified_count,
        review_note=paper.review_note,
        reviewed_at=paper.reviewed_at,
        created_at=paper.created_at,
        items=items_view,
    )


def list_question_papers(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID | None,
    status_filter: PaperApprovalStatus | None,
    limit: int,
    offset: int,
) -> QuestionPaperListResponse:
    """List question papers scoped by school and optional teacher assignment."""
    school_id = _require_school_id(actor)
    if section_id is not None:
        _assert_actor_section_subject_access(db, actor=actor, section_id=section_id)

    filters: list[Any] = [QuestionPaper.school_id == school_id]
    if actor.role == UserRole.TEACHER and section_id is None:
        assigned_sec_ids = list(
            db.execute(
                select(SectionSubjectAssignment.section_id).where(
                    SectionSubjectAssignment.school_id == school_id,
                    SectionSubjectAssignment.teacher_id == actor.id,
                    SectionSubjectAssignment.is_active.is_(True),
                )
            ).scalars()
        )
        if not assigned_sec_ids:
            return QuestionPaperListResponse(items=[], total=0, limit=limit, offset=offset)
        filters.append(QuestionPaper.section_id.in_(assigned_sec_ids))
    if section_id is not None:
        filters.append(QuestionPaper.section_id == section_id)
    if status_filter is not None:
        filters.append(QuestionPaper.status == status_filter)

    total = int(db.execute(select(func.count(QuestionPaper.id)).where(*filters)).scalar_one())
    papers = list(
        db.execute(
            select(QuestionPaper)
            .where(*filters)
            .order_by(QuestionPaper.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return QuestionPaperListResponse(
        items=[_hydrate_question_paper(db, school_id=school_id, paper=p) for p in papers],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_question_paper(
    db: Session,
    *,
    actor: User,
    paper_id: uuid.UUID,
) -> QuestionPaperResponse:
    """Return one hydrated question paper if accessible to the caller."""
    school_id = _require_school_id(actor)
    paper = db.execute(
        select(QuestionPaper).where(
            QuestionPaper.school_id == school_id,
            QuestionPaper.id == paper_id,
        )
    ).scalar_one_or_none()
    if paper is None:
        raise AppError(404, "QUESTION_PAPER_NOT_FOUND", "Question paper not found.")
    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=paper.section_id,
        subject_id=paper.subject_id,
    )
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def create_question_paper(
    db: Session,
    *,
    actor: User,
    payload: CreateQuestionPaperRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionPaperResponse:
    """Create a teacher question paper directly from question bank items."""
    school_id = _require_school_id(actor)
    _, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
    )
    total_marks = payload.easy_marks + payload.medium_marks + payload.hard_marks
    if total_marks <= 0:
        raise AppError(400, "INVALID_MARKS_SPLIT", "Total marks must be greater than 0.")
    item_total = sum(entry.marks for entry in payload.items)
    if item_total != total_marks:
        raise AppError(
            400,
            "MARKS_MISMATCH",
            f"Question marks ({item_total}) must equal total paper marks ({total_marks}).",
        )

    item_ids = [entry.question_id for entry in payload.items]
    bank_map = {
        row.id: row
        for row in db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.school_id == school_id,
                QuestionBankItem.id.in_(item_ids),
            )
        ).scalars()
    }
    if len(bank_map) != len(set(item_ids)):
        raise AppError(404, "QUESTION_NOT_FOUND", "One or more question bank items were not found.")
    for q_item in bank_map.values():
        if q_item.class_id != school_class.id or q_item.subject_id != payload.subject_id:
            raise AppError(
                400,
                "QUESTION_SCOPE_MISMATCH",
                "Question belongs to wrong class/subject.",
            )

    paper = QuestionPaper(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        total_marks=total_marks,
        easy_marks=payload.easy_marks,
        medium_marks=payload.medium_marks,
        hard_marks=payload.hard_marks,
        status=PaperApprovalStatus.DRAFT,
        ai_assisted=False,
        created_by_id=actor.id,
    )
    db.add(paper)
    db.flush()

    for seq, entry in enumerate(payload.items, start=1):
        db.add(
            QuestionPaperItem(
                school_id=school_id,
                paper_id=paper.id,
                question_id=entry.question_id,
                sequence_no=seq,
                marks=entry.marks,
                section_label=entry.section_label,
            )
        )

    record_audit_log(
        db,
        action="QUESTION_PAPER_CREATED",
        entity_type="question_paper",
        entity_id=paper.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"total_marks": total_marks},
    )
    db.commit()
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def draft_ai_question_paper(
    db: Session,
    *,
    actor: User,
    ai_gateway: AIGatewayProvider,
    payload: DraftAIQuestionPaperRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionPaperResponse:
    """Assemble a DRAFT question paper from verified bank items plus AI drafts."""
    school_id = _require_school_id(actor)
    school, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
    )
    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == payload.subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    chapter_rows: list[SyllabusChapter] = []
    if payload.chapter_ids:
        chapter_rows = list(
            db.execute(
                select(SyllabusChapter).where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.id.in_(payload.chapter_ids),
                    SyllabusChapter.subject_id == subject.id,
                )
            ).scalars()
        )
        if len(chapter_rows) != len(set(payload.chapter_ids)):
            raise AppError(404, "CHAPTER_NOT_FOUND", "One or more syllabus chapters not found.")
    else:
        chapter_rows = list(
            db.execute(
                select(SyllabusChapter)
                .where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.section_id == section.id,
                    SyllabusChapter.subject_id == subject.id,
                )
                .order_by(SyllabusChapter.sequence_no.asc())
            ).scalars()
        )

    chapter_titles = [ch.title for ch in chapter_rows] or [f"{subject.name} Core Syllabus"]
    chapter_title_map = {ch.id: ch.title for ch in chapter_rows}

    bank_candidates = list(
        db.execute(
            select(QuestionBankItem)
            .where(
                QuestionBankItem.school_id == school_id,
                QuestionBankItem.class_id == school_class.id,
                QuestionBankItem.subject_id == subject.id,
                QuestionBankItem.human_verified.is_(True),
            )
            .limit(100)
        ).scalars()
    )
    bank_by_str_id = {str(b.id): b for b in bank_candidates}
    total_marks = payload.easy_marks + payload.medium_marks + payload.hard_marks

    draft_out, stripped_count = execute_ai_question_paper_draft(
        db,
        ai_gateway=ai_gateway,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        chapter_titles=chapter_titles,
        total_marks=total_marks,
        easy_marks=payload.easy_marks,
        medium_marks=payload.medium_marks,
        hard_marks=payload.hard_marks,
        available_bank_items=[
            BankQuestionCandidate(
                question_id=str(b.id),
                difficulty=b.difficulty.value,  # type: ignore[arg-type]
                marks=b.marks,
                chapter_title=chapter_title_map.get(b.chapter_id, chapter_titles[0])
                if b.chapter_id
                else chapter_titles[0],
            )
            for b in bank_candidates
        ],
        known_identifiers=[item for item in (school.name, actor.full_name) if item],
        request_id=request_id,
    )

    paper = QuestionPaper(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        subject_id=subject.id,
        title=payload.title,
        total_marks=total_marks,
        easy_marks=payload.easy_marks,
        medium_marks=payload.medium_marks,
        hard_marks=payload.hard_marks,
        status=PaperApprovalStatus.DRAFT,
        ai_assisted=True,
        created_by_id=actor.id,
    )
    db.add(paper)
    db.flush()

    seq = 1
    used_qids: set[uuid.UUID] = set()
    allocated_marks = 0
    for sel in draft_out.selected_items:
        matched = bank_by_str_id.get(sel.question_id)
        if matched is None or matched.id in used_qids:
            continue
        if allocated_marks + sel.marks > total_marks:
            continue
        used_qids.add(matched.id)
        allocated_marks += sel.marks
        db.add(
            QuestionPaperItem(
                school_id=school_id,
                paper_id=paper.id,
                question_id=matched.id,
                sequence_no=seq,
                marks=sel.marks,
                section_label=sel.section_label,
            )
        )
        seq += 1

    # Create supplemental unverified items cleanly to match remaining paper marks.
    for draft in draft_out.supplemental_drafts:
        if allocated_marks >= total_marks:
            break
        remaining = total_marks - allocated_marks
        item_marks = min(draft.marks, remaining)
        bank_item = QuestionBankItem(
            school_id=school_id,
            class_id=school_class.id,
            subject_id=subject.id,
            chapter_id=chapter_rows[0].id if chapter_rows else None,
            question_type=QuestionType(draft.question_type),
            difficulty=QuestionDifficulty(draft.difficulty),
            marks=item_marks,
            prompt_text=draft.prompt,
            options_json=([opt.model_dump() for opt in draft.options] if draft.options else None),
            correct_answer_json={"key": draft.correct_key},
            explanation_text=draft.explanation,
            ai_generated=True,
            human_verified=False,
            created_by_id=actor.id,
            verified_by_id=None,
        )
        db.add(bank_item)
        db.flush()
        allocated_marks += item_marks
        db.add(
            QuestionPaperItem(
                school_id=school_id,
                paper_id=paper.id,
                question_id=bank_item.id,
                sequence_no=seq,
                marks=item_marks,
                section_label="Section B",
            )
        )
        seq += 1

    if allocated_marks < total_marks:
        deficit = total_marks - allocated_marks
        fallback_item = QuestionBankItem(
            school_id=school_id,
            class_id=school_class.id,
            subject_id=subject.id,
            chapter_id=chapter_rows[0].id if chapter_rows else None,
            question_type=QuestionType.SHORT_ANSWER,
            difficulty=QuestionDifficulty.MEDIUM,
            marks=deficit,
            prompt_text=f"Explain one key concept from {chapter_titles[0]} with an example.",
            options_json=None,
            correct_answer_json={"key": "Clear explanation with a valid curriculum example"},
            explanation_text="Verify expected rubric points before approval.",
            ai_generated=True,
            human_verified=False,
            created_by_id=actor.id,
            verified_by_id=None,
        )
        db.add(fallback_item)
        db.flush()
        db.add(
            QuestionPaperItem(
                school_id=school_id,
                paper_id=paper.id,
                question_id=fallback_item.id,
                sequence_no=seq,
                marks=deficit,
                section_label="Section C",
            )
        )

    record_audit_log(
        db,
        action="QUESTION_PAPER_AI_DRAFTED",
        entity_type="question_paper",
        entity_id=paper.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"total_marks": total_marks, "pii_stripped_fields": stripped_count},
    )
    db.commit()
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def shuffle_question_paper(
    db: Session,
    *,
    actor: User,
    paper_id: uuid.UUID,
    payload: ReorderQuestionPaperRequest,
) -> QuestionPaperResponse:
    """Reorder existing items on a DRAFT question paper cleanly."""
    school_id = _require_school_id(actor)
    paper = db.execute(
        select(QuestionPaper)
        .where(QuestionPaper.school_id == school_id, QuestionPaper.id == paper_id)
        .with_for_update()
    ).scalar_one_or_none()
    if paper is None:
        raise AppError(404, "QUESTION_PAPER_NOT_FOUND", "Question paper not found.")
    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=paper.section_id,
        subject_id=paper.subject_id,
    )
    if paper.status != PaperApprovalStatus.DRAFT:
        raise AppError(409, "INVALID_PAPER_STATUS", "Only DRAFT question papers can be reordered.")

    items = list(
        db.execute(
            select(QuestionPaperItem)
            .where(
                QuestionPaperItem.school_id == school_id,
                QuestionPaperItem.paper_id == paper.id,
            )
            .with_for_update()
        ).scalars()
    )
    by_qid = {item.question_id: item for item in items}
    if (
        set(payload.question_ids) != set(by_qid.keys())
        or len(payload.question_ids) != len(by_qid)
    ):
        raise AppError(
            400,
            "INVALID_QUESTION_ORDER",
            "Must supply exact set of paper question IDs.",
        )

    # Assign temporary negative/offset sequence numbers first so unique index never collides.
    offset_base = len(items) + 100
    for idx, qid in enumerate(payload.question_ids, start=1):
        by_qid[qid].sequence_no = offset_base + idx
    db.flush()
    for seq, qid in enumerate(payload.question_ids, start=1):
        by_qid[qid].sequence_no = seq
    db.commit()
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def submit_question_paper(
    db: Session,
    *,
    actor: User,
    paper_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionPaperResponse:
    """Submit a verified question paper to School Admin approval."""
    school_id = _require_school_id(actor)
    paper = db.execute(
        select(QuestionPaper)
        .where(QuestionPaper.school_id == school_id, QuestionPaper.id == paper_id)
        .with_for_update()
    ).scalar_one_or_none()
    if paper is None:
        raise AppError(404, "QUESTION_PAPER_NOT_FOUND", "Question paper not found.")
    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=paper.section_id,
        subject_id=paper.subject_id,
    )
    if paper.status != PaperApprovalStatus.DRAFT:
        raise AppError(409, "INVALID_PAPER_STATUS", "Only DRAFT question papers can be submitted.")

    rows = db.execute(
        select(QuestionPaperItem, QuestionBankItem)
        .join(
            QuestionBankItem,
            (QuestionBankItem.school_id == QuestionPaperItem.school_id)
            & (QuestionBankItem.id == QuestionPaperItem.question_id),
        )
        .where(
            QuestionPaperItem.school_id == school_id,
            QuestionPaperItem.paper_id == paper.id,
        )
    ).all()
    if not rows:
        raise AppError(409, "PAPER_EMPTY", "Add questions before submitting the paper.")
    if any(not q_item.human_verified for _, q_item in rows):
        raise AppError(
            409,
            "UNVERIFIED_QUESTIONS_PRESENT",
            "Verify every AI-drafted question in this paper before submitting.",
        )

    marks_sum = sum(item.marks for item, _ in rows)
    if marks_sum != paper.total_marks:
        raise AppError(
            409,
            "MARKS_MISMATCH",
            f"Question marks ({marks_sum}) must match paper total ({paper.total_marks}).",
        )

    paper.status = PaperApprovalStatus.SUBMITTED_FOR_APPROVAL
    db.flush()
    record_audit_log(
        db,
        action="QUESTION_PAPER_SUBMITTED",
        entity_type="question_paper",
        entity_id=paper.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"status": paper.status.value},
    )
    db.commit()
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def review_question_paper(
    db: Session,
    *,
    school_admin: User,
    paper_id: uuid.UUID,
    payload: ReviewQuestionPaperRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> QuestionPaperResponse:
    """Allow School Admin to approve, return to draft, or archive a question paper."""
    school_id = _require_school_id(school_admin)
    paper = db.execute(
        select(QuestionPaper)
        .where(QuestionPaper.school_id == school_id, QuestionPaper.id == paper_id)
        .with_for_update()
    ).scalar_one_or_none()
    if paper is None:
        raise AppError(404, "QUESTION_PAPER_NOT_FOUND", "Question paper not found.")

    if payload.decision == "ARCHIVED":
        target_status = PaperApprovalStatus.ARCHIVED
    else:
        if paper.status != PaperApprovalStatus.SUBMITTED_FOR_APPROVAL:
            raise AppError(
                409,
                "INVALID_PAPER_STATUS",
                "Only submitted papers can be approved or returned.",
            )
        target_status = (
            PaperApprovalStatus.APPROVED
            if payload.decision == "APPROVED"
            else PaperApprovalStatus.DRAFT
        )

    paper.status = target_status
    paper.reviewed_by_id = school_admin.id
    paper.reviewed_at = datetime.now(UTC)
    paper.review_note = payload.review_note.strip() if payload.review_note else None
    db.flush()

    record_audit_log(
        db,
        action="QUESTION_PAPER_REVIEWED",
        entity_type="question_paper",
        entity_id=paper.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"status": target_status.value},
    )
    db.commit()
    return _hydrate_question_paper(db, school_id=school_id, paper=paper)


def get_parent_quiz_summary(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    section_id: uuid.UUID | None,
) -> tuple[bool, ParentQuizSummary | None]:
    """Build parent-visible quiz trend summary for a linked child without answer keys."""
    published_filter = [
        Quiz.school_id == school_id,
        Quiz.status.in_((PublishStatus.PUBLISHED, PublishStatus.LOCKED)),
    ]
    if section_id is not None:
        published_filter.append(Quiz.section_id == section_id)
    total_published = (
        int(db.execute(select(func.count(Quiz.id)).where(*published_filter)).scalar_one())
        if section_id is not None
        else 0
    )

    attempts = list(
        db.execute(
            select(QuizAttempt, Quiz, Subject.name)
            .join(
                Quiz,
                (Quiz.school_id == QuizAttempt.school_id) & (Quiz.id == QuizAttempt.quiz_id),
            )
            .join(
                Subject,
                (Subject.school_id == Quiz.school_id) & (Subject.id == Quiz.subject_id),
            )
            .where(
                QuizAttempt.school_id == school_id,
                QuizAttempt.student_id == student_id,
                QuizAttempt.status == QuizAttemptStatus.SUBMITTED,
                Quiz.status.in_((PublishStatus.PUBLISHED, PublishStatus.LOCKED)),
            )
            .order_by(QuizAttempt.submitted_at.desc())
            .limit(10)
        ).all()
    )

    available = total_published > 0 or len(attempts) > 0
    if not available:
        return False, None

    week_cutoff = datetime.now(UTC) - timedelta(days=7)
    weekly_pcts: list[int] = []
    trend_items: list[ParentQuizTrendItem] = []

    for att, quiz, subj_name in attempts:
        pct: int | None = None
        if att.auto_score is not None and att.max_score is not None and att.max_score > 0:
            pct = int(((att.auto_score / att.max_score) * Decimal("100")).quantize(Decimal("1")))
            if att.submitted_at and att.submitted_at >= week_cutoff:
                weekly_pcts.append(pct)
        trend_items.append(
            ParentQuizTrendItem(
                quiz_id=quiz.id,
                title=quiz.title,
                subject_name=subj_name,
                quiz_date=quiz.quiz_date,
                auto_score=att.auto_score,
                max_score=att.max_score,
                percentage=pct,
                submitted_at=att.submitted_at,
            )
        )

    weekly_avg = round(sum(weekly_pcts) / len(weekly_pcts)) if weekly_pcts else None
    summary = ParentQuizSummary(
        attempted_count=len(attempts),
        total_published=total_published,
        weekly_average_percent=weekly_avg,
        latest_quiz=trend_items[0] if trend_items else None,
        recent_quizzes=trend_items,
    )
    return True, summary
