"""Onboarding invites, student provisioning, code reissue, and consent-gated activation."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import assert_school_active_for_auth
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    MIN_PRIVILEGED_PASSWORD_LENGTH,
    MIN_STUDENT_PASSWORD_LENGTH,
    generate_opaque_token,
    generate_short_code_token,
    generate_student_card_code,
    hash_password,
    hash_token,
    verify_short_code,
)
from app.models.auth import Invite
from app.models.enums import ConsentType, InviteRole, SchoolStatus, UserRole
from app.models.school import School
from app.models.user import StudentProfile, User
from app.schemas.onboarding import (
    AcceptInviteRequest,
    AcceptInviteResponse,
    ActivateStudentRequest,
    ActivateStudentResponse,
    CreateInviteRequest,
    CreateInviteResponse,
    ProvisionStudentRequest,
    ProvisionStudentResponse,
    ReissueActivationCodeResponse,
    StudentActivateByAdmissionRequest,
    StudentActivateByCardRequest,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.email import EmailAdapter, send_invite_email
from app.services.rate_limit import (
    ACCEPT_INVITE_IP_RULE,
    ACTIVATE_STUDENT_ACCOUNT_RULE,
    ACTIVATE_STUDENT_IP_RULE,
    RateLimiter,
)

logger = logging.getLogger("schoolsync.onboarding")

INVITE_EXPIRE_HOURS = 48
STUDENT_ACTIVATION_EXPIRE_DAYS = 7


def _generate_unique_card_code(db: Session, *, school_code: str) -> str:
    """Allocate a globally unique non-sequential card code with bounded collision retries."""
    for _ in range(5):
        candidate = generate_student_card_code(school_code)
        exists = db.execute(
            select(StudentProfile.id).where(StudentProfile.student_card_code == candidate)
        ).scalar_one_or_none()
        if exists is None:
            return candidate
    raise AppError(500, "CARD_CODE_GENERATION_FAILED", "Could not allocate unique card code.")


def _create_pending_student_record(
    db: Session,
    *,
    school: School,
    full_name: str,
    admission_number: str,
    grade_level: int | None,
    email: str | None,
    phone: str | None,
) -> tuple[User, StudentProfile]:
    """Create an unactivated STUDENT User and StudentProfile with random card code."""
    adm_clean = admission_number.strip()
    adm_lower = adm_clean.lower()

    existing_profile = db.execute(
        select(StudentProfile.id).where(
            StudentProfile.school_id == school.id,
            func.lower(StudentProfile.admission_number) == adm_lower,
        )
    ).scalar_one_or_none()
    existing_username = db.execute(
        select(User.id).where(
            User.school_id == school.id,
            User.username == adm_lower,
        )
    ).scalar_one_or_none()
    if existing_profile is not None or existing_username is not None:
        raise AppError(
            409,
            "ADMISSION_NUMBER_TAKEN",
            "Admission number already exists in this school.",
        )

    card_code = _generate_unique_card_code(db, school_code=school.code)
    student = User(
        school_id=school.id,
        role=UserRole.STUDENT,
        full_name=full_name,
        email=email,
        phone=phone,
        username=adm_lower,
        password_hash=None,
        token_version=1,
        email_verified_at=None,
        is_active=True,
        must_change_password=False,
        activated_at=None,
    )
    db.add(student)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            409,
            "ADMISSION_NUMBER_TAKEN",
            "Admission number already exists in this school.",
        ) from exc

    profile = StudentProfile(
        school_id=school.id,
        user_id=student.id,
        admission_number=adm_clean,
        student_card_code=card_code,
        grade_level=grade_level,
    )
    db.add(profile)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            409,
            "ADMISSION_NUMBER_TAKEN",
            "Admission number or card code already exists.",
        ) from exc

    return student, profile


def create_invite(
    db: Session,
    *,
    school_admin: User,
    payload: CreateInviteRequest,
    app_settings: Settings,
    email_adapter: EmailAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> CreateInviteResponse:
    """Create an onboarding invite for staff, parent, or email-enabled student."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school = db.get(School, school_admin.school_id)
    assert_school_active_for_auth(school)
    if school is None:
        raise RuntimeError("Expected school row after active school check.")

    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=INVITE_EXPIRE_HOURS)
    target_user_id: uuid.UUID | None = None
    card_code: str | None = None

    if payload.role == InviteRole.STUDENT:
        if payload.admission_number is None:
            raise RuntimeError("Student invites require an admission_number.")
        student, profile = _create_pending_student_record(
            db,
            school=school,
            full_name=payload.full_name,
            admission_number=payload.admission_number,
            grade_level=payload.grade_level,
            email=payload.email,
            phone=payload.phone,
        )
        target_user_id = student.id
        card_code = profile.student_card_code
    else:
        target_role = UserRole(payload.role.value)
        dup_email = db.execute(
            select(User.id).where(
                User.school_id == school.id,
                User.role == target_role,
                User.email == payload.email,
            )
        ).scalar_one_or_none()
        if dup_email is not None:
            raise AppError(
                409,
                "USER_ALREADY_EXISTS",
                f"A {target_role.value} account with this email already exists in the school.",
            )
        if payload.phone is not None:
            dup_phone = db.execute(
                select(User.id).where(
                    User.school_id == school.id,
                    User.role == target_role,
                    User.phone == payload.phone,
                )
            ).scalar_one_or_none()
            if dup_phone is not None:
                raise AppError(
                    409,
                    "USER_ALREADY_EXISTS",
                    f"A {target_role.value} account with this phone already exists in the school.",
                )

        prior_open = list(
            db.execute(
                select(Invite)
                .where(
                    Invite.school_id == school.id,
                    Invite.role == payload.role,
                    Invite.email == payload.email,
                    Invite.accepted_at.is_(None),
                    Invite.revoked_at.is_(None),
                )
                .order_by(Invite.created_at.asc(), Invite.id.asc())
                .with_for_update()
            ).scalars()
        )
        for prior in prior_open:
            prior.revoked_at = now

    raw_token, token_digest = generate_opaque_token()
    invite = Invite(
        school_id=school.id,
        target_user_id=target_user_id,
        role=payload.role,
        email=payload.email,
        phone=payload.phone,
        token_hash=token_digest,
        attempt_count=0,
        max_attempts=5,
        invited_by_id=school_admin.id,
        expires_at=expires_at,
    )
    db.add(invite)
    db.flush()

    record_audit_log(
        db,
        action="INVITE_CREATED",
        entity_type="invite",
        entity_id=invite.id,
        school_id=school.id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "role": payload.role.value,
            "target_user_id": str(target_user_id) if target_user_id else None,
            "expires_at": expires_at,
        },
    )
    # Commit DB records before sending email so slow SMTP I/O holds no locks and failed
    # dispatches never roll back persisted invites.
    db.commit()

    email_dispatched = True
    try:
        send_invite_email(
            email_adapter,
            app_settings=app_settings,
            to_email=payload.email,
            school_name=school.name,
            school_code=school.code,
            role=payload.role.value,
            raw_token=raw_token,
        )
    except Exception as exc:
        email_dispatched = False
        logger.error(
            "Invite email dispatch failed for school_id=%s invite_id=%s error_type=%s",
            school.id,
            invite.id,
            type(exc).__name__,
        )

    return CreateInviteResponse(
        invite_id=invite.id,
        school_id=school.id,
        role=payload.role,
        target_user_id=target_user_id,
        student_card_code=card_code,
        expires_at=expires_at,
        email_dispatched=email_dispatched,
    )


