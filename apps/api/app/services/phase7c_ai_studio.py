"""Service layer for chapter Mind Maps and Prediction-Based Model Papers.

This module owns the full workflow between the API routes, PostgreSQL models, and the AI
gateway: generating PII-scrubbed drafts, scoping staff edits under row locks, auditing every
mutation, checking parental DATA_PROCESSING consent, and scoring student practice submits.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import (
    SchoolClass,
    Section,
    TeacherSectionAssignment,
)
from app.models.enums import ConsentType, UserRole
from app.models.phase7c import MindMap, PredictionModelPaper
from app.models.syllabus import (
    SectionSubjectAssignment,
    Subject,
    SyllabusChapter,
    SyllabusTopic,
)
from app.models.user import User
from app.schemas.phase7c import (
    GenerateMindMapRequest,
    GenerateModelPaperRequest,
    MindMapEdgeSchema,
    MindMapNodeSchema,
    MindMapStaffListResponse,
    MindMapStaffResponse,
    ModelPaperQuestionInput,
    ModelPaperStaffListResponse,
    ModelPaperStaffResponse,
    PracticeQuestionFeedbackItem,
    SchoolChapterChoiceItem,
    SchoolChapterChoiceListResponse,
    StudentMindMapItem,
    StudentMindMapListResponse,
    StudentModelPaperDetailResponse,
    StudentModelPaperListItem,
    StudentModelPaperListResponse,
    StudentModelPaperQuestionView,
    SubmitModelPaperPracticeRequest,
    SubmitModelPaperPracticeResponse,
    UpdateMindMapRequest,
    UpdateModelPaperRequest,
    WeightageEntrySchema,
)
from app.services.ai_gateway import (
    AIGatewayProvider,
    execute_ai_mind_map,
    execute_ai_prediction_model_paper,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.syllabus import (
    _assert_actor_section_subject_access,
    _require_school_id,
    _resolve_active_student_enrolment,
)

PRACTICE_DRAFT_LABEL = "Practice Draft — Teacher Verified"


def _normalize_mind_map_response(
    row: MindMap,
    *,
    class_name: str,
    section_name: str,
    subject_name: str,
    chapter_title: str,
) -> MindMapStaffResponse:
    """Convert a MindMap database row into the staff API schema.

    Part of the staff review flow so admin and teacher endpoints share one response shape.
    """
    nodes = [MindMapNodeSchema.model_validate(item) for item in (row.nodes_json or [])]
    edges = [MindMapEdgeSchema.model_validate(item) for item in (row.edges_json or [])]
    return MindMapStaffResponse(
        id=row.id,
        section_id=row.section_id,
        class_name=class_name,
        section_name=section_name,
        subject_id=row.subject_id,
        subject_name=subject_name,
        chapter_id=row.chapter_id,
        chapter_title=chapter_title,
        title=row.title,
        nodes=nodes,
        edges=edges,
        ai_generated=row.ai_generated,
        human_verified=row.human_verified,
        verified_at=row.verified_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _normalize_model_paper_response(
    row: PredictionModelPaper,
    *,
    class_name: str,
    section_name: str,
    subject_name: str,
) -> ModelPaperStaffResponse:
    """Convert a PredictionModelPaper row into the staff API schema with full answer keys.

    Unlike student responses, staff views include correct_key and explanation fields so
    teachers can edit and verify questions before publishing them.
    """
    paper_data: dict[str, Any] = row.paper_json or {}
    weightage = [
        WeightageEntrySchema.model_validate(item) for item in (row.weightage_json or [])
    ]
    instructions = [str(x) for x in paper_data.get("instructions", [])]
    questions = [
        ModelPaperQuestionInput.model_validate(q) for q in paper_data.get("questions", [])
    ]
    return ModelPaperStaffResponse(
        id=row.id,
        section_id=row.section_id,
        class_name=class_name,
        section_name=section_name,
        subject_id=row.subject_id,
        subject_name=subject_name,
        title=row.title,
        board_name=row.board_name,
        duration_minutes=row.duration_minutes,
        total_marks=row.total_marks,
        practice_label=row.practice_label,
        weightage=weightage,
        instructions=instructions,
        questions=questions,
        ai_generated=row.ai_generated,
        human_verified=row.human_verified,
        verified_at=row.verified_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _teacher_scope_clause(
    db: Session,
    *,
    school_id: uuid.UUID,
    teacher_id: uuid.UUID,
    table_cls: type[MindMap] | type[PredictionModelPaper],
) -> Any:
    """Build a SQL filter limiting a teacher to their assigned sections or subjects.

    Used by list endpoints so teachers never see drafts created for sections or subjects
    they do not teach, even inside the same school.
    """
    class_sec_ids = list(
        db.execute(
            select(TeacherSectionAssignment.section_id).where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.teacher_id == teacher_id,
                TeacherSectionAssignment.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    subj_pairs = db.execute(
        select(
            SectionSubjectAssignment.section_id,
            SectionSubjectAssignment.subject_id,
        ).where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.teacher_id == teacher_id,
            SectionSubjectAssignment.is_active.is_(True),
        )
    ).all()

    clauses: list[Any] = []
    if class_sec_ids:
        clauses.append(table_cls.section_id.in_(class_sec_ids))
    for sec_id, subj_id in subj_pairs:
        clauses.append(
            (table_cls.section_id == sec_id) & (table_cls.subject_id == subj_id)
        )
    if not clauses:
        # Return an always-false predicate when the teacher has zero active assignments.
        return table_cls.id.is_(None)
    return or_(*clauses)


def generate_mind_map_draft(
    db: Session,
    *,
    actor: User,
    ai_gateway: AIGatewayProvider,
    payload: GenerateMindMapRequest,
    client_ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> MindMapStaffResponse:
    """Create an unverified Mind Map draft for a syllabus chapter and audit the call.

    Part of the AI drafting workflow: verifies actor school and section/subject access,
    strips PII before calling the gateway, saves human_verified=False, and logs the count
    of redacted fields without storing sensitive values.
    """
    school_id = _require_school_id(actor)
    chapter_row = db.execute(
        select(SyllabusChapter, Subject)
        .join(
            Subject,
            (Subject.school_id == SyllabusChapter.school_id)
            & (Subject.id == SyllabusChapter.subject_id),
        )
        .where(
            SyllabusChapter.school_id == school_id,
            SyllabusChapter.id == payload.chapter_id,
        )
    ).one_or_none()
    if chapter_row is None:
        raise AppError(404, "CHAPTER_NOT_FOUND", "Syllabus chapter not found.")

    chapter, subject = chapter_row
    _, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )

    topic_titles = list(
        db.execute(
            select(SyllabusTopic.title)
            .where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.chapter_id == chapter.id,
            )
            .order_by(SyllabusTopic.sequence_no.asc())
        )
        .scalars()
        .all()
    )

    ai_output, stripped_count = execute_ai_mind_map(
        db,
        ai_gateway=ai_gateway,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        chapter_title=chapter.title,
        topic_titles=topic_titles,
        focus_notes=payload.focus_notes,
        known_identifiers=[actor.full_name, actor.email or "", actor.phone or ""],
        request_id=request_id,
    )

    nodes_payload = [node.model_dump(mode="json") for node in ai_output.nodes]
    edges_payload = [edge.model_dump(mode="json") for edge in ai_output.edges]
    map_title = (payload.title or f"{chapter.title} — Concept Map").strip()[:180]

    row = MindMap(
        school_id=school_id,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
        chapter_id=chapter.id,
        title=map_title,
        nodes_json=nodes_payload,
        edges_json=edges_payload,
        ai_generated=True,
        human_verified=False,
        created_by_id=actor.id,
    )
    db.add(row)
    db.flush()

    record_audit_log(
        db,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        action="MIND_MAP_GENERATED",
        entity_type="mind_map",
        entity_id=row.id,
        after_state={
            "chapter_id": str(chapter.id),
            "subject_id": str(subject.id),
            "node_count": len(nodes_payload),
            "human_verified": False,
            "pii_stripped_fields": stripped_count,
        },
        ip_address=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)

    return _normalize_mind_map_response(
        row,
        class_name=school_class.name,
        section_name=section.name,
        subject_name=subject.name,
        chapter_title=chapter.title,
    )


def list_staff_mind_maps(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    chapter_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: int = 20,
    offset: int = 0,
) -> MindMapStaffListResponse:
    """Return paginated Mind Maps visible to a School Admin or assigned Teacher.

    Enforces school_id isolation and restricts Teachers to sections or subjects they hold.
    """
    school_id = _require_school_id(actor)
    filters: list[Any] = [MindMap.school_id == school_id]
    if actor.role == UserRole.TEACHER:
        filters.append(
            _teacher_scope_clause(db, school_id=school_id, teacher_id=actor.id, table_cls=MindMap)
        )
    elif actor.role != UserRole.SCHOOL_ADMIN:
        raise AppError(403, "FORBIDDEN", "School or teacher permissions required.")

    if section_id is not None:
        filters.append(MindMap.section_id == section_id)
    if subject_id is not None:
        filters.append(MindMap.subject_id == subject_id)
    if chapter_id is not None:
        filters.append(MindMap.chapter_id == chapter_id)
    if human_verified is not None:
        filters.append(MindMap.human_verified.is_(human_verified))

    total = int(
        db.execute(select(func.count()).select_from(MindMap).where(*filters)).scalar_one()
    )
    rows = db.execute(
        select(MindMap, SchoolClass.name, Section.name, Subject.name, SyllabusChapter.title)
        .join(
            Section,
            (Section.school_id == MindMap.school_id) & (Section.id == MindMap.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(
            Subject,
            (Subject.school_id == MindMap.school_id) & (Subject.id == MindMap.subject_id),
        )
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == MindMap.school_id)
            & (SyllabusChapter.id == MindMap.chapter_id),
        )
        .where(*filters)
        .order_by(MindMap.updated_at.desc(), MindMap.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return MindMapStaffListResponse(
        items=[
            _normalize_mind_map_response(
                mm,
                class_name=cls_name,
                section_name=sec_name,
                subject_name=subj_name,
                chapter_title=chap_title,
            )
            for mm, cls_name, sec_name, subj_name, chap_title in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def update_mind_map(
    db: Session,
    *,
    actor: User,
    mind_map_id: uuid.UUID,
    payload: UpdateMindMapRequest,
    client_ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> MindMapStaffResponse:
    """Edit nodes, edges, or verification status on an existing Mind Map under a row lock.

    Uses SELECT ... FOR UPDATE scoped by school_id so concurrent teacher and admin edits
    serialize cleanly, validates trimmed lengths to avoid DB check-constraint errors, and
    records an audit log entry before committing.
    """
    school_id = _require_school_id(actor)
    row = db.execute(
        select(MindMap)
        .where(MindMap.school_id == school_id, MindMap.id == mind_map_id)
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        raise AppError(404, "MIND_MAP_NOT_FOUND", "Mind map not found.")

    _, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=row.section_id,
        subject_id=row.subject_id,
    )
    meta = db.execute(
        select(Subject.name, SyllabusChapter.title)
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == Subject.school_id)
            & (SyllabusChapter.subject_id == Subject.id),
        )
        .where(
            Subject.school_id == school_id,
            Subject.id == row.subject_id,
            SyllabusChapter.id == row.chapter_id,
        )
    ).one()
    subject_name, chapter_title = meta

    before_verified = row.human_verified
    if payload.title is not None:
        clean_title = payload.title.strip()
        if len(clean_title) < 2:
            raise AppError(422, "INVALID_TITLE", "Title must contain at least 2 characters.")
        row.title = clean_title
    if payload.nodes is not None:
        row.nodes_json = [node.model_dump(mode="json") for node in payload.nodes]
    if payload.edges is not None:
        node_ids = {n["id"] for n in row.nodes_json}
        for edge in payload.edges:
            if edge.source_id not in node_ids or edge.target_id not in node_ids:
                raise AppError(
                    422,
                    "INVALID_MIND_MAP_EDGE",
                    "Every edge must link existing mind map node IDs.",
                )
        row.edges_json = [edge.model_dump(mode="json") for edge in payload.edges]
    elif payload.nodes is not None:
        node_ids = {n["id"] for n in row.nodes_json}
        # Prune edges whose source or target node was removed by the teacher edit.
        row.edges_json = [
            edge
            for edge in (row.edges_json or [])
            if edge.get("source_id") in node_ids and edge.get("target_id") in node_ids
        ]

    action_name = "MIND_MAP_UPDATED"
    if payload.mark_verified is True:
        if not row.nodes_json:
            raise AppError(422, "EMPTY_MIND_MAP", "Add at least one node before verifying.")
        row.human_verified = True
        row.verified_by_id = actor.id
        row.verified_at = datetime.now(UTC)
        action_name = "MIND_MAP_VERIFIED"
    elif payload.mark_verified is False:
        row.human_verified = False
        row.verified_by_id = None
        row.verified_at = None

    record_audit_log(
        db,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=action_name,
        entity_type="mind_map",
        entity_id=row.id,
        before_state={"human_verified": before_verified},
        after_state={
            "human_verified": row.human_verified,
            "node_count": len(row.nodes_json),
        },
        ip_address=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)

    return _normalize_mind_map_response(
        row,
        class_name=school_class.name,
        section_name=section.name,
        subject_name=subject_name,
        chapter_title=chapter_title,
    )


def list_student_mind_maps(
    db: Session,
    *,
    student: User,
    limit: int = 20,
    offset: int = 0,
) -> StudentMindMapListResponse:
    """Return verified Mind Maps for the signed-in student's active section.

    Enforces parental DATA_PROCESSING consent first, returns an empty list if the student
    has no active section enrolment, and strictly filters human_verified=True.
    """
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
        return StudentMindMapListResponse(items=[], total=0, limit=limit, offset=offset)

    section, _, _ = enrolment
    filters = [
        MindMap.school_id == school_id,
        MindMap.section_id == section.id,
        # Unverified AI drafts must never leak to students.
        MindMap.human_verified.is_(True),
    ]
    total = int(
        db.execute(select(func.count()).select_from(MindMap).where(*filters)).scalar_one()
    )
    rows = db.execute(
        select(MindMap, Subject.name, SyllabusChapter.title)
        .join(
            Subject,
            (Subject.school_id == MindMap.school_id) & (Subject.id == MindMap.subject_id),
        )
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == MindMap.school_id)
            & (SyllabusChapter.id == MindMap.chapter_id),
        )
        .where(*filters)
        .order_by(MindMap.verified_at.desc(), MindMap.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return StudentMindMapListResponse(
        items=[
            StudentMindMapItem(
                id=mm.id,
                subject_id=mm.subject_id,
                subject_name=subj_name,
                chapter_id=mm.chapter_id,
                chapter_title=chap_title,
                title=mm.title,
                nodes=[MindMapNodeSchema.model_validate(n) for n in (mm.nodes_json or [])],
                edges=[MindMapEdgeSchema.model_validate(e) for e in (mm.edges_json or [])],
                verified_at=mm.verified_at,
            )
            for mm, subj_name, chap_title in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def generate_prediction_model_paper_draft(
    db: Session,
    *,
    actor: User,
    ai_gateway: AIGatewayProvider,
    payload: GenerateModelPaperRequest,
    client_ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> ModelPaperStaffResponse:
    """Draft a board-weighted prediction practice paper via the AI gateway.

    Always persists human_verified=False and practice_label="Practice Draft — Teacher
    Verified" so unreviewed predictions remain invisible to students until verified.
    """
    school_id = _require_school_id(actor)
    school, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
    )
    subject = db.execute(
        select(Subject).where(
            Subject.school_id == school_id,
            Subject.id == payload.subject_id,
        )
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    chapter_titles = [c.strip() for c in (payload.chapter_titles or []) if c.strip()]
    if not chapter_titles:
        chapter_titles = list(
            db.execute(
                select(SyllabusChapter.title)
                .where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.section_id == section.id,
                    SyllabusChapter.subject_id == subject.id,
                )
                .order_by(SyllabusChapter.sequence_no.asc())
            )
            .scalars()
            .all()
        )
    if not chapter_titles:
        chapter_titles = [f"{subject.name} Core Syllabus"]

    board_name = (payload.board_name or school.board or "General").strip()[:80]
    ai_output, stripped_count = execute_ai_prediction_model_paper(
        db,
        ai_gateway=ai_gateway,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        board_name=board_name,
        chapter_titles=chapter_titles,
        total_marks=payload.total_marks,
        duration_minutes=payload.duration_minutes,
        focus_notes=payload.focus_notes,
        known_identifiers=[actor.full_name, actor.email or "", actor.phone or ""],
        request_id=request_id,
    )

    questions_payload = [q.model_dump(mode="json") for q in ai_output.questions]
    computed_marks = sum(int(q["marks"]) for q in questions_payload) or payload.total_marks
    weightage_payload = [w.model_dump(mode="json") for w in ai_output.weightage]
    paper_title = (payload.title or f"{subject.name} Prediction Practice Paper").strip()[:180]

    row = PredictionModelPaper(
        school_id=school_id,
        section_id=section.id,
        subject_id=subject.id,
        title=paper_title,
        board_name=board_name,
        duration_minutes=payload.duration_minutes,
        total_marks=computed_marks,
        practice_label=PRACTICE_DRAFT_LABEL,
        weightage_json=weightage_payload,
        paper_json={
            "instructions": ai_output.instructions,
            "questions": questions_payload,
        },
        ai_generated=True,
        human_verified=False,
        created_by_id=actor.id,
    )
    db.add(row)
    db.flush()

    record_audit_log(
        db,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        action="PREDICTION_MODEL_PAPER_GENERATED",
        entity_type="prediction_model_paper",
        entity_id=row.id,
        after_state={
            "section_id": str(section.id),
            "subject_id": str(subject.id),
            "total_marks": computed_marks,
            "human_verified": False,
            "pii_stripped_fields": stripped_count,
        },
        ip_address=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)

    return _normalize_model_paper_response(
        row,
        class_name=school_class.name,
        section_name=section.name,
        subject_name=subject.name,
    )


def list_staff_model_papers(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ModelPaperStaffListResponse:
    """List paginated Prediction Model Papers scoped by school and caller role."""
    school_id = _require_school_id(actor)
    filters: list[Any] = [PredictionModelPaper.school_id == school_id]
    if actor.role == UserRole.TEACHER:
        filters.append(
            _teacher_scope_clause(
                db,
                school_id=school_id,
                teacher_id=actor.id,
                table_cls=PredictionModelPaper,
            )
        )
    elif actor.role != UserRole.SCHOOL_ADMIN:
        raise AppError(403, "FORBIDDEN", "School or teacher permissions required.")

    if section_id is not None:
        filters.append(PredictionModelPaper.section_id == section_id)
    if subject_id is not None:
        filters.append(PredictionModelPaper.subject_id == subject_id)
    if human_verified is not None:
        filters.append(PredictionModelPaper.human_verified.is_(human_verified))

    total = int(
        db.execute(
            select(func.count()).select_from(PredictionModelPaper).where(*filters)
        ).scalar_one()
    )
    rows = db.execute(
        select(PredictionModelPaper, SchoolClass.name, Section.name, Subject.name)
        .join(
            Section,
            (Section.school_id == PredictionModelPaper.school_id)
            & (Section.id == PredictionModelPaper.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(
            Subject,
            (Subject.school_id == PredictionModelPaper.school_id)
            & (Subject.id == PredictionModelPaper.subject_id),
        )
        .where(*filters)
        .order_by(PredictionModelPaper.updated_at.desc(), PredictionModelPaper.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return ModelPaperStaffListResponse(
        items=[
            _normalize_model_paper_response(
                paper,
                class_name=cls_name,
                section_name=sec_name,
                subject_name=subj_name,
            )
            for paper, cls_name, sec_name, subj_name in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def update_prediction_model_paper(
    db: Session,
    *,
    actor: User,
    paper_id: uuid.UUID,
    payload: UpdateModelPaperRequest,
    client_ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> ModelPaperStaffResponse:
    """Edit questions, timing, or verification status on a practice paper under a row lock.

    Recomputes total_marks from edited questions, keeps practice_label fixed so students know
    the paper is practice-only, and locks the row per school_id to prevent race overwrites.
    """
    school_id = _require_school_id(actor)
    row = db.execute(
        select(PredictionModelPaper)
        .where(
            PredictionModelPaper.school_id == school_id,
            PredictionModelPaper.id == paper_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        raise AppError(404, "MODEL_PAPER_NOT_FOUND", "Prediction model paper not found.")

    _, section, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=row.section_id,
        subject_id=row.subject_id,
    )
    subject = db.execute(
        select(Subject).where(
            Subject.school_id == school_id,
            Subject.id == row.subject_id,
        )
    ).scalar_one()

    before_verified = row.human_verified
    paper_data = dict(row.paper_json or {})

    if payload.title is not None:
        clean_title = payload.title.strip()
        if len(clean_title) < 2:
            raise AppError(422, "INVALID_TITLE", "Title must contain at least 2 characters.")
        row.title = clean_title
    if payload.board_name is not None:
        clean_board = payload.board_name.strip()
        if not clean_board:
            raise AppError(422, "INVALID_BOARD_NAME", "Board name cannot be empty.")
        row.board_name = clean_board
    if payload.duration_minutes is not None:
        row.duration_minutes = payload.duration_minutes
    if payload.weightage is not None:
        row.weightage_json = [w.model_dump(mode="json") for w in payload.weightage]
    if payload.instructions is not None:
        paper_data["instructions"] = [item.strip() for item in payload.instructions if item.strip()]
    if payload.questions is not None:
        paper_data["questions"] = [q.model_dump(mode="json") for q in payload.questions]
        row.total_marks = sum(q.marks for q in payload.questions)

    row.paper_json = paper_data
    row.practice_label = PRACTICE_DRAFT_LABEL

    action_name = "PREDICTION_MODEL_PAPER_UPDATED"
    if payload.mark_verified is True:
        if not paper_data.get("questions"):
            raise AppError(422, "EMPTY_MODEL_PAPER", "Add at least one question before verifying.")
        row.human_verified = True
        row.verified_by_id = actor.id
        row.verified_at = datetime.now(UTC)
        action_name = "PREDICTION_MODEL_PAPER_VERIFIED"
    elif payload.mark_verified is False:
        row.human_verified = False
        row.verified_by_id = None
        row.verified_at = None

    record_audit_log(
        db,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=action_name,
        entity_type="prediction_model_paper",
        entity_id=row.id,
        before_state={"human_verified": before_verified},
        after_state={
            "human_verified": row.human_verified,
            "total_marks": row.total_marks,
        },
        ip_address=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)

    return _normalize_model_paper_response(
        row,
        class_name=school_class.name,
        section_name=section.name,
        subject_name=subject.name,
    )


def list_student_model_papers(
    db: Session,
    *,
    student: User,
    limit: int = 20,
    offset: int = 0,
) -> StudentModelPaperListResponse:
    """List verified prediction practice papers for the consented student's section."""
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
        return StudentModelPaperListResponse(items=[], total=0, limit=limit, offset=offset)

    section, _, _ = enrolment
    filters = [
        PredictionModelPaper.school_id == school_id,
        PredictionModelPaper.section_id == section.id,
        PredictionModelPaper.human_verified.is_(True),
    ]
    total = int(
        db.execute(
            select(func.count()).select_from(PredictionModelPaper).where(*filters)
        ).scalar_one()
    )
    rows = db.execute(
        select(PredictionModelPaper, Subject.name)
        .join(
            Subject,
            (Subject.school_id == PredictionModelPaper.school_id)
            & (Subject.id == PredictionModelPaper.subject_id),
        )
        .where(*filters)
        .order_by(PredictionModelPaper.verified_at.desc(), PredictionModelPaper.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return StudentModelPaperListResponse(
        items=[
            StudentModelPaperListItem(
                id=paper.id,
                subject_id=paper.subject_id,
                subject_name=subj_name,
                title=paper.title,
                board_name=paper.board_name,
                duration_minutes=paper.duration_minutes,
                total_marks=paper.total_marks,
                question_count=len((paper.paper_json or {}).get("questions", [])),
                practice_label=paper.practice_label,
                weightage=[
                    WeightageEntrySchema.model_validate(w)
                    for w in (paper.weightage_json or [])
                ],
                verified_at=paper.verified_at,
            )
            for paper, subj_name in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def _resolve_verified_student_paper(
    db: Session,
    *,
    student: User,
    paper_id: uuid.UUID,
) -> tuple[PredictionModelPaper, str]:
    """Load one verified practice paper only if the student has consent and matches section.

    Shared guard between student GET and POST submit routes so unverified papers or papers
    from other sections or schools return 404 without leaking existence.
    """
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
        raise AppError(404, "MODEL_PAPER_NOT_FOUND", "Practice model paper not found.")

    section, _, _ = enrolment
    row = db.execute(
        select(PredictionModelPaper, Subject.name)
        .join(
            Subject,
            (Subject.school_id == PredictionModelPaper.school_id)
            & (Subject.id == PredictionModelPaper.subject_id),
        )
        .where(
            PredictionModelPaper.school_id == school_id,
            PredictionModelPaper.section_id == section.id,
            PredictionModelPaper.id == paper_id,
            PredictionModelPaper.human_verified.is_(True),
        )
    ).one_or_none()
    if row is None:
        raise AppError(404, "MODEL_PAPER_NOT_FOUND", "Practice model paper not found.")
    return row[0], row[1]


def get_student_model_paper_detail(
    db: Session,
    *,
    student: User,
    paper_id: uuid.UUID,
) -> StudentModelPaperDetailResponse:
    """Return a verified practice paper for a student with answer keys stripped out.

    Maps questions through StudentModelPaperQuestionView so correct_key and explanation
    cannot leave the server before the student submits their practice attempt.
    """
    paper, subj_name = _resolve_verified_student_paper(db, student=student, paper_id=paper_id)
    paper_data: dict[str, Any] = paper.paper_json or {}
    parsed_questions = [
        ModelPaperQuestionInput.model_validate(q) for q in paper_data.get("questions", [])
    ]

    return StudentModelPaperDetailResponse(
        id=paper.id,
        subject_id=paper.subject_id,
        subject_name=subj_name,
        title=paper.title,
        board_name=paper.board_name,
        duration_minutes=paper.duration_minutes,
        total_marks=paper.total_marks,
        practice_label=paper.practice_label,
        weightage=[
            WeightageEntrySchema.model_validate(w) for w in (paper.weightage_json or [])
        ],
        instructions=[str(item) for item in paper_data.get("instructions", [])],
        questions=[
            StudentModelPaperQuestionView(
                question_no=q.question_no,
                prompt=q.prompt,
                question_type=q.question_type,
                difficulty=q.difficulty,
                marks=q.marks,
                options=q.options,
                chapter_title=q.chapter_title,
            )
            for q in parsed_questions
        ],
        verified_at=paper.verified_at,
    )


def submit_student_model_paper_practice(
    db: Session,
    *,
    student: User,
    paper_id: uuid.UUID,
    payload: SubmitModelPaperPracticeRequest,
) -> SubmitModelPaperPracticeResponse:
    """Score a student's submitted practice answers and reveal keys and explanations.

    Re-checks parental consent and section verification before scoring so keys never unlock
    when consent has been withdrawn mid-attempt.
    """
    paper, _ = _resolve_verified_student_paper(db, student=student, paper_id=paper_id)
    paper_data: dict[str, Any] = paper.paper_json or {}
    parsed_questions = [
        ModelPaperQuestionInput.model_validate(q) for q in paper_data.get("questions", [])
    ]
    submitted_map = {ans.question_no: ans.selected_answer.strip() for ans in payload.answers}

    results: list[PracticeQuestionFeedbackItem] = []
    earned = 0
    total_marks = 0
    for q in parsed_questions:
        total_marks += q.marks
        submitted = submitted_map.get(q.question_no)
        if q.question_type == "MCQ":
            is_correct = bool(
                submitted and submitted.strip().upper() == q.correct_key.strip().upper()
            )
        else:
            is_correct = bool(
                submitted and submitted.strip().lower() == q.correct_key.strip().lower()
            )
        awarded = q.marks if is_correct else 0
        earned += awarded
        results.append(
            PracticeQuestionFeedbackItem(
                question_no=q.question_no,
                prompt=q.prompt,
                question_type=q.question_type,
                submitted_answer=submitted or None,
                correct_key=q.correct_key,
                is_correct=is_correct,
                marks_awarded=awarded,
                max_marks=q.marks,
                explanation=q.explanation,
            )
        )

    percentage = round((earned / total_marks) * 100) if total_marks > 0 else 0
    return SubmitModelPaperPracticeResponse(
        paper_id=paper.id,
        title=paper.title,
        practice_label=paper.practice_label,
        earned_marks=earned,
        total_marks=total_marks,
        percentage=percentage,
        results=results,
    )


def list_school_syllabus_chapters(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> SchoolChapterChoiceListResponse:
    """List syllabus chapters in the admin's school for populating mind map dropdowns."""
    school_id = _require_school_id(school_admin)
    filters: list[Any] = [SyllabusChapter.school_id == school_id]
    if section_id is not None:
        filters.append(SyllabusChapter.section_id == section_id)
    if subject_id is not None:
        filters.append(SyllabusChapter.subject_id == subject_id)

    total = int(
        db.execute(
            select(func.count()).select_from(SyllabusChapter).where(*filters)
        ).scalar_one()
    )
    rows = db.execute(
        select(
            SyllabusChapter,
            SchoolClass.name,
            Section.name,
            Subject.name,
        )
        .join(
            Section,
            (Section.school_id == SyllabusChapter.school_id)
            & (Section.id == SyllabusChapter.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(
            Subject,
            (Subject.school_id == SyllabusChapter.school_id)
            & (Subject.id == SyllabusChapter.subject_id),
        )
        .where(*filters)
        .order_by(SyllabusChapter.sequence_no.asc(), SyllabusChapter.created_at.asc())
        .limit(limit)
        .offset(offset)
    ).all()

    return SchoolChapterChoiceListResponse(
        items=[
            SchoolChapterChoiceItem(
                id=chap.id,
                section_id=chap.section_id,
                subject_id=chap.subject_id,
                class_name=cls_name,
                section_name=sec_name,
                subject_name=subj_name,
                title=chap.title,
                sequence_no=chap.sequence_no,
            )
            for chap, cls_name, sec_name, subj_name in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
