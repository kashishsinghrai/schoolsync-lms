"""Business services for Phase 6B attachments, homework workflows, and student doubts."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import (
    SchoolClass,
    Section,
    StudentEnrolment,
    TeacherSectionAssignment,
)
from app.models.enums import (
    ConsentType,
    DoubtStatus,
    EnrolmentStatus,
    HomeworkStatus,
    LinkStatus,
    SubmissionStatus,
    UserRole,
)
from app.models.governance import AuditLog
from app.models.homework_doubts import (
    DoubtMessage,
    DoubtThread,
    HomeworkAssignment,
    HomeworkSubmission,
)
from app.models.syllabus import (
    SectionSubjectAssignment,
    Subject,
    SyllabusChapter,
    SyllabusTopic,
)
from app.models.trust_ops import ConcernUpdate, ParentConcern
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.homework_doubts import (
    AttachmentDescriptor,
    CreateDoubtRequest,
    CreateHomeworkRequest,
    GradeHomeworkSubmissionRequest,
    HomeworkAssignmentItem,
    HomeworkListResponse,
    HomeworkReminderResponse,
    ParentChildAcademicsResponse,
    ParentDoubtSummary,
    PublicDoubtMessageItem,
    ReplyDoubtRequest,
    SchoolAdminDoubtItem,
    SchoolAdminDoubtListResponse,
    SchoolDoubtSummary,
    SchoolHomeworkOverviewResponse,
    SchoolHomeworkSummary,
    StudentDoubtListResponse,
    StudentDoubtThreadDetailResponse,
    StudentDoubtThreadSummary,
    StudentHomeworkItem,
    StudentHomeworkListResponse,
    StudentHomeworkSubmissionView,
    StudentSectionSubjectItem,
    StudentSubjectsResponse,
    SubmitHomeworkRequest,
    SubmitHomeworkResponse,
    TeacherDoubtAIDraftResponse,
    TeacherDoubtListResponse,
    TeacherDoubtThreadItem,
    TeacherHomeworkSubmissionRosterItem,
    TeacherHomeworkSubmissionsResponse,
    UpdateHomeworkRequest,
)
from app.services.ai_gateway import AIGatewayProvider, execute_ai_doubt_draft
from app.services.assessments_bank import get_parent_quiz_summary
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.storage import AttachmentStorageAdapter, parse_storage_key
from app.services.syllabus import (
    _assert_actor_section_subject_access,
    _require_school_id,
    _resolve_active_student_enrolment,
)


def _to_attachment_descriptors(storage_keys: list[str]) -> list[AttachmentDescriptor]:
    """Convert validated storage keys into UI descriptors with authenticated download URLs."""
    items: list[AttachmentDescriptor] = []
    for key in storage_keys:
        parsed = parse_storage_key(key)
        items.append(
            AttachmentDescriptor(
                storage_key=parsed.storage_key,
                mime_type=parsed.mime_type,
                filename=parsed.filename,
                download_path=f"/api/v1/attachments/content/{parsed.storage_key}",
            )
        )
    return items


def _assert_attachment_keys_owned_and_exist(
    *,
    school_id: uuid.UUID,
    actor_id: uuid.UUID,
    storage: AttachmentStorageAdapter,
    raw_keys: list[str],
    existing_keys: list[str] | None = None,
) -> list[str]:
    """Ensure every referenced attachment exists in storage and belongs to the uploader."""
    deduped = list(dict.fromkeys(k.strip() for k in raw_keys if k and k.strip()))
    already_attached = set(existing_keys or [])
    for key in deduped:
        parsed = parse_storage_key(key)
        if parsed.school_id != school_id:
            raise AppError(403, "FORBIDDEN", "Attachment does not belong to your school.")
        if parsed.uploader_id != actor_id and key not in already_attached:
            raise AppError(403, "FORBIDDEN", "You can only attach files that you uploaded.")
        if not storage.exists(parsed.storage_key):
            raise AppError(404, "ATTACHMENT_NOT_FOUND", "Uploaded attachment was not found.")
    return deduped


def _teacher_assigned_section_and_subject_filters(
    db: Session,
    *,
    school_id: uuid.UUID,
    teacher_id: uuid.UUID,
) -> tuple[set[uuid.UUID], set[tuple[uuid.UUID, uuid.UUID]]]:
    """Load section-wide class teacher IDs and subject-specific teacher pairs."""
    class_section_ids = set(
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
    subject_pairs = set(
        db.execute(
            select(
                SectionSubjectAssignment.section_id,
                SectionSubjectAssignment.subject_id,
            ).where(
                SectionSubjectAssignment.school_id == school_id,
                SectionSubjectAssignment.teacher_id == teacher_id,
                SectionSubjectAssignment.is_active.is_(True),
            )
        ).all()
    )
    return class_section_ids, subject_pairs


def _teacher_can_access_pair(
    *,
    class_section_ids: set[uuid.UUID],
    subject_pairs: set[tuple[uuid.UUID, uuid.UUID]],
    section_id: uuid.UUID,
    subject_id: uuid.UUID,
) -> bool:
    """Return True if teacher holds class-teacher OR subject-teacher assignment."""
    return section_id in class_section_ids or (section_id, subject_id) in subject_pairs


# ---------------------------------------------------------------------------
# Attachment Download IDOR Authorization
# ---------------------------------------------------------------------------


def download_attachment_for_actor(
    db: Session,
    *,
    storage: AttachmentStorageAdapter,
    actor: User,
    storage_key: str,
) -> tuple[bytes, str, str]:
    """Enforce school isolation and participant authorization before streaming bytes."""
    school_id = _require_school_id(actor)
    parsed = parse_storage_key(storage_key)

    # Cross-school storage keys return 404 so tenants cannot probe file existence.
    if parsed.school_id != school_id:
        raise AppError(404, "ATTACHMENT_NOT_FOUND", "Attachment not found.")

    authorized = False
    if actor.role == UserRole.SCHOOL_ADMIN:
        authorized = True
    elif actor.role == UserRole.STUDENT:
        assert_student_consent(
            db,
            school_id=school_id,
            student_id=actor.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )
        if parsed.uploader_id == actor.id:
            authorized = True
        else:
            enrolment = _resolve_active_student_enrolment(
                db,
                school_id=school_id,
                student_id=actor.id,
            )
            if enrolment is not None:
                section, _, _ = enrolment
                hw_match = db.execute(
                    select(HomeworkAssignment.id)
                    .where(
                        HomeworkAssignment.school_id == school_id,
                        HomeworkAssignment.section_id == section.id,
                        HomeworkAssignment.status != HomeworkStatus.DRAFT,
                        HomeworkAssignment.attachment_keys.contains([parsed.storage_key]),
                    )
                    .limit(1)
                ).scalar_one_or_none()
                if hw_match is not None:
                    authorized = True

            if not authorized:
                msg_match = db.execute(
                    select(DoubtMessage.id)
                    .join(
                        DoubtThread,
                        (DoubtThread.school_id == DoubtMessage.school_id)
                        & (DoubtThread.id == DoubtMessage.thread_id),
                    )
                    .where(
                        DoubtMessage.school_id == school_id,
                        DoubtThread.student_id == actor.id,
                        DoubtMessage.attachment_keys.contains([parsed.storage_key]),
                    )
                    .limit(1)
                ).scalar_one_or_none()
                if msg_match is not None:
                    authorized = True

    elif actor.role == UserRole.TEACHER:
        if parsed.uploader_id == actor.id:
            authorized = True
        else:
            class_sec_ids, subj_pairs = _teacher_assigned_section_and_subject_filters(
                db,
                school_id=school_id,
                teacher_id=actor.id,
            )
            hw_rows = db.execute(
                select(HomeworkAssignment.section_id, HomeworkAssignment.subject_id).where(
                    HomeworkAssignment.school_id == school_id,
                    HomeworkAssignment.attachment_keys.contains([parsed.storage_key]),
                )
            ).all()
            if any(
                _teacher_can_access_pair(
                    class_section_ids=class_sec_ids,
                    subject_pairs=subj_pairs,
                    section_id=sec_id,
                    subject_id=subj_id,
                )
                for sec_id, subj_id in hw_rows
            ):
                authorized = True

            if not authorized:
                sub_rows = db.execute(
                    select(HomeworkAssignment.section_id, HomeworkAssignment.subject_id)
                    .join(
                        HomeworkSubmission,
                        (HomeworkSubmission.school_id == HomeworkAssignment.school_id)
                        & (HomeworkSubmission.homework_id == HomeworkAssignment.id),
                    )
                    .where(
                        HomeworkSubmission.school_id == school_id,
                        HomeworkSubmission.attachment_keys.contains([parsed.storage_key]),
                    )
                ).all()
                if any(
                    _teacher_can_access_pair(
                        class_section_ids=class_sec_ids,
                        subject_pairs=subj_pairs,
                        section_id=sec_id,
                        subject_id=subj_id,
                    )
                    for sec_id, subj_id in sub_rows
                ):
                    authorized = True

            if not authorized:
                thread_rows = db.execute(
                    select(DoubtThread.section_id, DoubtThread.subject_id)
                    .join(
                        DoubtMessage,
                        (DoubtMessage.school_id == DoubtThread.school_id)
                        & (DoubtMessage.thread_id == DoubtThread.id),
                    )
                    .where(
                        DoubtMessage.school_id == school_id,
                        DoubtMessage.attachment_keys.contains([parsed.storage_key]),
                    )
                ).all()
                if any(
                    _teacher_can_access_pair(
                        class_section_ids=class_sec_ids,
                        subject_pairs=subj_pairs,
                        section_id=sec_id,
                        subject_id=subj_id,
                    )
                    for sec_id, subj_id in thread_rows
                ):
                    authorized = True

            if not authorized:
                concern_match = db.execute(
                    select(ParentConcern.id)
                    .outerjoin(
                        ConcernUpdate,
                        (ConcernUpdate.school_id == ParentConcern.school_id)
                        & (ConcernUpdate.concern_id == ParentConcern.id),
                    )
                    .where(
                        ParentConcern.school_id == school_id,
                        ParentConcern.assigned_to_user_id == actor.id,
                        or_(
                            ParentConcern.attachment_key == parsed.storage_key,
                            ConcernUpdate.attachment_key == parsed.storage_key,
                        ),
                    )
                    .limit(1)
                ).scalar_one_or_none()
                if concern_match is not None:
                    authorized = True

    elif actor.role == UserRole.PARENT:
        if parsed.uploader_id == actor.id:
            authorized = True
        else:
            child_ids = set(
                db.execute(
                    select(ParentStudent.student_id).where(
                        ParentStudent.school_id == school_id,
                        ParentStudent.parent_id == actor.id,
                        ParentStudent.status == LinkStatus.ACTIVE,
                    )
                )
                .scalars()
                .all()
            )
            if child_ids:
                if parsed.uploader_id in child_ids:
                    sub_match = db.execute(
                        select(HomeworkSubmission.id)
                        .where(
                            HomeworkSubmission.school_id == school_id,
                            HomeworkSubmission.student_id == parsed.uploader_id,
                            HomeworkSubmission.attachment_keys.contains([parsed.storage_key]),
                        )
                        .limit(1)
                    ).scalar_one_or_none()
                    msg_match = db.execute(
                        select(DoubtMessage.id)
                        .join(
                            DoubtThread,
                            (DoubtThread.school_id == DoubtMessage.school_id)
                            & (DoubtThread.id == DoubtMessage.thread_id),
                        )
                        .where(
                            DoubtMessage.school_id == school_id,
                            DoubtThread.student_id == parsed.uploader_id,
                            DoubtMessage.attachment_keys.contains([parsed.storage_key]),
                        )
                        .limit(1)
                    ).scalar_one_or_none()
                    if sub_match is not None or msg_match is not None:
                        authorized = True

                if not authorized:
                    child_sec_ids = set(
                        db.execute(
                            select(StudentEnrolment.section_id).where(
                                StudentEnrolment.school_id == school_id,
                                StudentEnrolment.student_id.in_(child_ids),
                                StudentEnrolment.status == EnrolmentStatus.ACTIVE,
                            )
                        )
                        .scalars()
                        .all()
                    )
                    if child_sec_ids:
                        hw_match = db.execute(
                            select(HomeworkAssignment.id)
                            .where(
                                HomeworkAssignment.school_id == school_id,
                                HomeworkAssignment.section_id.in_(child_sec_ids),
                                HomeworkAssignment.status != HomeworkStatus.DRAFT,
                                HomeworkAssignment.attachment_keys.contains([parsed.storage_key]),
                            )
                            .limit(1)
                        ).scalar_one_or_none()
                        if hw_match is not None:
                            authorized = True

                    if not authorized:
                        thread_match = db.execute(
                            select(DoubtMessage.id)
                            .join(
                                DoubtThread,
                                (DoubtThread.school_id == DoubtMessage.school_id)
                                & (DoubtThread.id == DoubtMessage.thread_id),
                            )
                            .where(
                                DoubtMessage.school_id == school_id,
                                DoubtThread.student_id.in_(child_ids),
                                DoubtMessage.attachment_keys.contains([parsed.storage_key]),
                            )
                            .limit(1)
                        ).scalar_one_or_none()
                        if thread_match is not None:
                            authorized = True

                    if not authorized:
                        concern_match = db.execute(
                            select(ParentConcern.id)
                            .outerjoin(
                                ConcernUpdate,
                                (ConcernUpdate.school_id == ParentConcern.school_id)
                                & (ConcernUpdate.concern_id == ParentConcern.id),
                            )
                            .where(
                                ParentConcern.school_id == school_id,
                                ParentConcern.student_id.in_(child_ids),
                                or_(
                                    ParentConcern.attachment_key == parsed.storage_key,
                                    ConcernUpdate.attachment_key == parsed.storage_key,
                                ),
                            )
                            .limit(1)
                        ).scalar_one_or_none()
                        if concern_match is not None:
                            authorized = True

    if not authorized:
        raise AppError(403, "FORBIDDEN", "You do not have access to this attachment.")

    payload = storage.read_bytes(parsed.storage_key)
    return payload, parsed.mime_type, parsed.filename


# ---------------------------------------------------------------------------
# Homework Helpers & Teacher Endpoints
# ---------------------------------------------------------------------------


def _hydrate_homework_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    assignments: list[HomeworkAssignment],
) -> list[HomeworkAssignmentItem]:
    """Attach section, subject, creator, and submission counts to homework rows."""
    if not assignments:
        return []

    hw_ids = [hw.id for hw in assignments]
    section_ids = {hw.section_id for hw in assignments}
    subject_ids = {hw.subject_id for hw in assignments}
    topic_ids = {hw.topic_id for hw in assignments if hw.topic_id is not None}
    creator_ids = {hw.created_by_id for hw in assignments}

    section_map = {
        sec_id: (cls_name, sec_name)
        for sec_id, sec_name, cls_name in db.execute(
            select(Section.id, Section.name, SchoolClass.name)
            .join(
                SchoolClass,
                (SchoolClass.school_id == Section.school_id)
                & (SchoolClass.id == Section.class_id),
            )
            .where(Section.school_id == school_id, Section.id.in_(section_ids))
        ).all()
    }
    subject_map = {
        s_id: s_name
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all()
    }
    topic_map: dict[uuid.UUID, str] = {}
    if topic_ids:
        topic_map = {
            t_id: t_title
            for t_id, t_title in db.execute(
                select(SyllabusTopic.id, SyllabusTopic.title).where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.id.in_(topic_ids),
                )
            ).all()
        }
    creator_map = {
        u_id: u_name
        for u_id, u_name in db.execute(
            select(User.id, User.full_name).where(
                User.school_id == school_id,
                User.id.in_(creator_ids),
            )
        ).all()
    }

    enrolled_counts = {
        sec_id: int(cnt)
        for sec_id, cnt in db.execute(
            select(StudentEnrolment.section_id, func.count(StudentEnrolment.id))
            .where(
                StudentEnrolment.school_id == school_id,
                StudentEnrolment.section_id.in_(section_ids),
                StudentEnrolment.status == EnrolmentStatus.ACTIVE,
            )
            .group_by(StudentEnrolment.section_id)
        ).all()
    }

    submitted_counts: dict[uuid.UUID, int] = defaultdict(int)
    graded_counts: dict[uuid.UUID, int] = defaultdict(int)
    for hw_id, sub_status, cnt in db.execute(
        select(
            HomeworkSubmission.homework_id,
            HomeworkSubmission.status,
            func.count(HomeworkSubmission.id),
        )
        .where(
            HomeworkSubmission.school_id == school_id,
            HomeworkSubmission.homework_id.in_(hw_ids),
        )
        .group_by(HomeworkSubmission.homework_id, HomeworkSubmission.status)
    ).all():
        submitted_counts[hw_id] += int(cnt)
        if sub_status == SubmissionStatus.GRADED:
            graded_counts[hw_id] += int(cnt)

    result: list[HomeworkAssignmentItem] = []
    for hw in assignments:
        cls_name, sec_name = section_map.get(hw.section_id, ("Class", "Section"))
        result.append(
            HomeworkAssignmentItem(
                id=hw.id,
                school_id=hw.school_id,
                section_id=hw.section_id,
                class_name=cls_name,
                section_name=sec_name,
                subject_id=hw.subject_id,
                subject_name=subject_map.get(hw.subject_id, "Subject"),
                topic_id=hw.topic_id,
                topic_title=topic_map.get(hw.topic_id) if hw.topic_id else None,
                title=hw.title,
                instructions=hw.instructions,
                due_at=hw.due_at,
                max_marks=hw.max_marks,
                status=hw.status,
                attachments=_to_attachment_descriptors(list(hw.attachment_keys or [])),
                created_by_id=hw.created_by_id,
                created_by_name=creator_map.get(hw.created_by_id, "Staff"),
                submitted_count=submitted_counts.get(hw.id, 0),
                graded_count=graded_counts.get(hw.id, 0),
                total_enrolled=enrolled_counts.get(hw.section_id, 0),
                created_at=hw.created_at,
                updated_at=hw.updated_at,
            )
        )
    return result


def list_teacher_homework(
    db: Session,
    *,
    teacher: User,
    section_id: uuid.UUID,
    subject_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> HomeworkListResponse:
    """List homework assignments created for a section accessible to the teacher."""
    school_id = _require_school_id(teacher)
    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
    )

    filters = [
        HomeworkAssignment.school_id == school_id,
        HomeworkAssignment.section_id == section_id,
    ]
    if subject_id is not None:
        filters.append(HomeworkAssignment.subject_id == subject_id)
    elif teacher.role == UserRole.TEACHER:
        class_sec_ids, subj_pairs = _teacher_assigned_section_and_subject_filters(
            db,
            school_id=school_id,
            teacher_id=teacher.id,
        )
        if section_id not in class_sec_ids:
            allowed_subjs = [subj for sec, subj in subj_pairs if sec == section_id]
            filters.append(HomeworkAssignment.subject_id.in_(allowed_subjs))

    total = int(db.execute(select(func.count(HomeworkAssignment.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(HomeworkAssignment)
            .where(*filters)
            .order_by(HomeworkAssignment.due_at.desc(), HomeworkAssignment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    items = _hydrate_homework_items(db, school_id=school_id, assignments=list(rows))
    return HomeworkListResponse(items=items, total=total, limit=limit, offset=offset)


def create_homework(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    payload: CreateHomeworkRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> HomeworkAssignmentItem:
    """Create a homework assignment scoped to an assigned section and subject."""
    school_id = _require_school_id(actor)
    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=section_id,
        subject_id=payload.subject_id,
    )
    subj = db.execute(
        select(Subject).where(
            Subject.school_id == school_id,
            Subject.id == payload.subject_id,
            Subject.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if subj is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    if payload.topic_id is not None:
        topic_ok = db.execute(
            select(SyllabusTopic.id)
            .join(
                SyllabusChapter,
                (SyllabusChapter.school_id == SyllabusTopic.school_id)
                & (SyllabusChapter.id == SyllabusTopic.chapter_id),
            )
            .where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.id == payload.topic_id,
                SyllabusChapter.section_id == section_id,
                SyllabusChapter.subject_id == payload.subject_id,
            )
        ).scalar_one_or_none()
        if topic_ok is None:
            raise AppError(
                404,
                "TOPIC_NOT_FOUND",
                "Lesson topic does not match this section and subject.",
            )

    clean_keys = _assert_attachment_keys_owned_and_exist(
        school_id=school_id,
        actor_id=actor.id,
        storage=storage,
        raw_keys=payload.attachment_keys,
    )
    due_at_utc = (
        payload.due_at.replace(tzinfo=UTC)
        if payload.due_at.tzinfo is None
        else payload.due_at.astimezone(UTC)
    )
    hw = HomeworkAssignment(
        school_id=school_id,
        section_id=section_id,
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        title=payload.title,
        instructions=payload.instructions,
        due_at=due_at_utc,
        max_marks=payload.max_marks,
        status=payload.status,
        attachment_keys=clean_keys,
        created_by_id=actor.id,
    )
    db.add(hw)
    db.flush()

    record_audit_log(
        db,
        action="HOMEWORK_CREATED",
        entity_type="homework_assignment",
        entity_id=hw.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "section_id": section_id,
            "subject_id": payload.subject_id,
            "title": hw.title,
            "status": hw.status.value,
            "due_at": hw.due_at.isoformat(),
        },
    )
    db.commit()
    db.refresh(hw)
    return _hydrate_homework_items(db, school_id=school_id, assignments=[hw])[0]


def update_homework(
    db: Session,
    *,
    actor: User,
    homework_id: uuid.UUID,
    payload: UpdateHomeworkRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> HomeworkAssignmentItem:
    """Update homework status, due date, marks, or instructions safely."""
    school_id = _require_school_id(actor)
    hw = db.execute(
        select(HomeworkAssignment)
        .where(
            HomeworkAssignment.school_id == school_id,
            HomeworkAssignment.id == homework_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if hw is None:
        raise AppError(404, "HOMEWORK_NOT_FOUND", "Homework assignment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=hw.section_id,
        subject_id=hw.subject_id,
    )

    before_state = {
        "title": hw.title,
        "status": hw.status.value,
        "due_at": hw.due_at.isoformat(),
        "max_marks": hw.max_marks,
    }
    if payload.title is not None:
        hw.title = payload.title
    if payload.instructions is not None:
        hw.instructions = payload.instructions
    if payload.due_at is not None:
        hw.due_at = (
            payload.due_at.replace(tzinfo=UTC)
            if payload.due_at.tzinfo is None
            else payload.due_at.astimezone(UTC)
        )
    if payload.max_marks is not None:
        highest_graded = db.execute(
            select(func.max(HomeworkSubmission.score)).where(
                HomeworkSubmission.school_id == school_id,
                HomeworkSubmission.homework_id == hw.id,
            )
        ).scalar_one()
        if highest_graded is not None and payload.max_marks < int(highest_graded):
            raise AppError(
                409,
                "HOMEWORK_MAX_MARKS_CONFLICT",
                "Cannot lower max marks below an already graded submission score.",
            )
        hw.max_marks = payload.max_marks
    if payload.status is not None:
        hw.status = payload.status
    if payload.attachment_keys is not None:
        hw.attachment_keys = _assert_attachment_keys_owned_and_exist(
            school_id=school_id,
            actor_id=actor.id,
            storage=storage,
            raw_keys=payload.attachment_keys,
            existing_keys=list(hw.attachment_keys or []),
        )
    db.flush()

    record_audit_log(
        db,
        action="HOMEWORK_UPDATED",
        entity_type="homework_assignment",
        entity_id=hw.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "title": hw.title,
            "status": hw.status.value,
            "due_at": hw.due_at.isoformat(),
            "max_marks": hw.max_marks,
        },
    )
    db.commit()
    db.refresh(hw)
    return _hydrate_homework_items(db, school_id=school_id, assignments=[hw])[0]


def list_homework_submissions(
    db: Session,
    *,
    actor: User,
    homework_id: uuid.UUID,
    limit: int,
    offset: int,
) -> TeacherHomeworkSubmissionsResponse:
    """List full student roster submission status (including unsubmitted PENDING rows)."""
    school_id = _require_school_id(actor)
    hw = db.execute(
        select(HomeworkAssignment).where(
            HomeworkAssignment.school_id == school_id,
            HomeworkAssignment.id == homework_id,
        )
    ).scalar_one_or_none()
    if hw is None:
        raise AppError(404, "HOMEWORK_NOT_FOUND", "Homework assignment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=hw.section_id,
        subject_id=hw.subject_id,
    )

    enrolment_rows = db.execute(
        select(StudentEnrolment.student_id, StudentEnrolment.roll_number)
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == hw.section_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
        .order_by(StudentEnrolment.roll_number.asc().nullslast())
    ).all()
    roll_by_student: dict[uuid.UUID, int | None] = {
        stu_id: roll for stu_id, roll in enrolment_rows
    }
    ordered_student_ids: list[uuid.UUID] = [stu_id for stu_id, _ in enrolment_rows]

    submissions = (
        db.execute(
            select(HomeworkSubmission).where(
                HomeworkSubmission.school_id == school_id,
                HomeworkSubmission.homework_id == hw.id,
            )
        )
        .scalars()
        .all()
    )
    sub_by_student = {sub.student_id: sub for sub in submissions}
    for stu_id in sub_by_student:
        if stu_id not in roll_by_student:
            ordered_student_ids.append(stu_id)

    total = len(ordered_student_ids)
    page_ids = ordered_student_ids[offset : offset + limit]

    user_info: dict[uuid.UUID, tuple[str, str]] = {}
    if page_ids:
        for u_id, full_name, adm_no in db.execute(
            select(User.id, User.full_name, StudentProfile.admission_number)
            .join(
                StudentProfile,
                (StudentProfile.school_id == User.school_id)
                & (StudentProfile.user_id == User.id),
            )
            .where(User.school_id == school_id, User.id.in_(page_ids))
        ).all():
            user_info[u_id] = (full_name, adm_no)

    # Read audited reminder timestamps too so students without submission rows show reminded_at.
    audit_reminder_by_student: dict[uuid.UUID, datetime] = {}
    if page_ids:
        reminder_logs = (
            db.execute(
                select(AuditLog)
                .where(
                    AuditLog.school_id == school_id,
                    AuditLog.entity_type == "homework_assignment",
                    AuditLog.entity_id == hw.id,
                    AuditLog.action == "HOMEWORK_REMINDER_SENT",
                )
                .order_by(AuditLog.created_at.desc())
            )
            .scalars()
            .all()
        )
        page_id_strs = {str(sid): sid for sid in page_ids}
        for log in reminder_logs:
            state = log.after_state or {}
            sid_raw = state.get("student_id")
            if isinstance(sid_raw, str) and sid_raw in page_id_strs:
                sid = page_id_strs[sid_raw]
                audit_reminder_by_student.setdefault(sid, log.created_at)

    roster_items: list[TeacherHomeworkSubmissionRosterItem] = []
    for stu_id in page_ids:
        stu_name, adm_no = user_info.get(stu_id, ("Student", "-"))
        sub = sub_by_student.get(stu_id)
        if sub is None:
            roster_items.append(
                TeacherHomeworkSubmissionRosterItem(
                    submission_id=None,
                    student_id=stu_id,
                    student_name=stu_name,
                    roll_number=roll_by_student.get(stu_id),
                    admission_number=adm_no,
                    status="PENDING",
                    submission_text=None,
                    attachments=[],
                    submitted_at=None,
                    score=None,
                    teacher_feedback=None,
                    graded_at=None,
                    reminder_sent_at=audit_reminder_by_student.get(stu_id),
                )
            )
        else:
            effective_reminded = sub.reminder_sent_at or audit_reminder_by_student.get(stu_id)
            if (
                sub.reminder_sent_at is not None
                and stu_id in audit_reminder_by_student
                and audit_reminder_by_student[stu_id] > sub.reminder_sent_at
            ):
                effective_reminded = audit_reminder_by_student[stu_id]

            roster_items.append(
                TeacherHomeworkSubmissionRosterItem(
                    submission_id=sub.id,
                    student_id=stu_id,
                    student_name=stu_name,
                    roll_number=roll_by_student.get(stu_id),
                    admission_number=adm_no,
                    status=sub.status.value,
                    submission_text=sub.submission_text,
                    attachments=_to_attachment_descriptors(list(sub.attachment_keys or [])),
                    submitted_at=sub.submitted_at,
                    score=sub.score,
                    teacher_feedback=sub.teacher_feedback,
                    graded_at=sub.graded_at,
                    reminder_sent_at=effective_reminded,
                )
            )

    hw_item = _hydrate_homework_items(db, school_id=school_id, assignments=[hw])[0]
    return TeacherHomeworkSubmissionsResponse(
        homework=hw_item,
        items=roster_items,
        total=total,
        limit=limit,
        offset=offset,
    )


def grade_homework_submission(
    db: Session,
    *,
    actor: User,
    submission_id: uuid.UUID,
    payload: GradeHomeworkSubmissionRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherHomeworkSubmissionRosterItem:
    """Record marks and teacher feedback while validating max_marks bounds."""
    school_id = _require_school_id(actor)
    sub = db.execute(
        select(HomeworkSubmission)
        .where(
            HomeworkSubmission.school_id == school_id,
            HomeworkSubmission.id == submission_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if sub is None:
        raise AppError(404, "SUBMISSION_NOT_FOUND", "Homework submission not found.")

    hw = db.execute(
        select(HomeworkAssignment).where(
            HomeworkAssignment.school_id == school_id,
            HomeworkAssignment.id == sub.homework_id,
        )
    ).scalar_one()
    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=hw.section_id,
        subject_id=hw.subject_id,
    )

    if payload.score is not None and hw.max_marks is not None and payload.score > hw.max_marks:
        raise AppError(
            422,
            "SCORE_EXCEEDS_MAX_MARKS",
            f"Score cannot exceed assignment max marks ({hw.max_marks}).",
        )

    before_state = {
        "homework_id": hw.id,
        "student_id": sub.student_id,
        "status": sub.status.value,
        "score": sub.score,
    }
    now = datetime.now(UTC)
    sub.status = SubmissionStatus(payload.status)
    sub.score = payload.score
    sub.teacher_feedback = payload.teacher_feedback.strip() if payload.teacher_feedback else None
    sub.graded_by_id = actor.id
    sub.graded_at = now
    db.flush()

    record_audit_log(
        db,
        action="HOMEWORK_GRADED",
        entity_type="homework_submission",
        entity_id=sub.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "homework_id": hw.id,
            "student_id": sub.student_id,
            "status": sub.status.value,
            "score": sub.score,
        },
    )
    db.commit()
    db.refresh(sub)

    stu_row = db.execute(
        select(User.full_name, StudentProfile.admission_number, StudentEnrolment.roll_number)
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id) & (StudentProfile.user_id == User.id),
        )
        .outerjoin(
            StudentEnrolment,
            (StudentEnrolment.school_id == User.school_id)
            & (StudentEnrolment.student_id == User.id)
            & (StudentEnrolment.section_id == hw.section_id)
            & (StudentEnrolment.status == EnrolmentStatus.ACTIVE),
        )
        .where(User.school_id == school_id, User.id == sub.student_id)
    ).one()
    return TeacherHomeworkSubmissionRosterItem(
        submission_id=sub.id,
        student_id=sub.student_id,
        student_name=stu_row[0],
        roll_number=stu_row[2],
        admission_number=stu_row[1],
        status=sub.status.value,
        submission_text=sub.submission_text,
        attachments=_to_attachment_descriptors(list(sub.attachment_keys or [])),
        submitted_at=sub.submitted_at,
        score=sub.score,
        teacher_feedback=sub.teacher_feedback,
        graded_at=sub.graded_at,
        reminder_sent_at=sub.reminder_sent_at,
    )


def send_homework_reminder(
    db: Session,
    *,
    actor: User,
    homework_id: uuid.UUID,
    student_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> HomeworkReminderResponse:
    """Record a gentle homework reminder audit entry without creating a fake submission."""
    school_id = _require_school_id(actor)
    hw = db.execute(
        select(HomeworkAssignment).where(
            HomeworkAssignment.school_id == school_id,
            HomeworkAssignment.id == homework_id,
        )
    ).scalar_one_or_none()
    if hw is None:
        raise AppError(404, "HOMEWORK_NOT_FOUND", "Homework assignment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=hw.section_id,
        subject_id=hw.subject_id,
    )

    enrolled = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == hw.section_id,
            StudentEnrolment.student_id == student_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if enrolled is None:
        raise AppError(404, "STUDENT_NOT_IN_SECTION", "Student is not enrolled in this section.")

    sub = db.execute(
        select(HomeworkSubmission)
        .where(
            HomeworkSubmission.school_id == school_id,
            HomeworkSubmission.homework_id == hw.id,
            HomeworkSubmission.student_id == student_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if sub is not None and sub.status == SubmissionStatus.GRADED:
        raise AppError(
            409,
            "HOMEWORK_ALREADY_GRADED",
            "Homework submission has already been graded.",
        )

    now = datetime.now(UTC)
    if sub is not None:
        sub.reminder_sent_at = now
        db.flush()

    record_audit_log(
        db,
        action="HOMEWORK_REMINDER_SENT",
        entity_type="homework_assignment",
        entity_id=hw.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "homework_id": hw.id,
            "student_id": student_id,
            "reminded_at": now.isoformat(),
        },
    )
    db.commit()
    return HomeworkReminderResponse(
        homework_id=hw.id,
        student_id=student_id,
        reminded_at=now,
    )


# ---------------------------------------------------------------------------
# Student Homework Endpoints
# ---------------------------------------------------------------------------


def _build_student_homework_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    section: Section,
    school_class: SchoolClass,
    assignments: list[HomeworkAssignment],
) -> list[StudentHomeworkItem]:
    """Serialize non-draft homework assignments together with strictly one student's state."""
    if not assignments:
        return []

    hw_ids = [hw.id for hw in assignments]
    subject_ids = {hw.subject_id for hw in assignments}
    topic_ids = {hw.topic_id for hw in assignments if hw.topic_id is not None}

    subject_map = {
        s_id: s_name
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all()
    }
    topic_map: dict[uuid.UUID, str] = {}
    if topic_ids:
        topic_map = {
            t_id: t_title
            for t_id, t_title in db.execute(
                select(SyllabusTopic.id, SyllabusTopic.title).where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.id.in_(topic_ids),
                )
            ).all()
        }

    submissions = (
        db.execute(
            select(HomeworkSubmission).where(
                HomeworkSubmission.school_id == school_id,
                HomeworkSubmission.student_id == student_id,
                HomeworkSubmission.homework_id.in_(hw_ids),
            )
        )
        .scalars()
        .all()
    )
    sub_map = {sub.homework_id: sub for sub in submissions}
    now = datetime.now(UTC)

    items: list[StudentHomeworkItem] = []
    for hw in assignments:
        sub = sub_map.get(hw.id)
        sub_view = (
            StudentHomeworkSubmissionView(
                submission_id=sub.id,
                status=sub.status,
                submission_text=sub.submission_text,
                attachments=_to_attachment_descriptors(list(sub.attachment_keys or [])),
                submitted_at=sub.submitted_at,
                score=sub.score,
                teacher_feedback=sub.teacher_feedback,
                graded_at=sub.graded_at,
                reminder_sent_at=sub.reminder_sent_at,
            )
            if sub is not None
            else None
        )
        items.append(
            StudentHomeworkItem(
                homework_id=hw.id,
                section_id=section.id,
                class_name=school_class.name,
                section_name=section.name,
                subject_id=hw.subject_id,
                subject_name=subject_map.get(hw.subject_id, "Subject"),
                topic_id=hw.topic_id,
                topic_title=topic_map.get(hw.topic_id) if hw.topic_id else None,
                title=hw.title,
                instructions=hw.instructions,
                due_at=hw.due_at,
                max_marks=hw.max_marks,
                status=hw.status,
                attachments=_to_attachment_descriptors(list(hw.attachment_keys or [])),
                my_submission=sub_view,
                is_overdue=(sub is None and now > hw.due_at),
                created_at=hw.created_at,
            )
        )
    return items


