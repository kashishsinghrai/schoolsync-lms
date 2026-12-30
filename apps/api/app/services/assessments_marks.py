"""Services for graded assessments, optimistic-locked marks, report cards, and study hints."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import (
    AcademicYear,
    SchoolClass,
    Section,
    StudentEnrolment,
    TeacherSectionAssignment,
)
from app.models.assessments import (
    Assessment,
    ReportCardNote,
    StudentMark,
)
from app.models.enums import (
    ConsentType,
    LinkStatus,
    PublishStatus,
    ResourceApprovalStatus,
    UserRole,
)
from app.models.school import School
from app.models.syllabus import (
    LearningResource,
    SectionSubjectAssignment,
    Subject,
    SyllabusChapter,
)
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.assessments import (
    AssessmentListResponse,
    AssessmentMarksResponse,
    AssessmentSummaryResponse,
    CreateAssessmentRequest,
    NextFocusResourceItem,
    OverrideMarksRequest,
    ParentReportCardResponse,
    ReportCardNoteItem,
    SaveMarksRequest,
    StudentMarkRosterItem,
    StudentResultsResponse,
    StudentSubjectResultItem,
    StudentTermResultGroup,
    StudyHintRequest,
    StudyHintResponse,
    TermLockRequest,
    TermLockResponse,
    UpsertReportCardNoteRequest,
)
from app.services.ai_gateway import AIGatewayProvider, execute_ai_study_hint
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.syllabus import (
    _assert_actor_section_subject_access,
    _require_school_id,
    _resolve_active_student_enrolment,
)


def _compute_result_band(
    *,
    is_absent: bool,
    marks_obtained: Decimal | None,
    pass_marks: Decimal,
) -> Literal["PASS", "NEEDS_HELP", "ABSENT", "NOT_ENTERED"]:
    if is_absent:
        return "ABSENT"
    if marks_obtained is None:
        return "NOT_ENTERED"
    return "PASS" if marks_obtained >= pass_marks else "NEEDS_HELP"


def _compute_performance_band(
    *,
    is_absent: bool,
    marks_obtained: Decimal | None,
    max_marks: Decimal,
    pass_marks: Decimal,
) -> Literal["STRONG", "ON_TRACK", "NEEDS_PRACTICE", "ABSENT"]:
    if is_absent or marks_obtained is None:
        return "ABSENT"
    if max_marks > 0 and (marks_obtained / max_marks) >= Decimal("0.75"):
        return "STRONG"
    if marks_obtained >= pass_marks:
        return "ON_TRACK"
    return "NEEDS_PRACTICE"


def _get_section_roster_for_date(
    db: Session,
    *,
    school_id: uuid.UUID,
    section_id: uuid.UUID,
    target_date: Any,
) -> list[tuple[User, StudentProfile | None, int | None]]:
    """Return enrolled roster for a section on target_date without teacher contact PII."""
    rows = db.execute(
        select(User, StudentProfile, StudentEnrolment.roll_number)
        .join(
            StudentEnrolment,
            (StudentEnrolment.school_id == User.school_id)
            & (StudentEnrolment.student_id == User.id),
        )
        .outerjoin(
            StudentProfile,
            (StudentProfile.school_id == User.school_id)
            & (StudentProfile.user_id == User.id),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == section_id,
            StudentEnrolment.start_date <= target_date,
            or_(
                StudentEnrolment.end_date.is_(None),
                StudentEnrolment.end_date >= target_date,
            ),
        )
        .order_by(StudentEnrolment.roll_number.asc().nulls_last(), User.full_name.asc())
    ).all()
    return [(user, profile, roll) for user, profile, roll in rows]


def _hydrate_assessment_summary(
    db: Session,
    *,
    school_id: uuid.UUID,
    assessment: Assessment,
) -> AssessmentSummaryResponse:
    sec_name, class_name, subj_name = db.execute(
        select(Section.name, SchoolClass.name, Subject.name)
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .join(
            Subject,
            (Subject.school_id == assessment.school_id)
            & (Subject.id == assessment.subject_id),
        )
        .where(Section.school_id == school_id, Section.id == assessment.section_id)
    ).one()

    enrolled_count = len(
        _get_section_roster_for_date(
            db,
            school_id=school_id,
            section_id=assessment.section_id,
            target_date=assessment.assessment_date,
        )
    )
    entered_count = int(
        db.execute(
            select(func.count(StudentMark.id)).where(
                StudentMark.school_id == school_id,
                StudentMark.assessment_id == assessment.id,
            )
        ).scalar_one()
    )
    return AssessmentSummaryResponse(
        id=assessment.id,
        section_id=assessment.section_id,
        class_name=class_name,
        section_name=sec_name,
        subject_id=assessment.subject_id,
        subject_name=subj_name,
        term_label=assessment.term_label,
        name=assessment.name,
        assessment_type=assessment.assessment_type,
        assessment_date=assessment.assessment_date,
        max_marks=assessment.max_marks,
        pass_marks=assessment.pass_marks,
        status=assessment.status,
        version=assessment.version,
        entered_count=entered_count,
        enrolled_count=enrolled_count,
        published_at=assessment.published_at,
    )


def list_assessments(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID | None,
    subject_id: uuid.UUID | None,
    term_label: str | None,
    limit: int,
    offset: int,
) -> AssessmentListResponse:
    """List paginated school assessments filtered by optional section, subject, and term."""
    school_id = _require_school_id(actor)
    if section_id is not None:
        _assert_actor_section_subject_access(
            db,
            actor=actor,
            section_id=section_id,
            subject_id=subject_id,
        )

    filters: list[Any] = [Assessment.school_id == school_id]
    if actor.role == UserRole.TEACHER and section_id is None:
        sec_ids = set(
            db.execute(
                select(SectionSubjectAssignment.section_id).where(
                    SectionSubjectAssignment.school_id == school_id,
                    SectionSubjectAssignment.teacher_id == actor.id,
                    SectionSubjectAssignment.is_active.is_(True),
                )
            ).scalars()
        )
        sec_ids |= set(
            db.execute(
                select(TeacherSectionAssignment.section_id).where(
                    TeacherSectionAssignment.school_id == school_id,
                    TeacherSectionAssignment.teacher_id == actor.id,
                    TeacherSectionAssignment.is_active.is_(True),
                )
            ).scalars()
        )
        if not sec_ids:
            return AssessmentListResponse(items=[], total=0, limit=limit, offset=offset)
        filters.append(Assessment.section_id.in_(sec_ids))

    if section_id is not None:
        filters.append(Assessment.section_id == section_id)
    if subject_id is not None:
        filters.append(Assessment.subject_id == subject_id)
    if term_label is not None and term_label.strip():
        filters.append(Assessment.term_label == term_label.strip())

    total = int(db.execute(select(func.count(Assessment.id)).where(*filters)).scalar_one())
    rows = list(
        db.execute(
            select(Assessment)
            .where(*filters)
            .order_by(Assessment.assessment_date.desc(), Assessment.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return AssessmentListResponse(
        items=[_hydrate_assessment_summary(db, school_id=school_id, assessment=a) for a in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_assessment(
    db: Session,
    *,
    actor: User,
    payload: CreateAssessmentRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssessmentSummaryResponse:
    """Create a DRAFT assessment for an active section and subject."""
    school_id = _require_school_id(actor)
    _, section, academic_year, _ = _assert_actor_section_subject_access(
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

    if not (academic_year.start_date <= payload.assessment_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Assessment date must fall inside the section's academic year.",
        )

    assessment = Assessment(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        subject_id=subject.id,
        term_label=payload.term_label,
        name=payload.name,
        assessment_type=payload.assessment_type,
        assessment_date=payload.assessment_date,
        max_marks=payload.max_marks,
        pass_marks=payload.pass_marks,
        status=PublishStatus.DRAFT,
        created_by_id=actor.id,
        version=1,
    )
    db.add(assessment)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AppError(
            409,
            "DUPLICATE_ASSESSMENT",
            "An assessment with that name already exists for this section and subject.",
        ) from exc

    record_audit_log(
        db,
        action="ASSESSMENT_CREATED",
        entity_type="assessment",
        entity_id=assessment.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"name": assessment.name, "term_label": assessment.term_label},
    )
    db.commit()
    return _hydrate_assessment_summary(db, school_id=school_id, assessment=assessment)


def get_assessment_marks(
    db: Session,
    *,
    actor: User,
    assessment_id: uuid.UUID,
) -> AssessmentMarksResponse:
    """Return assessment details and per-student marks roster without teacher contact PII."""
    school_id = _require_school_id(actor)
    assessment = db.execute(
        select(Assessment).where(Assessment.school_id == school_id, Assessment.id == assessment_id)
    ).scalar_one_or_none()
    if assessment is None:
        raise AppError(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=assessment.section_id,
        subject_id=assessment.subject_id,
    )

    roster_rows = _get_section_roster_for_date(
        db,
        school_id=school_id,
        section_id=assessment.section_id,
        target_date=assessment.assessment_date,
    )
    marks_by_student = {
        mark.student_id: mark
        for mark in db.execute(
            select(StudentMark).where(
                StudentMark.school_id == school_id,
                StudentMark.assessment_id == assessment.id,
            )
        ).scalars()
    }

    roster_items: list[StudentMarkRosterItem] = []
    for student_user, profile, roll_no in roster_rows:
        mark = marks_by_student.get(student_user.id)
        roster_items.append(
            StudentMarkRosterItem(
                student_id=student_user.id,
                full_name=student_user.full_name,
                admission_number=profile.admission_number if profile else None,
                roll_number=roll_no,
                marks_obtained=mark.marks_obtained if mark else None,
                is_absent=mark.is_absent if mark else False,
                result_band=_compute_result_band(
                    is_absent=mark.is_absent if mark else False,
                    marks_obtained=mark.marks_obtained if mark else None,
                    pass_marks=assessment.pass_marks,
                ),
                remarks=mark.remarks if mark else None,
                version=mark.version if mark else 0,
            )
        )

    return AssessmentMarksResponse(
        assessment=_hydrate_assessment_summary(db, school_id=school_id, assessment=assessment),
        roster=roster_items,
    )


def _apply_marks_entries(
    db: Session,
    *,
    school_id: uuid.UUID,
    assessment: Assessment,
    actor: User,
    entries: list[Any],
) -> tuple[int, list[dict[str, Any]]]:
    roster_student_ids = {
        user.id
        for user, _, _ in _get_section_roster_for_date(
            db,
            school_id=school_id,
            section_id=assessment.section_id,
            target_date=assessment.assessment_date,
        )
    }
    entry_by_student = {entry.student_id: entry for entry in entries}
    for sid, entry in entry_by_student.items():
        if sid not in roster_student_ids:
            raise AppError(
                400,
                "STUDENT_NOT_IN_SECTION",
                "Student is not enrolled in this assessment's section on the exam date.",
            )
        if not entry.is_absent and entry.marks_obtained is not None:
            if entry.marks_obtained < Decimal("0") or entry.marks_obtained > assessment.max_marks:
                raise AppError(
                    400,
                    "MARKS_OUT_OF_RANGE",
                    f"Marks must be between 0 and {assessment.max_marks}.",
                )

    existing_marks = {
        mark.student_id: mark
        for mark in db.execute(
            select(StudentMark)
            .where(
                StudentMark.school_id == school_id,
                StudentMark.assessment_id == assessment.id,
                StudentMark.student_id.in_(sorted(entry_by_student.keys())),
            )
            .order_by(StudentMark.student_id.asc())
            .with_for_update()
        ).scalars()
    }

    changes: list[dict[str, Any]] = []
    for sid in sorted(entry_by_student.keys()):
        entry = entry_by_student[sid]
        mark = existing_marks.get(sid)
        if mark is None:
            mark = StudentMark(
                school_id=school_id,
                assessment_id=assessment.id,
                student_id=sid,
                marks_obtained=None if entry.is_absent else entry.marks_obtained,
                is_absent=entry.is_absent,
                remarks=entry.remarks,
                entered_by_id=actor.id,
                updated_by_id=actor.id,
                version=1,
            )
            db.add(mark)
            changes.append(
                {
                    "student_id": str(sid),
                    "after": "ABSENT" if entry.is_absent else str(entry.marks_obtained),
                }
            )
        else:
            prev = "ABSENT" if mark.is_absent else str(mark.marks_obtained)
            mark.marks_obtained = None if entry.is_absent else entry.marks_obtained
            mark.is_absent = entry.is_absent
            mark.remarks = entry.remarks
            mark.updated_by_id = actor.id
            mark.version += 1
            changes.append(
                {
                    "student_id": str(sid),
                    "before": prev,
                    "after": "ABSENT" if entry.is_absent else str(entry.marks_obtained),
                }
            )

    assessment.version += 1
    db.flush()
    return len(changes), changes


def save_assessment_marks(
    db: Session,
    *,
    actor: User,
    assessment_id: uuid.UUID,
    payload: SaveMarksRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssessmentMarksResponse:
    """Save or update marks for a DRAFT assessment using optimistic version locking."""
    school_id = _require_school_id(actor)
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.school_id == school_id, Assessment.id == assessment_id)
        .with_for_update()
    ).scalar_one_or_none()
    if assessment is None:
        raise AppError(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=assessment.section_id,
        subject_id=assessment.subject_id,
    )
    if assessment.status != PublishStatus.DRAFT:
        raise AppError(
            403,
            "ASSESSMENT_LOCKED",
            "Published or locked assessments cannot be modified without admin override.",
        )
    if payload.expected_version != assessment.version:
        raise AppError(
            409,
            "ASSESSMENT_VERSION_CONFLICT",
            "Marks were updated by another session. Refresh and retry with latest version.",
        )

    count, changes = _apply_marks_entries(
        db,
        school_id=school_id,
        assessment=assessment,
        actor=actor,
        entries=payload.entries,
    )

    first_sid = uuid.UUID(changes[0]["student_id"]) if count == 1 else None
    record_audit_log(
        db,
        action="MARKS_SAVED",
        entity_type="student_mark",
        entity_id=assessment.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "assessment_id": assessment.id,
            "updated_count": count,
            "version": assessment.version,
            **({"student_id": first_sid} if first_sid is not None else {}),
        },
    )
    db.commit()
    return get_assessment_marks(db, actor=actor, assessment_id=assessment.id)


def publish_assessment(
    db: Session,
    *,
    actor: User,
    assessment_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssessmentSummaryResponse:
    """Publish a DRAFT assessment so students and parents can view its marks."""
    school_id = _require_school_id(actor)
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.school_id == school_id, Assessment.id == assessment_id)
        .with_for_update()
    ).scalar_one_or_none()
    if assessment is None:
        raise AppError(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=assessment.section_id,
        subject_id=assessment.subject_id,
    )
    if assessment.status != PublishStatus.DRAFT:
        raise AppError(409, "INVALID_ASSESSMENT_STATUS", "Assessment is already published.")

    entered_count = int(
        db.execute(
            select(func.count(StudentMark.id)).where(
                StudentMark.school_id == school_id,
                StudentMark.assessment_id == assessment.id,
            )
        ).scalar_one()
    )
    if entered_count == 0:
        raise AppError(
            409,
            "NO_MARKS_ENTERED",
            "Enter at least one student mark or absence before publishing.",
        )

    assessment.status = PublishStatus.PUBLISHED
    assessment.published_by_id = actor.id
    assessment.published_at = datetime.now(UTC)
    assessment.version += 1
    db.flush()

    record_audit_log(
        db,
        action="ASSESSMENT_PUBLISHED",
        entity_type="assessment",
        entity_id=assessment.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"status": assessment.status.value, "entered_count": entered_count},
    )
    db.commit()
    return _hydrate_assessment_summary(db, school_id=school_id, assessment=assessment)


def lock_assessment(
    db: Session,
    *,
    school_admin: User,
    assessment_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssessmentSummaryResponse:
    """Lock a PUBLISHED assessment cleanly for final report card governance."""
    school_id = _require_school_id(school_admin)
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.school_id == school_id, Assessment.id == assessment_id)
        .with_for_update()
    ).scalar_one_or_none()
    if assessment is None:
        raise AppError(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")
    if assessment.status != PublishStatus.PUBLISHED:
        raise AppError(
            409,
            "INVALID_ASSESSMENT_STATUS",
            "Only PUBLISHED assessments can be locked.",
        )

    assessment.status = PublishStatus.LOCKED
    assessment.version += 1
    db.flush()

    record_audit_log(
        db,
        action="ASSESSMENT_LOCKED",
        entity_type="assessment",
        entity_id=assessment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"status": PublishStatus.LOCKED.value},
    )
    db.commit()
    return _hydrate_assessment_summary(db, school_id=school_id, assessment=assessment)


def override_assessment_marks(
    db: Session,
    *,
    school_admin: User,
    assessment_id: uuid.UUID,
    payload: OverrideMarksRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssessmentMarksResponse:
    """Allow School Admin to correct PUBLISHED or LOCKED marks with a mandatory reason."""
    school_id = _require_school_id(school_admin)
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.school_id == school_id, Assessment.id == assessment_id)
        .with_for_update()
    ).scalar_one_or_none()
    if assessment is None:
        raise AppError(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")
    if assessment.status not in (PublishStatus.PUBLISHED, PublishStatus.LOCKED):
        raise AppError(
            409,
            "INVALID_ASSESSMENT_STATUS",
            "Use standard mark entry while the assessment is still in DRAFT.",
        )
    if payload.expected_version != assessment.version:
        raise AppError(
            409,
            "ASSESSMENT_VERSION_CONFLICT",
            "Marks were modified by another session. Refresh and retry.",
        )

    count, changes = _apply_marks_entries(
        db,
        school_id=school_id,
        assessment=assessment,
        actor=school_admin,
        entries=payload.entries,
    )

    first_sid = uuid.UUID(changes[0]["student_id"]) if count == 1 else None
    record_audit_log(
        db,
        action="MARKS_OVERRIDDEN",
        entity_type="student_mark",
        entity_id=assessment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "assessment_id": assessment.id,
            "reason": payload.reason,
            "updated_count": count,
            "version": assessment.version,
            **({"student_id": first_sid} if first_sid is not None else {}),
        },
    )
    db.commit()
    return get_assessment_marks(db, actor=school_admin, assessment_id=assessment.id)


def lock_term_report_cards(
    db: Session,
    *,
    school_admin: User,
    payload: TermLockRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TermLockResponse:
    """Lock all PUBLISHED assessments for a section and term into LOCKED state."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section).where(Section.school_id == school_id, Section.id == payload.section_id)
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    term_clean = payload.term_label.strip()
    targets = list(
        db.execute(
            select(Assessment)
            .where(
                Assessment.school_id == school_id,
                Assessment.section_id == section.id,
                Assessment.term_label == term_clean,
                Assessment.status == PublishStatus.PUBLISHED,
            )
            .order_by(Assessment.id.asc())
            .with_for_update()
        ).scalars()
    )
    for item in targets:
        item.status = PublishStatus.LOCKED
        item.version += 1

    db.flush()
    record_audit_log(
        db,
        action="TERM_REPORT_CARD_LOCKED",
        entity_type="assessment",
        entity_id=section.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"term_label": term_clean, "locked_count": len(targets)},
    )
    db.commit()
    return TermLockResponse(
        section_id=section.id,
        term_label=term_clean,
        locked_count=len(targets),
    )