def provision_student(
    db: Session,
    *,
    school_admin: User,
    payload: ProvisionStudentRequest,
    app_settings: Settings,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ProvisionStudentResponse:
    """Create a pending student with card code and 8-char HMAC activation code."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school = db.get(School, school_admin.school_id)
    assert_school_active_for_auth(school)
    if school is None:
        raise RuntimeError("Expected school row after active school check.")

    now = datetime.now(UTC)
    expires_at = now + timedelta(days=STUDENT_ACTIVATION_EXPIRE_DAYS)

    student, profile = _create_pending_student_record(
        db,
        school=school,
        full_name=payload.full_name,
        admission_number=payload.admission_number,
        grade_level=payload.grade_level,
        email=payload.email,
        phone=payload.phone,
    )

    display_code, code_digest = generate_short_code_token(
        app_settings=app_settings,
        user_id=student.id,
    )
    invite = Invite(
        school_id=school.id,
        target_user_id=student.id,
        role=InviteRole.STUDENT,
        email=payload.email,
        phone=payload.phone,
        token_hash=code_digest,
        attempt_count=0,
        max_attempts=5,
        invited_by_id=school_admin.id,
        expires_at=expires_at,
    )
    db.add(invite)
    db.flush()

    record_audit_log(
        db,
        action="STUDENT_PROVISIONED",
        entity_type="user",
        entity_id=student.id,
        school_id=school.id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": str(student.id),
            "admission_number": profile.admission_number,
            "student_card_code": profile.student_card_code,
            "activated": False,
        },
    )
    db.commit()

    return ProvisionStudentResponse(
        student_id=student.id,
        school_id=school.id,
        full_name=student.full_name,
        admission_number=profile.admission_number,
        student_card_code=profile.student_card_code,
        grade_level=profile.grade_level,
        activated=False,
        activation_code=display_code,
        activation_expires_at=expires_at,
    )


def reissue_student_activation_code(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    app_settings: Settings,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ReissueActivationCodeResponse:
    """Revoke open activation codes for an unactivated student and issue a fresh code."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id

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

    if student.activated_at is not None:
        raise AppError(
            409,
            "STUDENT_ALREADY_ACTIVATED",
            "Student account is already activated.",
        )

    now = datetime.now(UTC)
    expires_at = now + timedelta(days=STUDENT_ACTIVATION_EXPIRE_DAYS)

    open_invites = list(
        db.execute(
            select(Invite)
            .where(
                Invite.school_id == school_id,
                Invite.target_user_id == student.id,
                Invite.role == InviteRole.STUDENT,
                Invite.accepted_at.is_(None),
                Invite.revoked_at.is_(None),
            )
            .order_by(Invite.created_at.asc(), Invite.id.asc())
            .with_for_update()
        ).scalars()
    )
    for prior in open_invites:
        prior.revoked_at = now

    display_code, code_digest = generate_short_code_token(
        app_settings=app_settings,
        user_id=student.id,
    )
    new_invite = Invite(
        school_id=school_id,
        target_user_id=student.id,
        role=InviteRole.STUDENT,
        email=student.email,
        phone=student.phone,
        token_hash=code_digest,
        attempt_count=0,
        max_attempts=5,
        invited_by_id=school_admin.id,
        expires_at=expires_at,
    )
    db.add(new_invite)
    db.flush()

    record_audit_log(
        db,
        action="STUDENT_ACTIVATION_CODE_REISSUED",
        entity_type="user",
        entity_id=student.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": str(student.id),
            "invite_id": str(new_invite.id),
            "revoked_previous_codes": len(open_invites),
            "expires_at": expires_at,
        },
    )
    db.commit()

    return ReissueActivationCodeResponse(
        student_id=student.id,
        activation_code=display_code,
        activation_expires_at=expires_at,
        revoked_previous_codes=len(open_invites),
    )


