"""School-scoped directory query, batch hydration, and audited profile edit services."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.errors import AppError
from app.db.query_utils import escape_like_pattern
from app.models.academic import (
    AcademicYear,
    SchoolClass,
    Section,
    StudentEnrolment,
    TeacherSectionAssignment,
)
from app.models.auth import Invite
from app.models.enums import EnrolmentStatus, InviteRole, LinkStatus, UserRole
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.directory import (
    InviteDirectoryItem,
    InviteDirectoryListResponse,
    InviteStatus,
    ParentDirectoryItem,
    ParentDirectoryListResponse,
    ParentLinkedChildBrief,
    StudentCurrentEnrolmentBrief,
    StudentDirectoryItem,
    StudentDirectoryListResponse,
    TeacherDirectoryItem,
    TeacherDirectoryListResponse,
    TeacherSectionAssignmentBrief,
    UpdateDirectoryContactProfileRequest,
    UpdateStudentProfileRequest,
)
from app.services.audit import record_audit_log
from app.services.consent import get_consent_status_flags_for_students
from app.services.password_reset import revoke_user_sessions

_USER_CONSTRAINT_ERRORS: dict[str, tuple[str, str]] = {
    "uq_users_school_role_email": (
        "EMAIL_ALREADY_EXISTS",
        "Another user with this role already uses that email in this school.",
    ),
    "uq_users_school_role_phone": (
        "PHONE_ALREADY_EXISTS",
        "Another user with this role already uses that phone in this school.",
    ),
}


def _require_school_id(user: User) -> uuid.UUID:
    """Extract non-null tenant school_id from an authenticated SCHOOL_ADMIN."""
    if user.school_id is None:
        raise RuntimeError("School-scoped user must have a non-null school_id.")
    return user.school_id


def _map_user_integrity_error(exc: IntegrityError) -> AppError:
    """Map PostgreSQL unique constraint violations during profile edits to deterministic 409s."""
    orig: Any = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    if isinstance(constraint_name, str) and constraint_name in _USER_CONSTRAINT_ERRORS:
        code, message = _USER_CONSTRAINT_ERRORS[constraint_name]
        return AppError(409, code, message)

    sqlstate = getattr(orig, "sqlstate", None)
    if sqlstate == "23505":
        return AppError(
            409,
            "USER_CONFLICT",
            "Profile update conflicts with an existing account in this school.",
        )
    return AppError(409, "CONSTRAINT_VIOLATION", "Profile update violates database constraints.")


def _derive_invite_status(invite: Invite, *, now: datetime) -> InviteStatus:
    """Derive canonical invite lifecycle state consistently with SQL filter predicates."""
    if invite.accepted_at is not None:
        return InviteStatus.ACCEPTED
    if invite.revoked_at is not None:
        return InviteStatus.REVOKED
    if invite.expires_at <= now:
        return InviteStatus.EXPIRED
    return InviteStatus.PENDING


def _hydrate_teacher_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    teachers: list[User],
) -> list[TeacherDirectoryItem]:
    """Attach active section assignments in one batched query across returned teachers."""
    if not teachers:
        return []

    teacher_ids = [teacher.id for teacher in teachers]
    rows = db.execute(
        select(
            TeacherSectionAssignment.id,
            TeacherSectionAssignment.teacher_id,
            TeacherSectionAssignment.section_id,
            TeacherSectionAssignment.assignment_role,
            Section.name,
            SchoolClass.id,
            SchoolClass.name,
            SchoolClass.grade_level,
            AcademicYear.id,
            AcademicYear.name,
        )
        .join(
            Section,
            and_(
                Section.school_id == TeacherSectionAssignment.school_id,
                Section.id == TeacherSectionAssignment.section_id,
            ),
        )
        .join(
            SchoolClass,
            and_(
                SchoolClass.school_id == Section.school_id,
                SchoolClass.id == Section.class_id,
            ),
        )
        .join(
            AcademicYear,
            and_(
                AcademicYear.school_id == Section.school_id,
                AcademicYear.id == Section.academic_year_id,
            ),
        )
        .where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.teacher_id.in_(teacher_ids),
            TeacherSectionAssignment.is_active.is_(True),
        )
        .order_by(
            AcademicYear.is_current.desc(),
            SchoolClass.grade_level.asc(),
            Section.name.asc(),
            TeacherSectionAssignment.id.asc(),
        )
    ).all()

    sections_by_teacher: dict[uuid.UUID, list[TeacherSectionAssignmentBrief]] = {}
    for row in rows:
        (
            assignment_id,
            teacher_id,
            section_id,
            assignment_role,
            section_name,
            class_id,
            class_name,
            grade_level,
            year_id,
            year_name,
        ) = row
        sections_by_teacher.setdefault(teacher_id, []).append(
            TeacherSectionAssignmentBrief(
                assignment_id=assignment_id,
                section_id=section_id,
                section_name=section_name,
                class_id=class_id,
                class_name=class_name,
                grade_level=grade_level,
                academic_year_id=year_id,
                academic_year_name=year_name,
                assignment_role=assignment_role,
            )
        )

    items: list[TeacherDirectoryItem] = []
    for teacher in teachers:
        assigned = sections_by_teacher.get(teacher.id, [])
        items.append(
            TeacherDirectoryItem(
                id=teacher.id,
                school_id=school_id,
                full_name=teacher.full_name,
                email=teacher.email,
                phone=teacher.phone,
                is_active=teacher.is_active,
                activated=teacher.activated_at is not None,
                activated_at=teacher.activated_at,
                last_login_at=teacher.last_login_at,
                active_section_count=len(assigned),
                assigned_sections=assigned,
                created_at=teacher.created_at,
                updated_at=teacher.updated_at,
            )
        )
    return items


def _hydrate_student_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    pairs: list[tuple[User, StudentProfile]],
) -> list[StudentDirectoryItem]:
    """Attach active parent counts, effective consents, and current placement in batches."""
    if not pairs:
        return []

    student_ids = [student.id for student, _ in pairs]
    parent_count_rows = db.execute(
        select(ParentStudent.student_id, func.count(ParentStudent.id))
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.student_id.in_(student_ids),
            ParentStudent.status == LinkStatus.ACTIVE,
        )
        .group_by(ParentStudent.student_id)
    ).all()
    parent_counts = {sid: int(cnt) for sid, cnt in parent_count_rows}

    consent_flags = get_consent_status_flags_for_students(
        db,
        school_id=school_id,
        student_ids=student_ids,
    )

    enrolment_rows = db.execute(
        select(
            StudentEnrolment.student_id,
            StudentEnrolment.id,
            AcademicYear.id,
            AcademicYear.name,
            Section.id,
            Section.name,
            SchoolClass.id,
            SchoolClass.name,
            SchoolClass.grade_level,
            StudentEnrolment.roll_number,
            StudentEnrolment.start_date,
        )
        .join(
            Section,
            and_(
                Section.school_id == StudentEnrolment.school_id,
                Section.academic_year_id == StudentEnrolment.academic_year_id,
                Section.id == StudentEnrolment.section_id,
            ),
        )
        .join(
            SchoolClass,
            and_(
                SchoolClass.school_id == Section.school_id,
                SchoolClass.id == Section.class_id,
            ),
        )
        .join(
            AcademicYear,
            and_(
                AcademicYear.school_id == Section.school_id,
                AcademicYear.id == Section.academic_year_id,
            ),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.student_id.in_(student_ids),
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
        .order_by(
            AcademicYear.is_current.desc(),
            StudentEnrolment.start_date.desc(),
            StudentEnrolment.id.desc(),
        )
    ).all()

    enrolment_by_student: dict[uuid.UUID, StudentCurrentEnrolmentBrief] = {}
    for row in enrolment_rows:
        (
            sid,
            enrolment_id,
            year_id,
            year_name,
            section_id,
            section_name,
            class_id,
            class_name,
            class_grade_level,
            roll_number,
            start_date,
        ) = row
        # Prefer active enrolment in current academic year when multiple active years overlap.
        if sid in enrolment_by_student:
            continue
        enrolment_by_student[sid] = StudentCurrentEnrolmentBrief(
            enrolment_id=enrolment_id,
            academic_year_id=year_id,
            academic_year_name=year_name,
            section_id=section_id,
            section_name=section_name,
            class_id=class_id,
            class_name=class_name,
            grade_level=class_grade_level,
            roll_number=roll_number,
            start_date=start_date,
        )

    items: list[StudentDirectoryItem] = []
    for student, profile in pairs:
        dp_granted, dp_revoked, card_granted, card_revoked = consent_flags.get(
            student.id, (False, False, False, False)
        )
        items.append(
            StudentDirectoryItem(
                id=student.id,
                school_id=school_id,
                full_name=student.full_name,
                admission_number=profile.admission_number,
                student_card_code=profile.student_card_code,
                grade_level=profile.grade_level,
                email=student.email,
                phone=student.phone,
                is_active=student.is_active,
                activated=student.activated_at is not None,
                activated_at=student.activated_at,
                active_parent_count=parent_counts.get(student.id, 0),
                data_processing_granted=dp_granted,
                data_processing_revoked=dp_revoked,
                attendance_card_granted=card_granted,
                attendance_card_revoked=card_revoked,
                current_enrolment=enrolment_by_student.get(student.id),
                created_at=student.created_at,
                updated_at=student.updated_at,
            )
        )
    return items


def _hydrate_parent_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    parents: list[User],
) -> list[ParentDirectoryItem]:
    """Attach actively linked child summaries in one batched query across returned parents."""
    if not parents:
        return []

    parent_ids = [parent.id for parent in parents]
    ChildUser = aliased(User)
    link_rows = db.execute(
        select(
            ParentStudent.parent_id,
            ParentStudent.id,
            ParentStudent.student_id,
            ChildUser.full_name,
            StudentProfile.admission_number,
            StudentProfile.grade_level,
            ParentStudent.relationship_type,
        )
        .join(
            ChildUser,
            and_(
                ChildUser.school_id == ParentStudent.school_id,
                ChildUser.id == ParentStudent.student_id,
            ),
        )
        .join(
            StudentProfile,
            and_(
                StudentProfile.school_id == ChildUser.school_id,
                StudentProfile.user_id == ChildUser.id,
            ),
        )
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id.in_(parent_ids),
            ParentStudent.status == LinkStatus.ACTIVE,
        )
        .order_by(ChildUser.full_name.asc(), ParentStudent.id.asc())
    ).all()

    children_by_parent: dict[uuid.UUID, list[ParentLinkedChildBrief]] = {}
    for row in link_rows:
        parent_id, link_id, student_id, child_name, adm_num, grade_level, rel_type = row
        children_by_parent.setdefault(parent_id, []).append(
            ParentLinkedChildBrief(
                link_id=link_id,
                student_id=student_id,
                full_name=child_name,
                admission_number=adm_num,
                grade_level=grade_level,
                relationship_type=rel_type,
            )
        )

    items: list[ParentDirectoryItem] = []
    for parent in parents:
        children = children_by_parent.get(parent.id, [])
        items.append(
            ParentDirectoryItem(
                id=parent.id,
                school_id=school_id,
                full_name=parent.full_name,
                email=parent.email,
                phone=parent.phone,
                is_active=parent.is_active,
                activated=parent.activated_at is not None,
                activated_at=parent.activated_at,
                last_login_at=parent.last_login_at,
                linked_children_count=len(children),
                linked_children=children,
                created_at=parent.created_at,
                updated_at=parent.updated_at,
            )
        )
    return items


def list_teachers_directory(
    db: Session,
    *,
    school_admin: User,
    q: str | None = None,
    is_active: bool | None = None,
    section_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> TeacherDirectoryListResponse:
    """List paginated, searchable teachers scoped strictly to caller admin's school."""
    school_id = _require_school_id(school_admin)
    stmt = select(User).where(User.school_id == school_id, User.role == UserRole.TEACHER)

    pattern = escape_like_pattern(q)
    if pattern is not None:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                User.phone.ilike(pattern, escape="\\"),
            )
        )
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if section_id is not None:
        stmt = stmt.where(
            exists(
                select(1).where(
                    TeacherSectionAssignment.school_id == school_id,
                    TeacherSectionAssignment.teacher_id == User.id,
                    TeacherSectionAssignment.section_id == section_id,
                    TeacherSectionAssignment.is_active.is_(True),
                )
            )
        )

    total = int(
        db.execute(stmt.with_only_columns(func.count(User.id)).order_by(None)).scalar_one()
    )
    teachers = list(
        db.execute(
            stmt.order_by(User.full_name.asc(), User.id.asc()).limit(limit).offset(offset)
        ).scalars()
    )
    return TeacherDirectoryListResponse(
        items=_hydrate_teacher_items(db, school_id=school_id, teachers=teachers),
        total=total,
        limit=limit,
        offset=offset,
    )


