"""Real PostgreSQL schema integrity, tenant isolation, and append-only security tests.

All runtime assertions execute connected as the non-owner ``schoolsync_app`` database
role against the dedicated test database (never SQLite and never development DB).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, text, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    ClientPlatform,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    EmailVerificationToken,
    Invite,
    InviteRole,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    PasswordResetChannel,
    PasswordResetToken,
    RefreshToken,
    RelationshipType,
    School,
    SchoolStatus,
    StudentProfile,
    User,
    UserRole,
)
from app.services.audit import REDACTED_VALUE, record_audit_log, redact_audit_state


def _uid_tag() -> str:
    """Return a short unique uppercase tag so test identifiers never collide."""
    return uuid.uuid4().hex[:8].upper()


def _sha_hex() -> str:
    """Return a 64-char hex digest fixture string matching CHAR(64) token hashes."""
    return uuid.uuid4().hex + uuid.uuid4().hex


def _create_school(session: Session, *, status: SchoolStatus = SchoolStatus.APPROVED) -> School:
    tag = _uid_tag()
    school = School(
        name=f"School {tag}",
        code=f"SCH_{tag}",
        city="Jaipur",
        state="Rajasthan",
        status=status,
    )
    session.add(school)
    session.flush()
    return school


def _create_user(
    session: Session,
    *,
    school_id: uuid.UUID | None,
    role: UserRole,
    email: str | None = None,
    phone: str | None = None,
    username: str | None = None,
) -> User:
    user = User(
        school_id=school_id,
        role=role,
        full_name=f"{role.value} {_uid_tag()}",
        email=email,
        phone=phone,
        username=username,
    )
    session.add(user)
    session.flush()
    return user


def test_cross_school_composite_foreign_keys_rejected(db_session: Session) -> None:
    """PostgreSQL must reject every cross-tenant reference at the storage layer."""
    school_a = _create_school(db_session)
    school_b = _create_school(db_session)
    tag = _uid_tag().lower()

    admin_a = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.SCHOOL_ADMIN,
        email=f"admin_{tag}@a.test",
    )
    parent_a = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.PARENT,
        email=f"parent_{tag}@a.test",
    )
    student_a = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        username=f"adm_a_{tag}",
    )

    admin_b = _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.SCHOOL_ADMIN,
        email=f"admin_{tag}@b.test",
    )
    parent_b = _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.PARENT,
        email=f"parent_{tag}@b.test",
    )
    student_b = _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.STUDENT,
        username=f"adm_b_{tag}",
    )

    # 1. StudentProfile cross-school user_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentProfile(
                    school_id=school_a.id,
                    user_id=student_b.id,
                    admission_number=f"ADM-{tag}",
                    student_card_code=f"CARD-{tag}-1",
                )
            )
            db_session.flush()

    # 2. ParentStudent cross-school parent_id, student_id, or verified_by_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_b.id,
                    student_id=student_a.id,
                    relationship_type=RelationshipType.MOTHER,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_b.id,
                    relationship_type=RelationshipType.MOTHER,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_a.id,
                    relationship_type=RelationshipType.GUARDIAN,
                    verified_by_id=admin_b.id,
                )
            )
            db_session.flush()

    # Valid same-school link so we can test ParentConsent composite FKs
    link = ParentStudent(
        school_id=school_a.id,
        parent_id=parent_a.id,
        student_id=student_a.id,
        relationship_type=RelationshipType.FATHER,
        status=LinkStatus.ACTIVE,
        verified_by_id=admin_a.id,
    )
    db_session.add(link)
    db_session.flush()

    # 3. ParentConsent cross-school recorder or mismatched school_id on link
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentConsent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_a.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1.0",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
                    recorded_by_id=admin_b.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentConsent(
                    school_id=school_b.id,
                    parent_id=parent_a.id,
                    student_id=student_a.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1.0",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
                    recorded_by_id=admin_b.id,
                )
            )
            db_session.flush()

    expires = datetime.now(UTC) + timedelta(hours=24)

    # 4. EmailVerificationToken cross-school user_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                EmailVerificationToken(
                    school_id=school_a.id,
                    user_id=admin_b.id,
                    token_hash=_sha_hex(),
                    expires_at=expires,
                )
            )
            db_session.flush()

    # 5. Invite cross-school inviter or cross-school target_user_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Invite(
                    school_id=school_a.id,
                    role=InviteRole.TEACHER,
                    email=f"t_{tag}@a.test",
                    token_hash=_sha_hex(),
                    invited_by_id=admin_b.id,
                    expires_at=expires,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Invite(
                    school_id=school_a.id,
                    target_user_id=student_b.id,
                    role=InviteRole.STUDENT,
                    token_hash=_sha_hex(),
                    invited_by_id=admin_a.id,
                    expires_at=expires,
                )
            )
            db_session.flush()

    # 6. RefreshToken cross-school user_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                RefreshToken(
                    school_id=school_a.id,
                    user_id=student_b.id,
                    family_id=uuid.uuid4(),
                    token_hash=_sha_hex(),
                    client_platform=ClientPlatform.WEB,
                    expires_at=expires,
                )
            )
            db_session.flush()

    # 7. PasswordResetToken cross-school user_id or issued_by_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PasswordResetToken(
                    school_id=school_a.id,
                    user_id=student_b.id,
                    token_hash=_sha_hex(),
                    delivery_channel=PasswordResetChannel.EMAIL,
                    expires_at=expires,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PasswordResetToken(
                    school_id=school_a.id,
                    user_id=student_a.id,
                    token_hash=_sha_hex(),
                    delivery_channel=PasswordResetChannel.ADMIN_ASSISTED,
                    issued_by_id=admin_b.id,
                    expires_at=expires,
                )
            )
            db_session.flush()


def test_partial_unique_indexes_for_roles_schools_and_students(db_session: Session) -> None:
    """Verify (school_id, role, email/phone) uniqueness and student exemption."""
    school_a = _create_school(db_session)
    school_b = _create_school(db_session)
    tag = _uid_tag().lower()
    shared_email = f"person_{tag}@example.org"
    shared_phone = f"+9199{tag[:8].ljust(8, '0')}"

    # Same person holds TEACHER in School A, TEACHER in School B, and PARENT in School A.
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.TEACHER,
        email=shared_email,
        phone=shared_phone,
    )
    _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.TEACHER,
        email=shared_email,
        phone=shared_phone,
    )
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.PARENT,
        email=shared_email,
        phone=shared_phone,
    )

    # Duplicate email within the SAME (school_id, role) must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=school_a.id,
                role=UserRole.TEACHER,
                email=shared_email,
            )

    # Duplicate phone within the SAME (school_id, role) must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=school_a.id,
                role=UserRole.PARENT,
                phone=shared_phone,
            )

    # Student accounts allow NULL email/phone and shared family email/phone.
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        username=f"adm1_{tag}",
    )
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        username=f"adm2_{tag}",
    )
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        email=f"family_{tag}@example.org",
        phone=shared_phone,
        username=f"adm3_{tag}",
    )
    _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        email=f"family_{tag}@example.org",
        phone=shared_phone,
        username=f"adm4_{tag}",
    )

    # Duplicate username within the same school must fail, while across schools succeeds.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=school_a.id,
                role=UserRole.STUDENT,
                username=f"adm1_{tag}",
            )
    _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.STUDENT,
        username=f"adm1_{tag}",
    )

    # Check constraints on SUPER_ADMIN vs tenant users.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=school_a.id,
                role=UserRole.SUPER_ADMIN,
                email=f"sa_bad_{tag}@platform.test",
            )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=None,
                role=UserRole.TEACHER,
                email=f"teacher_no_school_{tag}@platform.test",
            )

    # SUPER_ADMIN requires email and enforces global uniqueness across email and phone.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=None,
                role=UserRole.SUPER_ADMIN,
                email=None,
                phone=f"+9198{tag[:8].ljust(8, '1')}",
            )

    sa_email = f"super_{tag}@platform.test"
    sa_phone = f"+9197{tag[:8].ljust(8, '2')}"
    _create_user(
        db_session,
        school_id=None,
        role=UserRole.SUPER_ADMIN,
        email=sa_email,
        phone=sa_phone,
    )
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=None,
                role=UserRole.SUPER_ADMIN,
                email=sa_email,
            )
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=None,
                role=UserRole.SUPER_ADMIN,
                email=f"super_other_{tag}@platform.test",
                phone=sa_phone,
            )

    # User must have at least one login identifier (email, phone, or username).
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=school_a.id,
                role=UserRole.STUDENT,
                email=None,
                phone=None,
                username=None,
            )


def test_student_profile_and_parent_student_constraints(db_session: Session) -> None:
    """Enforce global student card uniqueness, admission scoping, and parent-student checks."""
    school_a = _create_school(db_session)
    school_b = _create_school(db_session)
    tag = _uid_tag().lower()

    parent_a = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.PARENT,
        email=f"p_con_{tag}@a.test",
    )
    student_a1 = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        username=f"stu_a1_{tag}",
    )
    student_a2 = _create_user(
        db_session,
        school_id=school_a.id,
        role=UserRole.STUDENT,
        username=f"stu_a2_{tag}",
    )
    student_b1 = _create_user(
        db_session,
        school_id=school_b.id,
        role=UserRole.STUDENT,
        username=f"stu_b1_{tag}",
    )

    shared_adm = f"ADM-{tag}"
    global_card = f"SCHA-{tag}01"
    db_session.add(
        StudentProfile(
            school_id=school_a.id,
            user_id=student_a1.id,
            admission_number=shared_adm,
            student_card_code=global_card,
        )
    )
    db_session.flush()

    # Same admission_number is allowed in School B with its own global card code.
    db_session.add(
        StudentProfile(
            school_id=school_b.id,
            user_id=student_b1.id,
            admission_number=shared_adm,
            student_card_code=f"SCHB-{tag}01",
        )
    )
    db_session.flush()

    # Duplicate student_card_code across DIFFERENT schools must fail (global card code).
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentProfile(
                    school_id=school_b.id,
                    user_id=student_b1.id,
                    admission_number=f"ADM-OTHER-{tag}",
                    student_card_code=global_card,
                )
            )
            db_session.flush()

    # Duplicate admission_number inside the same school must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentProfile(
                    school_id=school_a.id,
                    user_id=student_a2.id,
                    admission_number=shared_adm,
                    student_card_code=f"SCHA-{tag}02",
                )
            )
            db_session.flush()

    # Duplicate StudentProfile for the same user_id must fail (1:1).
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentProfile(
                    school_id=school_a.id,
                    user_id=student_a1.id,
                    admission_number=f"ADM-DUPU-{tag}",
                    student_card_code=f"SCHA-{tag}03",
                )
            )
            db_session.flush()

    # Parent cannot link to self (ck_parent_not_same_user).
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=student_a1.id,
                    student_id=student_a1.id,
                    relationship_type=RelationshipType.GUARDIAN,
                )
            )
            db_session.flush()

    # Duplicate ParentStudent link in same school must fail.
    db_session.add(
        ParentStudent(
            school_id=school_a.id,
            parent_id=parent_a.id,
            student_id=student_a1.id,
            relationship_type=RelationshipType.MOTHER,
        )
    )
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_a1.id,
                    relationship_type=RelationshipType.FATHER,
                )
            )
            db_session.flush()


def test_school_code_reusable_only_when_rejected(db_session: Session) -> None:
    """School code must stay unique across all non-rejected statuses and be freed once REJECTED."""
    code = f"REUSE_{_uid_tag()}"
    first = School(
        name="First Attempt",
        code=code,
        status=SchoolStatus.PENDING_APPROVAL,
    )
    db_session.add(first)
    db_session.flush()

    for active_status in (
        SchoolStatus.PENDING_APPROVAL,
        SchoolStatus.APPROVED,
        SchoolStatus.SUSPENDED,
    ):
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.add(
                    School(
                        name=f"Duplicate {active_status.value}",
                        code=code,
                        status=active_status,
                    )
                )
                db_session.flush()

    first.status = SchoolStatus.REJECTED
    first.rejection_reason = "Unverified after 24h"
    db_session.flush()

    second = School(
        name="Second Valid Attempt",
        code=code,
        status=SchoolStatus.PENDING_APPROVAL,
    )
    db_session.add(second)
    db_session.flush()
    assert second.id != first.id


def test_runtime_role_cannot_mutate_or_bypass_append_only_ledgers(
    db_session: Session,
    pg_app_engine: Engine,
) -> None:
    """Verify non-owner privileges and catalog triggers protect audit_logs and parent_consents."""
    school = _create_school(db_session)
    tag = _uid_tag().lower()
    admin = _create_user(
        db_session,
        school_id=school.id,
        role=UserRole.SCHOOL_ADMIN,
        email=f"admin_{tag}@ledger.test",
    )
    parent = _create_user(
        db_session,
        school_id=school.id,
        role=UserRole.PARENT,
        email=f"parent_{tag}@ledger.test",
    )
    student = _create_user(
        db_session,
        school_id=school.id,
        role=UserRole.STUDENT,
        username=f"stu_{tag}",
    )
    link = ParentStudent(
        school_id=school.id,
        parent_id=parent.id,
        student_id=student.id,
        relationship_type=RelationshipType.MOTHER,
        verified_by_id=admin.id,
    )
    db_session.add(link)
    db_session.flush()

    consent = ParentConsent(
        school_id=school.id,
        parent_id=parent.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
        consent_version="v1.0",
        status=ConsentStatus.GRANTED,
        captured_via=ConsentCaptureChannel.WEB_PORTAL,
        recorded_by_id=parent.id,
    )
    audit = record_audit_log(
        db_session,
        action="CONSENT_RECORDED",
        entity_type="parent_consent",
        entity_id=consent.id,
        school_id=school.id,
        actor_user_id=parent.id,
        actor_role=UserRole.PARENT,
    )
    db_session.add(consent)
    db_session.flush()

    # Append-only consent ledger allows inserting a subsequent REVOKED decision row.
    revocation = ParentConsent(
        school_id=school.id,
        parent_id=parent.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
        consent_version="v1.0",
        status=ConsentStatus.REVOKED,
        captured_via=ConsentCaptureChannel.WEB_PORTAL,
        recorded_by_id=parent.id,
    )
    db_session.add(revocation)
    db_session.flush()

    # Non-owner schoolsync_app cannot UPDATE, DELETE, TRUNCATE, DROP, CREATE, or read alembic.
    for stmt in (
        update(AuditLog).where(AuditLog.id == audit.id).values(action="TAMPERED"),
        delete(AuditLog).where(AuditLog.id == audit.id),
        text("TRUNCATE TABLE public.audit_logs"),
        text("ALTER TABLE public.audit_logs DISABLE TRIGGER ALL"),
        text("DROP TRIGGER trg_audit_logs_prevent_row_mutation ON public.audit_logs"),
        text("DROP TABLE public.audit_logs"),
        update(ParentConsent)
        .where(ParentConsent.id == consent.id)
        .values(status=ConsentStatus.REVOKED),
        delete(ParentConsent).where(ParentConsent.id == consent.id),
        text("TRUNCATE TABLE public.parent_consents"),
        text("ALTER TABLE public.parent_consents DISABLE TRIGGER ALL"),
        text("DROP TRIGGER trg_parent_consents_prevent_row_mutation ON public.parent_consents"),
        text("DROP TABLE public.parent_consents"),
        text("SELECT version_num FROM public.alembic_version"),
        text("CREATE TABLE public.rogue_runtime_table (id integer)"),
        text("CREATE ROLE rogue_runtime_role"),
    ):
        with pytest.raises(ProgrammingError):
            with db_session.begin_nested():
                db_session.execute(stmt)

    # CREATE DATABASE must be tested in autocommit mode so PG evaluates role privileges.
    with pg_app_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as auto_conn:
        with pytest.raises(ProgrammingError):
            auto_conn.execute(text("CREATE DATABASE rogue_runtime_db"))

    # Confirm least-privilege role flags and zero ownership for schoolsync_app in catalog.
    role_attrs = db_session.execute(
        text(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls "
            "FROM pg_roles WHERE rolname = 'schoolsync_app'"
        )
    ).one()
    assert role_attrs == (False, False, False, False)

    owned_dbs = db_session.execute(
        text(
            "SELECT datname FROM pg_database "
            "WHERE pg_get_userbyid(datdba) = 'schoolsync_app'"
        )
    ).all()
    assert owned_dbs == []

    owned_schemas = db_session.execute(
        text(
            "SELECT nspname FROM pg_namespace "
            "WHERE pg_get_userbyid(nspowner) = 'schoolsync_app'"
        )
    ).all()
    assert owned_schemas == []

    owned_relations = db_session.execute(
        text(
            "SELECT c.relname FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND pg_get_userbyid(c.relowner) = 'schoolsync_app'"
        )
    ).all()
    assert owned_relations == []

    # Confirm non-ownership and enabled triggers in PostgreSQL catalog.
    owners = db_session.execute(
        text(
            "SELECT tablename, tableowner FROM pg_tables "
            "WHERE schemaname = 'public' AND tablename IN ('audit_logs', 'parent_consents')"
        )
    ).all()
    assert len(owners) == 2
    for table_name, table_owner in owners:
        assert table_owner != "schoolsync_app", f"{table_name} must not be owned by runtime role."

    triggers = db_session.execute(
        text(
            "SELECT c.relname, t.tgname, t.tgenabled "
            "FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE NOT t.tgisinternal AND c.relname IN ('audit_logs', 'parent_consents')"
        )
    ).all()
    trigger_map = {(rel, name): enabled for rel, name, enabled in triggers}
    assert trigger_map[("audit_logs", "trg_audit_logs_prevent_row_mutation")] == "O"
    assert trigger_map[("audit_logs", "trg_audit_logs_prevent_truncate")] == "O"
    assert trigger_map[("parent_consents", "trg_parent_consents_prevent_row_mutation")] == "O"
    assert trigger_map[("parent_consents", "trg_parent_consents_prevent_truncate")] == "O"


def test_owner_append_only_triggers_block_mutations(pg_migrator_engine: Engine) -> None:
    """Confirm DB triggers block UPDATE, DELETE, and TRUNCATE even for the table owner."""
    tag = _uid_tag().lower()
    with pg_migrator_engine.connect() as owner_conn:
        outer_tx = owner_conn.begin()
        try:
            owner_session = Session(bind=owner_conn, join_transaction_mode="create_savepoint")
            owner_school = _create_school(owner_session)
            owner_parent = _create_user(
                owner_session,
                school_id=owner_school.id,
                role=UserRole.PARENT,
                email=f"own_p_{tag}@ledger.test",
            )
            owner_student = _create_user(
                owner_session,
                school_id=owner_school.id,
                role=UserRole.STUDENT,
                username=f"own_s_{tag}",
            )
            owner_session.add(
                ParentStudent(
                    school_id=owner_school.id,
                    parent_id=owner_parent.id,
                    student_id=owner_student.id,
                    relationship_type=RelationshipType.FATHER,
                )
            )
            owner_session.flush()
            owner_consent = ParentConsent(
                school_id=owner_school.id,
                parent_id=owner_parent.id,
                student_id=owner_student.id,
                consent_type=ConsentType.DATA_PROCESSING,
                consent_version="v1.0",
                status=ConsentStatus.GRANTED,
                captured_via=ConsentCaptureChannel.MOBILE_APP,
                recorded_by_id=owner_parent.id,
            )
            owner_session.add(owner_consent)
            owner_audit = record_audit_log(
                owner_session,
                action="TRIGGER_TEST",
                entity_type="school",
                entity_id=owner_school.id,
                school_id=owner_school.id,
            )
            owner_session.flush()

            for stmt in (
                update(AuditLog).where(AuditLog.id == owner_audit.id).values(action="BYPASS"),
                delete(AuditLog).where(AuditLog.id == owner_audit.id),
                text("TRUNCATE TABLE public.audit_logs"),
                update(ParentConsent)
                .where(ParentConsent.id == owner_consent.id)
                .values(status=ConsentStatus.REVOKED),
                delete(ParentConsent).where(ParentConsent.id == owner_consent.id),
                text("TRUNCATE TABLE public.parent_consents"),
            ):
                with pytest.raises(DBAPIError, match="append-only"):
                    with owner_session.begin_nested():
                        owner_session.execute(stmt)
        finally:
            owner_session.close()
            outer_tx.rollback()


def test_audit_helper_redacts_secrets_and_shares_caller_transaction(
    db_session: Session,
    pg_app_engine: Engine,
) -> None:
    """Audit helper must redact secrets, preserve safe metadata, and follow caller rollback."""
    sanitized = redact_audit_state(
        {
            "school_code": "SUNRISE",
            "token_version": 2,
            "student_card_code": "SUNRISE-7F4K9P2M",
            "password": "plain-password",
            "password_hash": "argon2-secret",
            "refresh_token": "tok-123",
            "nested": {
                "activation_code": "ABCD-EFGH",
                "status_code": 200,
                "jwt_secret": "s3cr3t",
            },
        }
    )
    assert sanitized == {
        "school_code": "SUNRISE",
        "token_version": 2,
        "student_card_code": "SUNRISE-7F4K9P2M",
        "password": REDACTED_VALUE,
        "password_hash": REDACTED_VALUE,
        "refresh_token": REDACTED_VALUE,
        "nested": {
            "activation_code": REDACTED_VALUE,
            "status_code": 200,
            "jwt_secret": REDACTED_VALUE,
        },
    }

    school = _create_school(db_session)
    audit = record_audit_log(
        db_session,
        action="SCHOOL_APPROVED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_role=UserRole.SUPER_ADMIN,
        before_state={"status": SchoolStatus.PENDING_APPROVAL, "password": "secret"},
        after_state={"status": SchoolStatus.APPROVED, "token_version": 1},
    )
    stored = db_session.execute(select(AuditLog).where(AuditLog.id == audit.id)).scalar_one()
    assert stored.before_state == {"status": "PENDING_APPROVAL", "password": REDACTED_VALUE}
    assert stored.after_state == {"status": "APPROVED", "token_version": 1}

    # Verify rollback inside a real session cancels both entity and audit row persistence.
    rolled_back_action = f"ROLLBACK_CHECK_{_uid_tag()}"
    with Session(pg_app_engine) as real_session:
        with pytest.raises(RuntimeError):
            with real_session.begin():
                ephemeral = _create_school(real_session)
                record_audit_log(
                    real_session,
                    action=rolled_back_action,
                    entity_type="school",
                    entity_id=ephemeral.id,
                    school_id=ephemeral.id,
                )
                raise RuntimeError("Simulated mid-transaction failure")

    with Session(pg_app_engine) as verify_session:
        found = verify_session.execute(
            select(AuditLog).where(AuditLog.action == rolled_back_action)
        ).scalar_one_or_none()
        assert found is None


def test_super_admin_tokens_and_platform_audit_allowed(db_session: Session) -> None:
    """Verify SUPER_ADMIN tokens (NULL school_id) and cross-target platform audit rows succeed."""
    tag = _uid_tag().lower()
    super_admin = _create_user(
        db_session,
        school_id=None,
        role=UserRole.SUPER_ADMIN,
        email=f"platform_{tag}@schoolsync.test",
    )
    target_school = _create_school(db_session, status=SchoolStatus.PENDING_APPROVAL)
    expires = datetime.now(UTC) + timedelta(days=7)

    refresh = RefreshToken(
        user_id=super_admin.id,
        school_id=None,
        family_id=uuid.uuid4(),
        token_hash=_sha_hex(),
        client_platform=ClientPlatform.WEB,
        expires_at=expires,
    )
    reset = PasswordResetToken(
        user_id=super_admin.id,
        school_id=None,
        token_hash=_sha_hex(),
        delivery_channel=PasswordResetChannel.EMAIL,
        expires_at=expires,
    )
    db_session.add(refresh)
    db_session.add(reset)

    audit = record_audit_log(
        db_session,
        action="SCHOOL_APPROVED",
        entity_type="school",
        entity_id=target_school.id,
        school_id=target_school.id,
        actor_user_id=super_admin.id,
        actor_role=UserRole.SUPER_ADMIN,
    )
    db_session.flush()
    assert audit.school_id == target_school.id
    assert audit.actor_user_id == super_admin.id

    # Verify ON DELETE RESTRICT prevents deleting a school with child users.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user(
                db_session,
                school_id=target_school.id,
                role=UserRole.SCHOOL_ADMIN,
                email=f"adm_{tag}@school.test",
            )
            db_session.delete(target_school)
            db_session.flush()