def upsert_report_card_note(
    db: Session,
    *,
    actor: User,
    payload: UpsertReportCardNoteRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ReportCardNoteItem:
    """Save or update optional parent home-activity guidance for a student's term report card."""
    school_id = _require_school_id(actor)
    year = db.execute(
        select(AcademicYear).where(
            AcademicYear.school_id == school_id,
            AcademicYear.id == payload.academic_year_id,
        )
    ).scalar_one_or_none()
    if year is None:
        raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")

    enrolment = db.execute(
        select(StudentEnrolment)
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.academic_year_id == payload.academic_year_id,
            StudentEnrolment.student_id == payload.student_id,
        )
        .order_by(StudentEnrolment.start_date.desc())
        .limit(1)
    ).scalar_one_or_none()
    if enrolment is None:
        raise AppError(404, "STUDENT_NOT_IN_YEAR", "Student enrolment not found in academic year.")

    _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=enrolment.section_id,
    )

    note = db.execute(
        select(ReportCardNote)
        .where(
            ReportCardNote.school_id == school_id,
            ReportCardNote.academic_year_id == payload.academic_year_id,
            ReportCardNote.student_id == payload.student_id,
            ReportCardNote.term_label == payload.term_label,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if note is None:
        note = ReportCardNote(
            school_id=school_id,
            academic_year_id=payload.academic_year_id,
            student_id=payload.student_id,
            term_label=payload.term_label,
            help_at_home_tip=payload.help_at_home_tip,
            strength_label=payload.strength_label,
            author_teacher_id=actor.id,
        )
        db.add(note)
    else:
        note.help_at_home_tip = payload.help_at_home_tip
        note.strength_label = payload.strength_label
        note.author_teacher_id = actor.id

    db.flush()
    record_audit_log(
        db,
        action="REPORT_CARD_NOTE_SAVED",
        entity_type="report_card_note",
        entity_id=note.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"student_id": payload.student_id, "term_label": payload.term_label},
    )
    db.commit()
    return ReportCardNoteItem(
        term_label=note.term_label,
        help_at_home_tip=note.help_at_home_tip,
        strength_label=note.strength_label,
        updated_at=note.updated_at,
    )


def _build_term_result_groups(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
) -> tuple[list[StudentTermResultGroup], set[uuid.UUID]]:
    """Aggregate PUBLISHED/LOCKED marks strictly for one student across terms."""
    rows = db.execute(
        select(StudentMark, Assessment, Subject.name)
        .join(
            Assessment,
            (Assessment.school_id == StudentMark.school_id)
            & (Assessment.id == StudentMark.assessment_id),
        )
        .join(
            Subject,
            (Subject.school_id == Assessment.school_id) & (Subject.id == Assessment.subject_id),
        )
        .where(
            StudentMark.school_id == school_id,
            StudentMark.student_id == student_id,
            Assessment.status.in_((PublishStatus.PUBLISHED, PublishStatus.LOCKED)),
        )
        .order_by(Assessment.term_label.asc(), Assessment.assessment_date.desc())
    ).all()

    notes_by_key: dict[tuple[uuid.UUID, str], ReportCardNote] = {
        (n.academic_year_id, n.term_label): n
        for n in db.execute(
            select(ReportCardNote).where(
                ReportCardNote.school_id == school_id,
                ReportCardNote.student_id == student_id,
            )
        ).scalars()
    }

    grouped_items: dict[str, list[StudentSubjectResultItem]] = defaultdict(list)
    grouped_totals: dict[str, tuple[Decimal, Decimal, uuid.UUID]] = {}
    needs_practice_subjects: set[uuid.UUID] = set()

    for mark, assessment, subj_name in rows:
        pct: int | None = None
        if not mark.is_absent and mark.marks_obtained is not None and assessment.max_marks > 0:
            pct = int(
                ((mark.marks_obtained / assessment.max_marks) * Decimal("100")).quantize(
                    Decimal("1")
                )
            )
        band = _compute_performance_band(
            is_absent=mark.is_absent,
            marks_obtained=mark.marks_obtained,
            max_marks=assessment.max_marks,
            pass_marks=assessment.pass_marks,
        )
        if band == "NEEDS_PRACTICE":
            needs_practice_subjects.add(assessment.subject_id)

        grouped_items[assessment.term_label].append(
            StudentSubjectResultItem(
                assessment_id=assessment.id,
                subject_id=assessment.subject_id,
                subject_name=subj_name,
                term_label=assessment.term_label,
                assessment_name=assessment.name,
                assessment_type=assessment.assessment_type,
                assessment_date=assessment.assessment_date,
                max_marks=assessment.max_marks,
                pass_marks=assessment.pass_marks,
                marks_obtained=mark.marks_obtained,
                is_absent=mark.is_absent,
                percentage=pct,
                performance_band=band,
                remarks=mark.remarks,
            )
        )
        prev_obt, prev_max, _ = grouped_totals.get(
            assessment.term_label,
            (Decimal("0"), Decimal("0"), assessment.academic_year_id),
        )
        if not mark.is_absent and mark.marks_obtained is not None:
            prev_obt += mark.marks_obtained
            prev_max += assessment.max_marks
        grouped_totals[assessment.term_label] = (prev_obt, prev_max, assessment.academic_year_id)

    terms: list[StudentTermResultGroup] = []
    for term_label, items in grouped_items.items():
        obt, max_tot, year_id = grouped_totals[term_label]
        overall_pct = (
            int(((obt / max_tot) * Decimal("100")).quantize(Decimal("1")))
            if max_tot > 0
            else None
        )
        note_row = notes_by_key.get((year_id, term_label))
        note_item = (
            ReportCardNoteItem(
                term_label=note_row.term_label,
                help_at_home_tip=note_row.help_at_home_tip,
                strength_label=note_row.strength_label,
                updated_at=note_row.updated_at,
            )
            if note_row is not None
            else None
        )
        terms.append(
            StudentTermResultGroup(
                term_label=term_label,
                overall_percentage=overall_pct,
                total_obtained=obt,
                total_max=max_tot,
                items=items,
                note=note_item,
            )
        )
    return terms, needs_practice_subjects


def get_student_results(
    db: Session,
    *,
    student: User,
) -> StudentResultsResponse:
    """Return PUBLISHED/LOCKED self results and approved Next Focus resources."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    terms, focus_subject_ids = _build_term_result_groups(
        db,
        school_id=school_id,
        student_id=student.id,
    )

    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=student.id,
    )
    next_focus: list[NextFocusResourceItem] = []
    if enrolment is not None:
        section, _, _ = enrolment
        res_query = (
            select(LearningResource, SyllabusChapter, Subject.name)
            .join(
                SyllabusChapter,
                (SyllabusChapter.school_id == LearningResource.school_id)
                & (SyllabusChapter.id == LearningResource.chapter_id),
            )
            .join(
                Subject,
                (Subject.school_id == SyllabusChapter.school_id)
                & (Subject.id == SyllabusChapter.subject_id),
            )
            .where(
                LearningResource.school_id == school_id,
                SyllabusChapter.section_id == section.id,
                LearningResource.approval_status == ResourceApprovalStatus.APPROVED,
            )
        )
        if focus_subject_ids:
            res_query = res_query.where(SyllabusChapter.subject_id.in_(focus_subject_ids))
        for res, chap, subj_name in db.execute(res_query.limit(5)).all():
            next_focus.append(
                NextFocusResourceItem(
                    resource_id=res.id,
                    subject_id=chap.subject_id,
                    subject_name=subj_name,
                    chapter_title=chap.title,
                    title=res.title,
                    content_url=res.content_url,
                )
            )

    return StudentResultsResponse(
        student_id=student.id,
        full_name=student.full_name,
        terms=terms,
        next_focus_resources=next_focus,
    )


def get_parent_child_report_card(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ParentReportCardResponse:
    """Return PUBLISHED/LOCKED term results and home guidance for an actively linked child."""
    school_id = _require_school_id(parent)
    child_row = db.execute(
        select(User)
        .join(
            ParentStudent,
            (ParentStudent.school_id == User.school_id)
            & (ParentStudent.student_id == User.id),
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
    class_name = enrolment[1].name if enrolment else None
    section_name = enrolment[0].name if enrolment else None
    terms, _ = _build_term_result_groups(
        db,
        school_id=school_id,
        student_id=child_row.id,
    )
    return ParentReportCardResponse(
        student_id=child_row.id,
        full_name=child_row.full_name,
        class_name=class_name,
        section_name=section_name,
        terms=terms,
    )


def generate_student_study_hint(
    db: Session,
    *,
    student: User,
    ai_gateway: AIGatewayProvider,
    payload: StudyHintRequest,
    request_id: str | None,
) -> StudyHintResponse:
    """Generate a Socratic Study Mode hint only when school flag and parent consent allow."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    if not school.ai_study_hints_enabled:
        raise AppError(
            403,
            "AI_STUDY_HINTS_DISABLED",
            "Study Mode AI hints are not enabled for your school.",
        )

    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=student.id,
    )
    if enrolment is None:
        raise AppError(403, "FORBIDDEN", "Active section enrolment is required.")
    section, school_class, _ = enrolment

    subject_row = db.execute(
        select(Subject)
        .join(
            SectionSubjectAssignment,
            (SectionSubjectAssignment.school_id == Subject.school_id)
            & (SectionSubjectAssignment.subject_id == Subject.id),
        )
        .where(
            Subject.school_id == school_id,
            Subject.id == payload.subject_id,
            SectionSubjectAssignment.section_id == section.id,
            SectionSubjectAssignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if subject_row is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not assigned to your section.")

    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
    ).scalar_one_or_none()

    known_identifiers = [
        item
        for item in (
            student.full_name,
            student.email,
            student.phone,
            profile.admission_number if profile else None,
            profile.student_card_code if profile else None,
        )
        if item
    ]

    hint_out, _ = execute_ai_study_hint(
        db,
        ai_gateway=ai_gateway,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role.value,
        grade_level=school_class.name,
        subject_name=subject_row.name,
        chapter_title=payload.chapter_title or subject_row.name,
        raw_task_title=payload.task_title,
        known_identifiers=known_identifiers,
        request_id=request_id,
    )
    db.commit()
    return StudyHintResponse(
        socratic_hint=hint_out.socratic_hint,
        steps=hint_out.steps,
        disclaimer=hint_out.disclaimer,
    )