def _record_activation_failure(
    rate_limiter: RateLimiter,
    *,
    acct_rl_key: str,
    ip_key: str,
) -> None:
    """Increment both per-student and per-IP failed activation buckets."""
    rate_limiter.record_failure(rule=ACTIVATE_STUDENT_ACCOUNT_RULE, raw_key=acct_rl_key)
    rate_limiter.record_failure(rule=ACTIVATE_STUDENT_IP_RULE, raw_key=ip_key)


def accept_invite(
    db: Session,
    *,
    payload: AcceptInviteRequest,
    rate_limiter: RateLimiter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AcceptInviteResponse:
    """Redeem an emailed invite token (checking consent after token proof for students)."""
    # Fallback rate-limit bucket key when client IP is unavailable; not a network socket bind.
    ip_key = client_ip or "0.0.0.0"  # noqa: S104
    rate_limiter.check_not_locked(rule=ACCEPT_INVITE_IP_RULE, raw_key=ip_key)

    token_digest = hash_token(payload.token)
    ref = db.execute(
        select(Invite.id, Invite.school_id, Invite.target_user_id).where(
            Invite.token_hash == token_digest
        )
    ).one_or_none()
    if ref is None:
        rate_limiter.record_failure(rule=ACCEPT_INVITE_IP_RULE, raw_key=ip_key)
        raise AppError(400, "INVALID_INVITE_TOKEN", "Invalid invitation token.")

    invite_id: uuid.UUID = ref[0]
    school_id: uuid.UUID = ref[1]
    target_user_id: uuid.UUID | None = ref[2]

    # Global lock hierarchy: School -> User -> Invite
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one()
    target_user: User | None = None
    if target_user_id is not None:
        target_user = db.execute(
            select(User).where(User.id == target_user_id).with_for_update()
        ).scalar_one()
    invite = db.execute(
        select(Invite).where(Invite.id == invite_id).with_for_update()
    ).scalar_one()

    assert_school_active_for_auth(school)
    now = datetime.now(UTC)

    if invite.attempt_count >= invite.max_attempts:
        raise AppError(403, "INVITE_LOCKED", "Invitation is locked after maximum attempts.")
    if invite.accepted_at is not None:
        raise AppError(400, "INVITE_ALREADY_USED", "Invitation has already been accepted.")
    if invite.revoked_at is not None:
        raise AppError(400, "INVITE_REVOKED", "Invitation has been revoked.")
    if invite.expires_at <= now:
        raise AppError(410, "INVITE_EXPIRED", "Invitation token has expired.")

    if invite.role == InviteRole.STUDENT:
        if target_user is None:
            raise RuntimeError("Student invite must reference a target student user.")
        if target_user.activated_at is not None:
            raise AppError(
                409,
                "STUDENT_ALREADY_ACTIVATED",
                "Student account is already activated.",
            )
        if len(payload.new_password) < MIN_STUDENT_PASSWORD_LENGTH:
            raise AppError(
                422,
                "PASSWORD_TOO_SHORT",
                f"Password must be at least {MIN_STUDENT_PASSWORD_LENGTH} characters long.",
            )
        # Enforce DATA_PROCESSING consent only after valid invite token proof so unauthenticated
        # callers cannot probe a student's consent status before redemption.
        assert_student_consent(
            db,
            school_id=school.id,
            student_id=target_user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )
        target_user.password_hash = hash_password(
            payload.new_password,
            min_length=MIN_STUDENT_PASSWORD_LENGTH,
        )
        if payload.full_name is not None:
            target_user.full_name = payload.full_name
        target_user.activated_at = now
        target_user.email_verified_at = now if target_user.email else None
        target_user.is_active = True
        target_user.must_change_password = False
        target_user.token_version += 1
        user = target_user
    else:
        if len(payload.new_password) < MIN_PRIVILEGED_PASSWORD_LENGTH:
            raise AppError(
                422,
                "PASSWORD_TOO_SHORT",
                f"Password must be at least {MIN_PRIVILEGED_PASSWORD_LENGTH} characters long.",
            )
        if not payload.full_name:
            raise AppError(
                422,
                "FULL_NAME_REQUIRED",
                "full_name is required to accept a staff or parent invitation.",
            )
        user_role = UserRole(invite.role.value)
        user = User(
            school_id=school.id,
            role=user_role,
            full_name=payload.full_name,
            email=invite.email,
            phone=invite.phone,
            password_hash=hash_password(
                payload.new_password,
                min_length=MIN_PRIVILEGED_PASSWORD_LENGTH,
            ),
            token_version=1,
            email_verified_at=now if invite.email else None,
            is_active=True,
            must_change_password=False,
            activated_at=now,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppError(
                409,
                "USER_ALREADY_EXISTS",
                "An account with this contact already exists for this school role.",
            ) from exc
        invite.target_user_id = user.id

    invite.accepted_at = now
    record_audit_log(
        db,
        action="INVITE_ACCEPTED",
        entity_type="invite",
        entity_id=invite.id,
        school_id=school.id,
        actor_user_id=user.id,
        actor_role=user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "invite_id": str(invite.id),
            "user_id": str(user.id),
            "role": user.role.value,
        },
    )
    db.commit()

    return AcceptInviteResponse(
        accepted=True,
        user_id=user.id,
        school_id=school.id,
        role=user.role,
        activated=True,
    )


def _find_student_for_activation(
    db: Session,
    payload: ActivateStudentRequest,
) -> tuple[uuid.UUID | None, uuid.UUID | None, uuid.UUID | None, str]:
    """Resolve (school_id, user_id, profile_id, rate_limit_key) without locking first."""
    if isinstance(payload, StudentActivateByAdmissionRequest):
        adm_lower = payload.admission_number.lower()
        rl_key = f"activate:{payload.school_code}:{adm_lower}"
        row = db.execute(
            select(School.id, User.id, StudentProfile.id)
            .join(User, User.school_id == School.id)
            .join(
                StudentProfile,
                (StudentProfile.school_id == User.school_id)
                & (StudentProfile.user_id == User.id),
            )
            .where(
                School.code == payload.school_code,
                School.status != SchoolStatus.REJECTED,
                User.role == UserRole.STUDENT,
                func.lower(StudentProfile.admission_number) == adm_lower,
            )
        ).one_or_none()
        if row is None:
            return None, None, None, rl_key
        return row[0], row[1], row[2], rl_key

    if not isinstance(payload, StudentActivateByCardRequest):
        raise TypeError("Expected StudentActivateByCardRequest for card-based student lookup.")
    rl_key = f"activate:card:{payload.student_card_code}"
    row = db.execute(
        select(School.id, User.id, StudentProfile.id)
        .join(User, User.school_id == School.id)
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id)
            & (StudentProfile.user_id == User.id),
        )
        .where(
            User.role == UserRole.STUDENT,
            func.upper(StudentProfile.student_card_code) == payload.student_card_code,
        )
    ).one_or_none()
    if row is None:
        return None, None, None, rl_key
    return row[0], row[1], row[2], rl_key