def list_student_homework(
    db: Session,
    *,
    student: User,
    subject_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> StudentHomeworkListResponse:
    """List published and closed homework tasks for the consented student's section."""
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
        return StudentHomeworkListResponse(
            student_id=student.id,
            section_id=None,
            class_name=None,
            section_name=None,
            items=[],
            total=0,
            limit=limit,
            offset=offset,
        )

    section, school_class, _ = enrolment
    filters = [
        HomeworkAssignment.school_id == school_id,
        HomeworkAssignment.section_id == section.id,
        HomeworkAssignment.status != HomeworkStatus.DRAFT,
    ]
    if subject_id is not None:
        filters.append(HomeworkAssignment.subject_id == subject_id)

    total = int(db.execute(select(func.count(HomeworkAssignment.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(HomeworkAssignment)
            .where(*filters)
            .order_by(HomeworkAssignment.due_at.desc(), HomeworkAssignment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    items = _build_student_homework_items(
        db,
        school_id=school_id,
        student_id=student.id,
        section=section,
        school_class=school_class,
        assignments=list(rows),
    )
    return StudentHomeworkListResponse(
        student_id=student.id,
        section_id=section.id,
        class_name=school_class.name,
        section_name=section.name,
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def submit_student_homework(
    db: Session,
    *,
    student: User,
    homework_id: uuid.UUID,
    payload: SubmitHomeworkRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SubmitHomeworkResponse:
    """Create or update a student homework submission cleanly within consent and deadline rules."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    hw = db.execute(
        select(HomeworkAssignment).where(
            HomeworkAssignment.school_id == school_id,
            HomeworkAssignment.id == homework_id,
        )
    ).scalar_one_or_none()
    if hw is None or hw.status == HomeworkStatus.DRAFT:
        raise AppError(404, "HOMEWORK_NOT_FOUND", "Homework assignment not found.")
    if hw.status == HomeworkStatus.CLOSED:
        raise AppError(
            409,
            "HOMEWORK_CLOSED",
            "Submissions are closed for this homework assignment.",
        )

    enrolled = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == hw.section_id,
            StudentEnrolment.student_id == student.id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if enrolled is None:
        raise AppError(403, "FORBIDDEN", "You are not enrolled in this homework section.")

    existing = db.execute(
        select(HomeworkSubmission)
        .where(
            HomeworkSubmission.school_id == school_id,
            HomeworkSubmission.homework_id == hw.id,
            HomeworkSubmission.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if existing is not None and existing.status == SubmissionStatus.GRADED:
        raise AppError(
            409,
            "HOMEWORK_ALREADY_GRADED",
            "This homework submission has already been graded.",
        )

    clean_keys = _assert_attachment_keys_owned_and_exist(
        school_id=school_id,
        actor_id=student.id,
        storage=storage,
        raw_keys=payload.attachment_keys,
        existing_keys=list(existing.attachment_keys or []) if existing else None,
    )
    now = datetime.now(UTC)
    new_status = SubmissionStatus.LATE if now > hw.due_at else SubmissionStatus.SUBMITTED

    if existing is None:
        sub = HomeworkSubmission(
            school_id=school_id,
            homework_id=hw.id,
            student_id=student.id,
            status=new_status,
            submission_text=payload.submission_text,
            attachment_keys=clean_keys,
            submitted_at=now,
        )
        db.add(sub)
    else:
        sub = existing
        sub.status = new_status
        sub.submission_text = payload.submission_text
        sub.attachment_keys = clean_keys
        sub.submitted_at = now

    db.flush()

    record_audit_log(
        db,
        action="HOMEWORK_SUBMITTED",
        entity_type="homework_submission",
        entity_id=sub.id,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "homework_id": hw.id,
            "student_id": student.id,
            "status": sub.status.value,
            "attachment_count": len(clean_keys),
        },
    )
    db.commit()
    db.refresh(sub)
    return SubmitHomeworkResponse(
        homework_id=hw.id,
        submission=StudentHomeworkSubmissionView(
            submission_id=sub.id,
            status=sub.status,
            submission_text=sub.submission_text,
            attachments=_to_attachment_descriptors(list(sub.attachment_keys or [])),
            submitted_at=sub.submitted_at,
            score=sub.score,
            teacher_feedback=sub.teacher_feedback,
            graded_at=sub.graded_at,
            reminder_sent_at=sub.reminder_sent_at,
        ),
    )


# ---------------------------------------------------------------------------
# Student & Teacher Doubts (Append-only Dialogue + Teacher-only AI Draft)
# ---------------------------------------------------------------------------


def _load_thread_messages(
    db: Session,
    *,
    school_id: uuid.UUID,
    thread_ids: list[uuid.UUID],
) -> dict[uuid.UUID, list[PublicDoubtMessageItem]]:
    """Fetch chronological append-only messages and sender display names per thread."""
    if not thread_ids:
        return {}
    rows = db.execute(
        select(DoubtMessage, User.full_name)
        .join(
            User,
            (User.school_id == DoubtMessage.school_id)
            & (User.id == DoubtMessage.sender_user_id),
        )
        .where(
            DoubtMessage.school_id == school_id,
            DoubtMessage.thread_id.in_(thread_ids),
        )
        .order_by(DoubtMessage.created_at.asc(), DoubtMessage.id.asc())
    ).all()

    grouped: dict[uuid.UUID, list[PublicDoubtMessageItem]] = defaultdict(list)
    for msg, sender_name in rows:
        grouped[msg.thread_id].append(
            PublicDoubtMessageItem(
                id=msg.id,
                thread_id=msg.thread_id,
                sender_user_id=msg.sender_user_id,
                sender_name=sender_name,
                sender_role=msg.sender_role,
                body=msg.body,
                attachments=_to_attachment_descriptors(list(msg.attachment_keys or [])),
                ai_assisted_draft=msg.ai_assisted_draft,
                human_verified=msg.human_verified,
                created_at=msg.created_at,
            )
        )
    return grouped


def _hydrate_student_doubt_summaries(
    db: Session,
    *,
    school_id: uuid.UUID,
    threads: list[DoubtThread],
) -> list[StudentDoubtThreadSummary]:
    """Serialize doubt threads strictly without ai_draft_suggestion for students and parents."""
    if not threads:
        return []

    thread_ids = [t.id for t in threads]
    subject_ids = {t.subject_id for t in threads}
    chapter_ids = {t.chapter_id for t in threads if t.chapter_id is not None}
    topic_ids = {t.topic_id for t in threads if t.topic_id is not None}

    subject_map = {
        s_id: s_name
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all()
    }
    chapter_map: dict[uuid.UUID, str] = {}
    if chapter_ids:
        chapter_map = {
            c_id: c_title
            for c_id, c_title in db.execute(
                select(SyllabusChapter.id, SyllabusChapter.title).where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.id.in_(chapter_ids),
                )
            ).all()
        }
    topic_map: dict[uuid.UUID, str] = {}
    if topic_ids:
        topic_map = {
            t_id: t_title
            for t_id, t_title in db.execute(
                select(SyllabusTopic.id, SyllabusTopic.title).where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.id.in_(topic_ids),
                )
            ).all()
        }

    msg_stats = {
        tid: (int(cnt), last_at)
        for tid, cnt, last_at in db.execute(
            select(
                DoubtMessage.thread_id,
                func.count(DoubtMessage.id),
                func.max(DoubtMessage.created_at),
            )
            .where(
                DoubtMessage.school_id == school_id,
                DoubtMessage.thread_id.in_(thread_ids),
            )
            .group_by(DoubtMessage.thread_id)
        ).all()
    }

    items: list[StudentDoubtThreadSummary] = []
    for t in threads:
        cnt, last_at = msg_stats.get(t.id, (0, None))
        items.append(
            StudentDoubtThreadSummary(
                id=t.id,
                section_id=t.section_id,
                subject_id=t.subject_id,
                subject_name=subject_map.get(t.subject_id, "Subject"),
                chapter_id=t.chapter_id,
                chapter_title=chapter_map.get(t.chapter_id) if t.chapter_id else None,
                topic_id=t.topic_id,
                topic_title=topic_map.get(t.topic_id) if t.topic_id else None,
                title=t.title,
                status=t.status,
                message_count=cnt,
                last_message_at=last_at,
                resolved_at=t.resolved_at,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )
    return items


def create_student_doubt(
    db: Session,
    *,
    student: User,
    payload: CreateDoubtRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudentDoubtThreadDetailResponse:
    """Open an OPEN human-first student doubt thread without any automatic AI reply."""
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
        raise AppError(
            409,
            "ENROLMENT_REQUIRED",
            "Active class section enrolment is required to ask a doubt.",
        )

    section, _, _ = enrolment
    subj = db.execute(
        select(Subject).where(
            Subject.school_id == school_id,
            Subject.id == payload.subject_id,
            Subject.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if subj is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    resolved_chapter_id = payload.chapter_id
    if payload.topic_id is not None:
        topic_row = db.execute(
            select(SyllabusTopic, SyllabusChapter)
            .join(
                SyllabusChapter,
                (SyllabusChapter.school_id == SyllabusTopic.school_id)
                & (SyllabusChapter.id == SyllabusTopic.chapter_id),
            )
            .where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.id == payload.topic_id,
                SyllabusChapter.section_id == section.id,
                SyllabusChapter.subject_id == subj.id,
            )
        ).one_or_none()
        if topic_row is None:
            raise AppError(404, "TOPIC_NOT_FOUND", "Lesson topic not found for your section.")
        _, chapter = topic_row
        if resolved_chapter_id is not None and resolved_chapter_id != chapter.id:
            raise AppError(409, "TOPIC_CHAPTER_MISMATCH", "Topic does not match chapter.")
        resolved_chapter_id = chapter.id
    elif resolved_chapter_id is not None:
        chap_ok = db.execute(
            select(SyllabusChapter.id).where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.id == resolved_chapter_id,
                SyllabusChapter.section_id == section.id,
                SyllabusChapter.subject_id == subj.id,
            )
        ).scalar_one_or_none()
        if chap_ok is None:
            raise AppError(404, "CHAPTER_NOT_FOUND", "Chapter not found for your section.")

    # Route doubt to the assigned subject teacher first, falling back to active class teacher.
    assigned_teacher_id = db.execute(
        select(SectionSubjectAssignment.teacher_id).where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.section_id == section.id,
            SectionSubjectAssignment.subject_id == subj.id,
            SectionSubjectAssignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if assigned_teacher_id is None:
        assigned_teacher_id = db.execute(
            select(TeacherSectionAssignment.teacher_id)
            .where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.section_id == section.id,
                TeacherSectionAssignment.is_active.is_(True),
            )
            .order_by(TeacherSectionAssignment.assignment_role.asc())
            .limit(1)
        ).scalar_one_or_none()

    clean_keys = _assert_attachment_keys_owned_and_exist(
        school_id=school_id,
        actor_id=student.id,
        storage=storage,
        raw_keys=payload.attachment_keys,
    )
    thread = DoubtThread(
        school_id=school_id,
        section_id=section.id,
        subject_id=subj.id,
        chapter_id=resolved_chapter_id,
        topic_id=payload.topic_id,
        student_id=student.id,
        assigned_teacher_id=assigned_teacher_id,
        title=payload.title,
        status=DoubtStatus.OPEN,
    )
    db.add(thread)
    db.flush()

    msg = DoubtMessage(
        school_id=school_id,
        thread_id=thread.id,
        sender_user_id=student.id,
        sender_role=UserRole.STUDENT,
        body=payload.body,
        attachment_keys=clean_keys,
        ai_assisted_draft=False,
        human_verified=True,
    )
    db.add(msg)
    db.flush()

    record_audit_log(
        db,
        action="DOUBT_CREATED",
        entity_type="doubt_thread",
        entity_id=thread.id,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": student.id,
            "section_id": section.id,
            "subject_id": subj.id,
            "title": thread.title,
        },
    )
    db.commit()
    db.refresh(thread)
    return get_student_doubt_detail(db, student=student, thread_id=thread.id)


def list_student_doubts(
    db: Session,
    *,
    student: User,
    status_filter: DoubtStatus | None,
    limit: int,
    offset: int,
) -> StudentDoubtListResponse:
    """List only the authenticated student's own doubt threads."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    filters = [
        DoubtThread.school_id == school_id,
        DoubtThread.student_id == student.id,
    ]
    if status_filter is not None:
        filters.append(DoubtThread.status == status_filter)

    total = int(db.execute(select(func.count(DoubtThread.id)).where(*filters)).scalar_one())
    threads = (
        db.execute(
            select(DoubtThread)
            .where(*filters)
            .order_by(DoubtThread.updated_at.desc(), DoubtThread.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    summaries = _hydrate_student_doubt_summaries(
        db,
        school_id=school_id,
        threads=list(threads),
    )
    return StudentDoubtListResponse(items=summaries, total=total, limit=limit, offset=offset)


def get_student_doubt_detail(
    db: Session,
    *,
    student: User,
    thread_id: uuid.UUID,
) -> StudentDoubtThreadDetailResponse:
    """Fetch a single student's doubt thread and messages (never includes AI drafts)."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    thread = db.execute(
        select(DoubtThread).where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
            DoubtThread.student_id == student.id,
        )
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")

    summary = _hydrate_student_doubt_summaries(db, school_id=school_id, threads=[thread])[0]
    messages_map = _load_thread_messages(db, school_id=school_id, thread_ids=[thread.id])
    return StudentDoubtThreadDetailResponse(
        thread=summary,
        messages=messages_map.get(thread.id, []),
    )


def post_student_doubt_reply(
    db: Session,
    *,
    student: User,
    thread_id: uuid.UUID,
    payload: ReplyDoubtRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudentDoubtThreadDetailResponse:
    """Append a student follow-up message to their own active doubt thread."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    thread = db.execute(
        select(DoubtThread)
        .where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
            DoubtThread.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")
    if thread.status == DoubtStatus.RESOLVED:
        raise AppError(
            409,
            "DOUBT_RESOLVED",
            "This doubt is already marked resolved. Ask a new question if needed.",
        )

    clean_keys = _assert_attachment_keys_owned_and_exist(
        school_id=school_id,
        actor_id=student.id,
        storage=storage,
        raw_keys=payload.attachment_keys,
    )
    msg = DoubtMessage(
        school_id=school_id,
        thread_id=thread.id,
        sender_user_id=student.id,
        sender_role=UserRole.STUDENT,
        body=payload.body,
        attachment_keys=clean_keys,
        ai_assisted_draft=False,
        human_verified=True,
    )
    db.add(msg)
    # Reopen an answered thread when the student asks a follow-up question.
    if thread.status == DoubtStatus.ANSWERED:
        thread.status = DoubtStatus.OPEN
    thread.updated_at = datetime.now(UTC)
    db.flush()

    record_audit_log(
        db,
        action="DOUBT_MESSAGE_ADDED",
        entity_type="doubt_thread",
        entity_id=thread.id,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"student_id": student.id, "status": thread.status.value},
    )
    db.commit()
    return get_student_doubt_detail(db, student=student, thread_id=thread.id)


def _hydrate_teacher_doubts(
    db: Session,
    *,
    school_id: uuid.UUID,
    threads: list[DoubtThread],
) -> list[TeacherDoubtThreadItem]:
    """Hydrate teacher doubt queue items including teacher-only AI draft suggestions."""
    if not threads:
        return []

    thread_ids = [t.id for t in threads]
    section_ids = {t.section_id for t in threads}
    subject_ids = {t.subject_id for t in threads}
    chapter_ids = {t.chapter_id for t in threads if t.chapter_id is not None}
    topic_ids = {t.topic_id for t in threads if t.topic_id is not None}
    user_ids = {t.student_id for t in threads} | {
        t.assigned_teacher_id for t in threads if t.assigned_teacher_id is not None
    }

    section_map = {
        sec_id: (cls_name, sec_name)
        for sec_id, sec_name, cls_name in db.execute(
            select(Section.id, Section.name, SchoolClass.name)
            .join(
                SchoolClass,
                (SchoolClass.school_id == Section.school_id)
                & (SchoolClass.id == Section.class_id),
            )
            .where(Section.school_id == school_id, Section.id.in_(section_ids))
        ).all()
    }
    subject_map = {
        s_id: s_name
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all()
    }
    chapter_map: dict[uuid.UUID, str] = {}
    if chapter_ids:
        chapter_map = {
            c_id: c_title
            for c_id, c_title in db.execute(
                select(SyllabusChapter.id, SyllabusChapter.title).where(
                    SyllabusChapter.school_id == school_id,
                    SyllabusChapter.id.in_(chapter_ids),
                )
            ).all()
        }
    topic_map: dict[uuid.UUID, str] = {}
    if topic_ids:
        topic_map = {
            t_id: t_title
            for t_id, t_title in db.execute(
                select(SyllabusTopic.id, SyllabusTopic.title).where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.id.in_(topic_ids),
                )
            ).all()
        }
    user_map = {
        u_id: u_name
        for u_id, u_name in db.execute(
            select(User.id, User.full_name).where(
                User.school_id == school_id,
                User.id.in_(user_ids),
            )
        ).all()
    }
    messages_by_thread = _load_thread_messages(db, school_id=school_id, thread_ids=thread_ids)

    items: list[TeacherDoubtThreadItem] = []
    for t in threads:
        cls_name, sec_name = section_map.get(t.section_id, ("Class", "Section"))
        msgs = messages_by_thread.get(t.id, [])
        items.append(
            TeacherDoubtThreadItem(
                id=t.id,
                school_id=t.school_id,
                section_id=t.section_id,
                class_name=cls_name,
                section_name=sec_name,
                subject_id=t.subject_id,
                subject_name=subject_map.get(t.subject_id, "Subject"),
                chapter_id=t.chapter_id,
                chapter_title=chapter_map.get(t.chapter_id) if t.chapter_id else None,
                topic_id=t.topic_id,
                topic_title=topic_map.get(t.topic_id) if t.topic_id else None,
                student_id=t.student_id,
                student_name=user_map.get(t.student_id, "Student"),
                assigned_teacher_id=t.assigned_teacher_id,
                assigned_teacher_name=(
                    user_map.get(t.assigned_teacher_id) if t.assigned_teacher_id else None
                ),
                title=t.title,
                status=t.status,
                ai_draft_suggestion=t.ai_draft_suggestion,
                ai_draft_generated_at=t.ai_draft_generated_at,
                message_count=len(msgs),
                messages=msgs,
                resolved_at=t.resolved_at,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )
    return items


def list_teacher_doubts(
    db: Session,
    *,
    teacher: User,
    status_filter: DoubtStatus | None,
    section_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> TeacherDoubtListResponse:
    """List doubt threads strictly inside sections or subjects assigned to the teacher."""
    school_id = _require_school_id(teacher)
    if section_id is not None:
        _assert_actor_section_subject_access(
            db,
            actor=teacher,
            section_id=section_id,
            subject_id=subject_id,
        )

    class_sec_ids, subj_pairs = _teacher_assigned_section_and_subject_filters(
        db,
        school_id=school_id,
        teacher_id=teacher.id,
    )
    if not class_sec_ids and not subj_pairs:
        return TeacherDoubtListResponse(items=[], total=0, limit=limit, offset=offset)

    scope_clauses = []
    if class_sec_ids:
        scope_clauses.append(DoubtThread.section_id.in_(class_sec_ids))
    for sec, subj in subj_pairs:
        scope_clauses.append(
            (DoubtThread.section_id == sec) & (DoubtThread.subject_id == subj)
        )

    filters = [DoubtThread.school_id == school_id, or_(*scope_clauses)]
    if status_filter is not None:
        filters.append(DoubtThread.status == status_filter)
    if section_id is not None:
        filters.append(DoubtThread.section_id == section_id)
    if subject_id is not None:
        filters.append(DoubtThread.subject_id == subject_id)

    total = int(db.execute(select(func.count(DoubtThread.id)).where(*filters)).scalar_one())
    threads = (
        db.execute(
            select(DoubtThread)
            .where(*filters)
            .order_by(DoubtThread.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return TeacherDoubtListResponse(
        items=_hydrate_teacher_doubts(db, school_id=school_id, threads=list(threads)),
        total=total,
        limit=limit,
        offset=offset,
    )


def generate_teacher_doubt_ai_draft(
    db: Session,
    *,
    teacher: User,
    gateway: AIGatewayProvider,
    thread_id: uuid.UUID,
    request_id: str | None,
) -> TeacherDoubtAIDraftResponse:
    """Scrub student/school PII and store a teacher-only AI draft suggestion on DoubtThread."""
    school_id = _require_school_id(teacher)
    thread = db.execute(
        select(DoubtThread)
        .where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")

    school, _, _, school_class = _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=thread.section_id,
        subject_id=thread.subject_id,
    )
    subject = db.execute(
        select(Subject).where(
            Subject.school_id == school_id,
            Subject.id == thread.subject_id,
        )
    ).scalar_one()

    chapter_title = "General Concept"
    if thread.chapter_id is not None:
        chap = db.execute(
            select(SyllabusChapter.title).where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.id == thread.chapter_id,
            )
        ).scalar_one_or_none()
        if chap:
            chapter_title = chap

    lesson_summary = ""
    if thread.topic_id is not None:
        topic_row = db.execute(
            select(SyllabusTopic.summary_notes).where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.id == thread.topic_id,
            )
        ).scalar_one_or_none()
        if topic_row:
            lesson_summary = topic_row

    # Collect known school/student/teacher identifiers so sanitizer scrubs them out of prompts.
    student_user = db.execute(
        select(User).where(User.school_id == school_id, User.id == thread.student_id)
    ).scalar_one()
    student_profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == thread.student_id,
        )
    ).scalar_one_or_none()
    known_identifiers: list[str] = [
        student_user.full_name,
        teacher.full_name,
        school.name,
    ]
    for opt in (
        student_user.email,
        student_user.phone,
        student_profile.admission_number if student_profile else None,
        student_profile.student_card_code if student_profile else None,
    ):
        if opt:
            known_identifiers.append(opt)

    latest_student_msg = (
        db.execute(
            select(DoubtMessage.body)
            .where(
                DoubtMessage.school_id == school_id,
                DoubtMessage.thread_id == thread.id,
                DoubtMessage.sender_role == UserRole.STUDENT,
            )
            .order_by(DoubtMessage.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        or thread.title
    )
    raw_question = f"{thread.title}: {latest_student_msg}"

    output, stripped_count, used_provider, used_model, ai_status = execute_ai_doubt_draft(
        db,
        ai_gateway=gateway,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        chapter_title=chapter_title,
        lesson_summary=lesson_summary,
        raw_question=raw_question,
        known_identifiers=known_identifiers,
        request_id=request_id,
    )

    combined_draft_text = (
        f"{output.draft_answer}\n\nExplanation steps:\n"
        + "\n".join(f"- {step}" for step in output.explanation_steps)
    )
    now = datetime.now(UTC)
    thread.ai_draft_suggestion = combined_draft_text
    thread.ai_draft_generated_at = now
    db.flush()

    record_audit_log(
        db,
        action="DOUBT_AI_DRAFT_GENERATED",
        entity_type="doubt_thread",
        entity_id=thread.id,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        after_state={
            "provider": used_provider,
            "ai_status": ai_status,
            "pii_stripped_fields": stripped_count,
        },
    )
    db.commit()

    return TeacherDoubtAIDraftResponse(
        thread_id=thread.id,
        draft_answer=output.draft_answer,
        explanation_steps=output.explanation_steps,
        suggested_keywords=output.suggested_keywords,
        requires_teacher_review=output.requires_teacher_review,
        combined_draft_text=combined_draft_text,
        provider_name=used_provider,
        model_name=used_model,
        ai_status=ai_status,
        pii_stripped_fields=stripped_count,
        generated_at=now,
    )


def reply_teacher_doubt(
    db: Session,
    *,
    teacher: User,
    thread_id: uuid.UUID,
    payload: ReplyDoubtRequest,
    storage: AttachmentStorageAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherDoubtThreadItem:
    """Send a human-verified teacher response onto the append-only doubt thread."""
    school_id = _require_school_id(teacher)
    thread = db.execute(
        select(DoubtThread)
        .where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")

    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=thread.section_id,
        subject_id=thread.subject_id,
    )
    clean_keys = _assert_attachment_keys_owned_and_exist(
        school_id=school_id,
        actor_id=teacher.id,
        storage=storage,
        raw_keys=payload.attachment_keys,
    )
    msg = DoubtMessage(
        school_id=school_id,
        thread_id=thread.id,
        sender_user_id=teacher.id,
        sender_role=UserRole.TEACHER,
        body=payload.body,
        attachment_keys=clean_keys,
        ai_assisted_draft=payload.ai_assisted_draft,
        human_verified=True,
    )
    db.add(msg)
    thread.assigned_teacher_id = teacher.id
    if payload.mark_answered and thread.status == DoubtStatus.OPEN:
        thread.status = DoubtStatus.ANSWERED
    thread.updated_at = datetime.now(UTC)
    db.flush()

    record_audit_log(
        db,
        action="DOUBT_REPLIED",
        entity_type="doubt_thread",
        entity_id=thread.id,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": thread.student_id,
            "status": thread.status.value,
            "ai_assisted_draft": payload.ai_assisted_draft,
        },
    )
    db.commit()
    db.refresh(thread)
    return _hydrate_teacher_doubts(db, school_id=school_id, threads=[thread])[0]


def resolve_teacher_doubt(
    db: Session,
    *,
    teacher: User,
    thread_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherDoubtThreadItem:
    """Mark an assigned student doubt thread RESOLVED."""
    school_id = _require_school_id(teacher)
    thread = db.execute(
        select(DoubtThread)
        .where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")

    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=thread.section_id,
        subject_id=thread.subject_id,
    )
    now = datetime.now(UTC)
    if thread.status != DoubtStatus.RESOLVED:
        thread.status = DoubtStatus.RESOLVED
        thread.resolved_at = now
        thread.assigned_teacher_id = thread.assigned_teacher_id or teacher.id
        db.flush()

        record_audit_log(
            db,
            action="DOUBT_RESOLVED",
            entity_type="doubt_thread",
            entity_id=thread.id,
            school_id=school_id,
            actor_user_id=teacher.id,
            actor_role=teacher.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            after_state={"student_id": thread.student_id, "status": DoubtStatus.RESOLVED.value},
        )
        db.commit()
        db.refresh(thread)
    return _hydrate_teacher_doubts(db, school_id=school_id, threads=[thread])[0]


# ---------------------------------------------------------------------------
# School Admin Oversight Views
# ---------------------------------------------------------------------------


def list_school_homework_overview(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    status_filter: HomeworkStatus | None,
    search: str | None,
    limit: int,
    offset: int,
) -> SchoolHomeworkOverviewResponse:
    """Return school-wide homework submission progress for School Admin monitoring."""
    school_id = _require_school_id(school_admin)

    status_counts_raw = db.execute(
        select(HomeworkAssignment.status, func.count(HomeworkAssignment.id))
        .where(HomeworkAssignment.school_id == school_id)
        .group_by(HomeworkAssignment.status)
    ).all()
    counts_by_status = {st: int(cnt) for st, cnt in status_counts_raw}

    total_subs = int(
        db.execute(
            select(func.count(HomeworkSubmission.id)).where(
                HomeworkSubmission.school_id == school_id
            )
        ).scalar_one()
    )
    graded_subs = int(
        db.execute(
            select(func.count(HomeworkSubmission.id)).where(
                HomeworkSubmission.school_id == school_id,
                HomeworkSubmission.status == SubmissionStatus.GRADED,
            )
        ).scalar_one()
    )

    filters = [HomeworkAssignment.school_id == school_id]
    if section_id is not None:
        filters.append(HomeworkAssignment.section_id == section_id)
    if subject_id is not None:
        filters.append(HomeworkAssignment.subject_id == subject_id)
    if status_filter is not None:
        filters.append(HomeworkAssignment.status == status_filter)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(HomeworkAssignment.title.ilike(pattern))

    total = int(db.execute(select(func.count(HomeworkAssignment.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(HomeworkAssignment)
            .where(*filters)
            .order_by(HomeworkAssignment.due_at.desc(), HomeworkAssignment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return SchoolHomeworkOverviewResponse(
        summary=SchoolHomeworkSummary(
            total_assignments=sum(counts_by_status.values()),
            published_assignments=counts_by_status.get(HomeworkStatus.PUBLISHED, 0),
            draft_assignments=counts_by_status.get(HomeworkStatus.DRAFT, 0),
            closed_assignments=counts_by_status.get(HomeworkStatus.CLOSED, 0),
            total_submissions=total_subs,
            graded_submissions=graded_subs,
        ),
        items=_hydrate_homework_items(db, school_id=school_id, assignments=list(rows)),
        total=total,
        limit=limit,
        offset=offset,
    )


def list_school_doubts_overview(
    db: Session,
    *,
    school_admin: User,
    status_filter: DoubtStatus | None,
    section_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    search: str | None,
    limit: int,
    offset: int,
) -> SchoolAdminDoubtListResponse:
    """Return school-wide doubt SLA monitoring without exposing unverified AI drafts."""
    school_id = _require_school_id(school_admin)

    counts_by_status = {
        st: int(cnt)
        for st, cnt in db.execute(
            select(DoubtThread.status, func.count(DoubtThread.id))
            .where(DoubtThread.school_id == school_id)
            .group_by(DoubtThread.status)
        ).all()
    }
    cutoff_24h = datetime.now(UTC) - timedelta(hours=24)
    open_over_24h = int(
        db.execute(
            select(func.count(DoubtThread.id)).where(
                DoubtThread.school_id == school_id,
                DoubtThread.status == DoubtStatus.OPEN,
                DoubtThread.created_at < cutoff_24h,
            )
        ).scalar_one()
    )

    filters = [DoubtThread.school_id == school_id]
    if status_filter is not None:
        filters.append(DoubtThread.status == status_filter)
    if section_id is not None:
        filters.append(DoubtThread.section_id == section_id)
    if subject_id is not None:
        filters.append(DoubtThread.subject_id == subject_id)
    if search and search.strip():
        filters.append(DoubtThread.title.ilike(f"%{search.strip()}%"))

    total = int(db.execute(select(func.count(DoubtThread.id)).where(*filters)).scalar_one())
    threads = (
        db.execute(
            select(DoubtThread)
            .where(*filters)
            .order_by(DoubtThread.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    items: list[SchoolAdminDoubtItem] = []
    if threads:
        thread_ids = [t.id for t in threads]
        section_ids = {t.section_id for t in threads}
        subject_ids = {t.subject_id for t in threads}
        user_ids = {t.student_id for t in threads} | {
            t.assigned_teacher_id for t in threads if t.assigned_teacher_id is not None
        }

        section_map = {
            sec_id: (cls_name, sec_name)
            for sec_id, sec_name, cls_name in db.execute(
                select(Section.id, Section.name, SchoolClass.name)
                .join(
                    SchoolClass,
                    (SchoolClass.school_id == Section.school_id)
                    & (SchoolClass.id == Section.class_id),
                )
                .where(Section.school_id == school_id, Section.id.in_(section_ids))
            ).all()
        }
        subject_map = {
            s_id: s_name
            for s_id, s_name in db.execute(
                select(Subject.id, Subject.name).where(
                    Subject.school_id == school_id,
                    Subject.id.in_(subject_ids),
                )
            ).all()
        }
        user_map = {
            u_id: u_name
            for u_id, u_name in db.execute(
                select(User.id, User.full_name).where(
                    User.school_id == school_id,
                    User.id.in_(user_ids),
                )
            ).all()
        }
        msg_stats = {
            tid: (int(cnt), last_at)
            for tid, cnt, last_at in db.execute(
                select(
                    DoubtMessage.thread_id,
                    func.count(DoubtMessage.id),
                    func.max(DoubtMessage.created_at),
                )
                .where(
                    DoubtMessage.school_id == school_id,
                    DoubtMessage.thread_id.in_(thread_ids),
                )
                .group_by(DoubtMessage.thread_id)
            ).all()
        }
        for t in threads:
            cls_name, sec_name = section_map.get(t.section_id, ("Class", "Section"))
            cnt, last_at = msg_stats.get(t.id, (0, None))
            items.append(
                SchoolAdminDoubtItem(
                    id=t.id,
                    section_id=t.section_id,
                    class_name=cls_name,
                    section_name=sec_name,
                    subject_id=t.subject_id,
                    subject_name=subject_map.get(t.subject_id, "Subject"),
                    student_id=t.student_id,
                    student_name=user_map.get(t.student_id, "Student"),
                    assigned_teacher_id=t.assigned_teacher_id,
                    assigned_teacher_name=(
                        user_map.get(t.assigned_teacher_id) if t.assigned_teacher_id else None
                    ),
                    title=t.title,
                    status=t.status,
                    message_count=cnt,
                    last_message_at=last_at,
                    resolved_at=t.resolved_at,
                    created_at=t.created_at,
                    updated_at=t.updated_at,
                )
            )

    return SchoolAdminDoubtListResponse(
        summary=SchoolDoubtSummary(
            total_threads=sum(counts_by_status.values()),
            open_threads=counts_by_status.get(DoubtStatus.OPEN, 0),
            answered_threads=counts_by_status.get(DoubtStatus.ANSWERED, 0),
            resolved_threads=counts_by_status.get(DoubtStatus.RESOLVED, 0),
            open_over_24h=open_over_24h,
        ),
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


# ---------------------------------------------------------------------------
# Parent Child Academics Overview (Zero Unverified AI Drafts)
# ---------------------------------------------------------------------------


def get_parent_child_academics(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ParentChildAcademicsResponse:
    """Return actively linked child homework progress and doubt counts."""
    school_id = _require_school_id(parent)
    child_row = db.execute(
        select(User)
        .join(
            ParentStudent,
            (ParentStudent.school_id == User.school_id) & (ParentStudent.student_id == User.id),
        )
        .where(
            User.id == student_id,
            User.school_id == school_id,
            User.role == UserRole.STUDENT,
            ParentStudent.parent_id == parent.id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if child_row is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=child_row.id,
    )
    homework_items: list[StudentHomeworkItem] = []
    class_name: str | None = None
    section_name: str | None = None
    if enrolment is not None:
        section, school_class, _ = enrolment
        class_name = school_class.name
        section_name = section.name
        hw_rows = (
            db.execute(
                select(HomeworkAssignment)
                .where(
                    HomeworkAssignment.school_id == school_id,
                    HomeworkAssignment.section_id == section.id,
                    HomeworkAssignment.status != HomeworkStatus.DRAFT,
                )
                .order_by(HomeworkAssignment.due_at.desc(), HomeworkAssignment.created_at.desc())
                .limit(50)
            )
            .scalars()
            .all()
        )
        homework_items = _build_student_homework_items(
            db,
            school_id=school_id,
            student_id=child_row.id,
            section=section,
            school_class=school_class,
            assignments=list(hw_rows),
        )

    doubt_counts = {
        st: int(cnt)
        for st, cnt in db.execute(
            select(DoubtThread.status, func.count(DoubtThread.id))
            .where(
                DoubtThread.school_id == school_id,
                DoubtThread.student_id == child_row.id,
            )
            .group_by(DoubtThread.status)
        ).all()
    }
    recent_threads = (
        db.execute(
            select(DoubtThread)
            .where(
                DoubtThread.school_id == school_id,
                DoubtThread.student_id == child_row.id,
            )
            .order_by(DoubtThread.updated_at.desc(), DoubtThread.created_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    recent_summaries = _hydrate_student_doubt_summaries(
        db,
        school_id=school_id,
        threads=list(recent_threads),
    )

    quiz_available, quiz_summary = get_parent_quiz_summary(
        db,
        school_id=school_id,
        student_id=child_row.id,
        section_id=enrolment[0].id if enrolment is not None else None,
    )

    return ParentChildAcademicsResponse(
        student_id=child_row.id,
        full_name=child_row.full_name,
        class_name=class_name,
        section_name=section_name,
        homework_items=homework_items,
        doubt_summary=ParentDoubtSummary(
            total_threads=sum(doubt_counts.values()),
            open_count=doubt_counts.get(DoubtStatus.OPEN, 0),
            answered_count=doubt_counts.get(DoubtStatus.ANSWERED, 0),
            resolved_count=doubt_counts.get(DoubtStatus.RESOLVED, 0),
            recent_threads=recent_summaries,
        ),
        quizzes_available=quiz_available,
        quiz_summary=quiz_summary,
    )


def list_student_section_subjects(
    db: Session,
    *,
    student: User,
) -> StudentSubjectsResponse:
    """Return active subjects assigned to the consented student's section."""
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
        return StudentSubjectsResponse(
            section_id=None,
            class_name=None,
            section_name=None,
            items=[],
        )
    section, school_class, _ = enrolment
    rows = db.execute(
        select(Subject.id, Subject.code, Subject.name, User.full_name)
        .join(
            SectionSubjectAssignment,
            (SectionSubjectAssignment.school_id == Subject.school_id)
            & (SectionSubjectAssignment.subject_id == Subject.id),
        )
        .outerjoin(
            User,
            (User.school_id == SectionSubjectAssignment.school_id)
            & (User.id == SectionSubjectAssignment.teacher_id),
        )
        .where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.section_id == section.id,
            SectionSubjectAssignment.is_active.is_(True),
            Subject.is_active.is_(True),
        )
        .order_by(Subject.name.asc())
    ).all()
    return StudentSubjectsResponse(
        section_id=section.id,
        class_name=school_class.name,
        section_name=section.name,
        items=[
            StudentSectionSubjectItem(
                subject_id=s_id,
                subject_code=s_code,
                subject_name=s_name,
                teacher_name=t_name,
            )
            for s_id, s_code, s_name, t_name in rows
        ],
    )


def resolve_student_doubt(
    db: Session,
    *,
    student: User,
    thread_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudentDoubtThreadDetailResponse:
    """Allow a consented student to mark their own doubt thread RESOLVED."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    thread = db.execute(
        select(DoubtThread)
        .where(
            DoubtThread.school_id == school_id,
            DoubtThread.id == thread_id,
            DoubtThread.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if thread is None:
        raise AppError(404, "DOUBT_NOT_FOUND", "Doubt thread not found.")

    if thread.status != DoubtStatus.RESOLVED:
        thread.status = DoubtStatus.RESOLVED
        thread.resolved_at = datetime.now(UTC)
        db.flush()

        record_audit_log(
            db,
            action="DOUBT_RESOLVED",
            entity_type="doubt_thread",
            entity_id=thread.id,
            school_id=school_id,
            actor_user_id=student.id,
            actor_role=student.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            after_state={"student_id": student.id, "status": DoubtStatus.RESOLVED.value},
        )
        db.commit()
    return get_student_doubt_detail(db, student=student, thread_id=thread.id)