def list_students_directory(
    db: Session,
    *,
    school_admin: User,
    q: str | None = None,
    grade_level: int | None = None,
    is_active: bool | None = None,
    activated: bool | None = None,
    section_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    has_active_parent: bool | None = None,
    limit: int = 20,
    offset: int = 0,
) -> StudentDirectoryListResponse:
    """List paginated, searchable students scoped strictly to caller admin's school."""
    school_id = _require_school_id(school_admin)
    stmt = (
        select(User, StudentProfile)
        .join(
            StudentProfile,
            and_(
                StudentProfile.school_id == User.school_id,
                StudentProfile.user_id == User.id,
            ),
        )
        .where(User.school_id == school_id, User.role == UserRole.STUDENT)
    )

    pattern = escape_like_pattern(q)
    if pattern is not None:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(pattern, escape="\\"),
                StudentProfile.admission_number.ilike(pattern, escape="\\"),
                StudentProfile.student_card_code.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                User.phone.ilike(pattern, escape="\\"),
            )
        )
    if grade_level is not None:
        stmt = stmt.where(StudentProfile.grade_level == grade_level)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if activated is not None:
        stmt = stmt.where(
            User.activated_at.is_not(None) if activated else User.activated_at.is_(None)
        )
    if section_id is not None or academic_year_id is not None:
        enrolment_clauses = [
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.student_id == User.id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        ]
        if section_id is not None:
            enrolment_clauses.append(StudentEnrolment.section_id == section_id)
        if academic_year_id is not None:
            enrolment_clauses.append(StudentEnrolment.academic_year_id == academic_year_id)
        stmt = stmt.where(exists(select(1).where(*enrolment_clauses)))
    if has_active_parent is not None:
        parent_link_exists = exists(
            select(1).where(
                ParentStudent.school_id == school_id,
                ParentStudent.student_id == User.id,
                ParentStudent.status == LinkStatus.ACTIVE,
            )
        )
        stmt = stmt.where(parent_link_exists if has_active_parent else ~parent_link_exists)

    total = int(
        db.execute(stmt.with_only_columns(func.count(User.id)).order_by(None)).scalar_one()
    )
    pairs = list(
        db.execute(
            stmt.order_by(
                User.full_name.asc(),
                StudentProfile.admission_number.asc(),
                User.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        ).all()
    )
    typed_pairs = [(row[0], row[1]) for row in pairs]
    return StudentDirectoryListResponse(
        items=_hydrate_student_items(db, school_id=school_id, pairs=typed_pairs),
        total=total,
        limit=limit,
        offset=offset,
    )


def list_parents_directory(
    db: Session,
    *,
    school_admin: User,
    q: str | None = None,
    is_active: bool | None = None,
    has_linked_students: bool | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ParentDirectoryListResponse:
    """List paginated, searchable parents scoped strictly to caller admin's school."""
    school_id = _require_school_id(school_admin)
    stmt = select(User).where(User.school_id == school_id, User.role == UserRole.PARENT)

    pattern = escape_like_pattern(q)
    if pattern is not None:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                User.phone.ilike(pattern, escape="\\"),
            )
        )
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if has_linked_students is not None:
        child_link_exists = exists(
            select(1).where(
                ParentStudent.school_id == school_id,
                ParentStudent.parent_id == User.id,
                ParentStudent.status == LinkStatus.ACTIVE,
            )
        )
        stmt = stmt.where(child_link_exists if has_linked_students else ~child_link_exists)

    total = int(
        db.execute(stmt.with_only_columns(func.count(User.id)).order_by(None)).scalar_one()
    )
    parents = list(
        db.execute(
            stmt.order_by(User.full_name.asc(), User.id.asc()).limit(limit).offset(offset)
        ).scalars()
    )
    return ParentDirectoryListResponse(
        items=_hydrate_parent_items(db, school_id=school_id, parents=parents),
        total=total,
        limit=limit,
        offset=offset,
    )