def activate_student_with_code(
    db: Session,
    *,
    payload: ActivateStudentRequest,
    app_settings: Settings,
    rate_limiter: RateLimiter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ActivateStudentResponse:
    """Activate a pending student by verifying short HMAC code BEFORE checking consent."""
    # Fallback rate-limit bucket key when client IP is unavailable; not a network socket bind.
    ip_key = client_ip or "0.0.0.0"  # noqa: S104
    rate_limiter.check_not_locked(rule=ACTIVATE_STUDENT_IP_RULE, raw_key=ip_key)

    school_id, student_id, profile_id, acct_rl_key = _find_student_for_activation(db, payload)
    rate_limiter.check_not_locked(rule=ACTIVATE_STUDENT_ACCOUNT_RULE, raw_key=acct_rl_key)

    if school_id is None or student_id is None or profile_id is None:
        _record_activation_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_ACTIVATION_CODE", "Invalid activation details or code.")

    # Global lock hierarchy (School -> User -> Invite) prevents deadlocks under concurrency.
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one()
    assert_school_active_for_auth(school)

    student = db.execute(
        select(User).where(User.id == student_id).with_for_update()
    ).scalar_one()
    profile = db.get(StudentProfile, profile_id)
    if profile is None:
        raise RuntimeError("Expected student profile row for looked-up student.")

    unaccepted_invites = list(
        db.execute(
            select(Invite)
            .where(
                Invite.school_id == school.id,
                Invite.target_user_id == student.id,
                Invite.role == InviteRole.STUDENT,
                Invite.accepted_at.is_(None),
            )
            .order_by(Invite.created_at.desc(), Invite.id.desc())
            .with_for_update()
        ).scalars()
    )

    if student.activated_at is not None:
        raise AppError(
            409,
            "STUDENT_ALREADY_ACTIVATED",
            "Student account is already activated.",
        )

    open_invite = next((inv for inv in unaccepted_invites if inv.revoked_at is None), None)
    latest_invite = unaccepted_invites[0] if unaccepted_invites else None

    if latest_invite is None:
        _record_activation_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_ACTIVATION_CODE", "Invalid activation details or code.")

    if open_invite is None:
        if latest_invite.attempt_count >= latest_invite.max_attempts:
            raise AppError(
                403,
                "CODE_LOCKED_MAX_ATTEMPTS",
                "Activation code is locked after maximum failed attempts.",
            )
        _record_activation_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_ACTIVATION_CODE", "Invalid activation details or code.")

    now = datetime.now(UTC)
    if open_invite.attempt_count >= open_invite.max_attempts:
        open_invite.revoked_at = now
        db.commit()
        raise AppError(
            403,
            "CODE_LOCKED_MAX_ATTEMPTS",
            "Activation code is locked after maximum failed attempts.",
        )

    if open_invite.expires_at <= now:
        raise AppError(
            410,
            "ACTIVATION_CODE_EXPIRED",
            "Activation code has expired; ask your school admin to reissue one.",
        )

    # Verify HMAC-hashed code BEFORE checking parental consent so guessers cannot probe consent.
    secret = app_settings.validate_code_hash_secret()
    is_valid_code = verify_short_code(
        secret=secret,
        user_id=student.id,
        raw_code=payload.activation_code,
        expected_digest=open_invite.token_hash,
    )
    if not is_valid_code:
        open_invite.attempt_count += 1
        if open_invite.attempt_count >= open_invite.max_attempts:
            open_invite.revoked_at = now
            record_audit_log(
                db,
                action="STUDENT_ACTIVATION_CODE_LOCKED",
                entity_type="invite",
                entity_id=open_invite.id,
                school_id=school.id,
                actor_user_id=student.id,
                actor_role=UserRole.STUDENT,
                request_id=request_id,
                ip_address=client_ip,
                user_agent=user_agent,
                after_state={"attempt_count": open_invite.attempt_count},
            )
            db.commit()
            _record_activation_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
            raise AppError(
                403,
                "CODE_LOCKED_MAX_ATTEMPTS",
                "Activation code is locked after maximum failed attempts.",
            )
        db.commit()
        _record_activation_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_ACTIVATION_CODE", "Invalid activation details or code.")

    # Code matched cleanly. Now enforce DATA_PROCESSING consent without consuming the code on fail.
    assert_student_consent(
        db,
        school_id=school.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    if len(payload.new_password) < MIN_STUDENT_PASSWORD_LENGTH:
        raise AppError(
            422,
            "PASSWORD_TOO_SHORT",
            f"Password must be at least {MIN_STUDENT_PASSWORD_LENGTH} characters long.",
        )

    student.password_hash = hash_password(
        payload.new_password,
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
    )
    student.activated_at = now
    student.is_active = True
    student.must_change_password = False
    student.token_version += 1
    open_invite.accepted_at = now

    open_others = list(
        db.execute(
            select(Invite)
            .where(
                Invite.school_id == school.id,
                Invite.target_user_id == student.id,
                Invite.id != open_invite.id,
                Invite.accepted_at.is_(None),
                Invite.revoked_at.is_(None),
            )
            .with_for_update()
        ).scalars()
    )
    for other in open_others:
        other.revoked_at = now

    record_audit_log(
        db,
        action="STUDENT_ACTIVATED",
        entity_type="user",
        entity_id=student.id,
        school_id=school.id,
        actor_user_id=student.id,
        actor_role=UserRole.STUDENT,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": str(student.id),
            "invite_id": str(open_invite.id),
            "admission_number": profile.admission_number,
        },
    )
    db.commit()
    rate_limiter.reset(rule=ACTIVATE_STUDENT_ACCOUNT_RULE, raw_key=acct_rl_key)

    return ActivateStudentResponse(
        activated=True,
        student_id=student.id,
        school_id=school.id,
        school_code=school.code,
        admission_number=profile.admission_number,
        student_card_code=profile.student_card_code,
    )