def list_invites_directory(
    db: Session,
    *,
    school_admin: User,
    q: str | None = None,
    status_filter: InviteStatus | None = None,
    role_filter: InviteRole | None = None,
    limit: int = 20,
    offset: int = 0,
) -> InviteDirectoryListResponse:
    """List paginated onboarding invites scoped to caller admin's school."""
    school_id = _require_school_id(school_admin)
    now = datetime.now(UTC)
    inviter = aliased(User)
    target_user = aliased(User)
    target_profile = aliased(StudentProfile)

    stmt = (
        select(Invite, inviter.full_name, target_user.full_name, target_profile.admission_number)
        .outerjoin(
            inviter,
            and_(
                inviter.school_id == Invite.school_id,
                inviter.id == Invite.invited_by_id,
            ),
        )
        .outerjoin(
            target_user,
            and_(
                target_user.school_id == Invite.school_id,
                target_user.id == Invite.target_user_id,
            ),
        )
        .outerjoin(
            target_profile,
            and_(
                target_profile.school_id == Invite.school_id,
                target_profile.user_id == target_user.id,
            ),
        )
        .where(Invite.school_id == school_id)
    )

    pattern = escape_like_pattern(q)
    if pattern is not None:
        stmt = stmt.where(
            or_(
                Invite.email.ilike(pattern, escape="\\"),
                Invite.phone.ilike(pattern, escape="\\"),
                target_user.full_name.ilike(pattern, escape="\\"),
                target_profile.admission_number.ilike(pattern, escape="\\"),
            )
        )
    if role_filter is not None:
        stmt = stmt.where(Invite.role == role_filter)

    if status_filter == InviteStatus.ACCEPTED:
        stmt = stmt.where(Invite.accepted_at.is_not(None))
    elif status_filter == InviteStatus.REVOKED:
        stmt = stmt.where(Invite.accepted_at.is_(None), Invite.revoked_at.is_not(None))
    elif status_filter == InviteStatus.EXPIRED:
        stmt = stmt.where(
            Invite.accepted_at.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at <= now,
        )
    elif status_filter == InviteStatus.PENDING:
        stmt = stmt.where(
            Invite.accepted_at.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at > now,
        )

    total = int(
        db.execute(stmt.with_only_columns(func.count(Invite.id)).order_by(None)).scalar_one()
    )
    rows = list(
        db.execute(
            stmt.order_by(Invite.created_at.desc(), Invite.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )

    items = [
        InviteDirectoryItem(
            id=row[0].id,
            school_id=school_id,
            role=row[0].role,
            target_user_id=row[0].target_user_id,
            target_student_name=row[2] if row[0].role == InviteRole.STUDENT else None,
            target_admission_number=row[3] if row[0].role == InviteRole.STUDENT else None,
            email=row[0].email,
            phone=row[0].phone,
            status=_derive_invite_status(row[0], now=now),
            attempt_count=row[0].attempt_count,
            max_attempts=row[0].max_attempts,
            invited_by_id=row[0].invited_by_id,
            invited_by_name=row[1],
            expires_at=row[0].expires_at,
            accepted_at=row[0].accepted_at,
            revoked_at=row[0].revoked_at,
            created_at=row[0].created_at,
        )
        for row in rows
    ]
    return InviteDirectoryListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def _update_contact_user_profile(
    db: Session,
    *,
    school_admin: User,
    target_id: uuid.UUID,
    expected_role: UserRole,
    not_found_code: str,
    not_found_message: str,
    audit_action: str,
    payload: UpdateDirectoryContactProfileRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> tuple[uuid.UUID, User]:
    """Update a SCHOOL_ADMIN-managed teacher or parent under a row lock and audit trail."""
    school_id = _require_school_id(school_admin)
    # Lock on (id, school_id, role) so cross-school or wrong-role UUIDs return uniform 404.
    target = db.execute(
        select(User)
        .where(
            User.id == target_id,
            User.school_id == school_id,
            User.role == expected_role,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if target is None:
        raise AppError(404, not_found_code, not_found_message)

    was_active = target.is_active
    before_state: dict[str, Any] = {
        "role": target.role.value,
        "full_name": target.full_name,
        "email": target.email,
        "phone": target.phone,
        "is_active": target.is_active,
    }

    fields = payload.model_fields_set
    if "full_name" in fields and payload.full_name is not None:
        target.full_name = payload.full_name
    if "email" in fields:
        target.email = payload.email
    if "phone" in fields:
        target.phone = payload.phone
    if "is_active" in fields and payload.is_active is not None:
        target.is_active = payload.is_active

    # Non-student roles lack username, so at least one login identifier must stay non-null.
    if target.email is None and target.phone is None:
        raise AppError(
            422,
            "LOGIN_IDENTIFIER_REQUIRED",
            f"{expected_role.value} account must retain at least one of email or phone.",
        )

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_user_integrity_error(exc) from exc

    revoked_count: int | None = None
    if was_active and not target.is_active:
        revoked_count = revoke_user_sessions(
            db,
            user=target,
            now=datetime.now(UTC),
            reason="ACCOUNT_DEACTIVATED",
        )

    after_state: dict[str, Any] = {
        "role": target.role.value,
        "full_name": target.full_name,
        "email": target.email,
        "phone": target.phone,
        "is_active": target.is_active,
    }
    if revoked_count is not None:
        after_state["revoked_sessions"] = revoked_count
        after_state["token_version"] = target.token_version

    record_audit_log(
        db,
        action=audit_action,
        entity_type="user",
        entity_id=target.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state=after_state,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _map_user_integrity_error(exc) from exc
    db.refresh(target)
    return school_id, target


def update_teacher_profile(
    db: Session,
    *,
    school_admin: User,
    teacher_id: uuid.UUID,
    payload: UpdateDirectoryContactProfileRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherDirectoryItem:
    """Update a same-school teacher's profile/contact fields and return the updated item."""
    school_id, teacher = _update_contact_user_profile(
        db,
        school_admin=school_admin,
        target_id=teacher_id,
        expected_role=UserRole.TEACHER,
        not_found_code="TEACHER_NOT_FOUND",
        not_found_message="Teacher not found.",
        audit_action="TEACHER_PROFILE_UPDATED",
        payload=payload,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    return _hydrate_teacher_items(db, school_id=school_id, teachers=[teacher])[0]


def update_parent_profile(
    db: Session,
    *,
    school_admin: User,
    parent_id: uuid.UUID,
    payload: UpdateDirectoryContactProfileRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ParentDirectoryItem:
    """Update a same-school parent's profile/contact fields and return the updated item."""
    school_id, parent = _update_contact_user_profile(
        db,
        school_admin=school_admin,
        target_id=parent_id,
        expected_role=UserRole.PARENT,
        not_found_code="PARENT_NOT_FOUND",
        not_found_message="Parent not found.",
        audit_action="PARENT_PROFILE_UPDATED",
        payload=payload,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    return _hydrate_parent_items(db, school_id=school_id, parents=[parent])[0]


def update_student_profile(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    payload: UpdateStudentProfileRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudentDirectoryItem:
    """Update a same-school student's profile under deterministic row locks and audit log."""
    school_id = _require_school_id(school_admin)
    # Lock User before StudentProfile consistently to match onboarding/consent lock ordering.
    student = db.execute(
        select(User)
        .where(
            User.id == student_id,
            User.school_id == school_id,
            User.role == UserRole.STUDENT,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")

    profile = db.execute(
        select(StudentProfile)
        .where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if profile is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found.")

    was_active = student.is_active
    before_state: dict[str, Any] = {
        "full_name": student.full_name,
        "grade_level": profile.grade_level,
        "email": student.email,
        "phone": student.phone,
        "is_active": student.is_active,
        "admission_number": profile.admission_number,
    }

    fields = payload.model_fields_set
    if "full_name" in fields and payload.full_name is not None:
        student.full_name = payload.full_name
    if "grade_level" in fields:
        profile.grade_level = payload.grade_level
    if "email" in fields:
        student.email = payload.email
    if "phone" in fields:
        student.phone = payload.phone
    if "is_active" in fields and payload.is_active is not None:
        student.is_active = payload.is_active

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_user_integrity_error(exc) from exc

    revoked_count: int | None = None
    if was_active and not student.is_active:
        revoked_count = revoke_user_sessions(
            db,
            user=student,
            now=datetime.now(UTC),
            reason="ACCOUNT_DEACTIVATED",
        )

    after_state: dict[str, Any] = {
        "full_name": student.full_name,
        "grade_level": profile.grade_level,
        "email": student.email,
        "phone": student.phone,
        "is_active": student.is_active,
        "admission_number": profile.admission_number,
    }
    if revoked_count is not None:
        after_state["revoked_sessions"] = revoked_count
        after_state["token_version"] = student.token_version

    # Log under entity_type="student_profile" (excluded from SUPER_ADMIN platform audit logs).
    record_audit_log(
        db,
        action="STUDENT_PROFILE_UPDATED",
        entity_type="student_profile",
        entity_id=student.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state=after_state,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _map_user_integrity_error(exc) from exc
    db.refresh(student)
    db.refresh(profile)
    return _hydrate_student_items(db, school_id=school_id, pairs=[(student, profile)])[0]
