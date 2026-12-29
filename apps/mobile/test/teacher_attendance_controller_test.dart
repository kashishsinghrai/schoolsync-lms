// Unit tests for Teacher attendance controller: NOT_MARKED rules, retries, 409 conflicts, and locks.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/features/teacher/application/mark_attendance_controller.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';

class _FakeTeacherRepository implements TeacherRepository {
  SectionAttendanceSheet? sheetToReturn;
  SectionAttendanceSheet Function(RosterSavePayload)? onSaveRoster;
  AttendanceRecordResult Function(CardScanPayload)? onCardScan;
  AttendanceRecordResult Function(String recordId, CorrectAttendancePayload)? onCorrect;

  final List<RosterSavePayload> recordedSaves = [];
  int saveCalls = 0;

  @override
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  }) async {
    return const TeacherSectionListResult(items: [], total: 0, limit: 100, offset: 0);
  }

  @override
  Future<TeacherSectionRosterResult> fetchSectionRoster({
    required String sectionId,
    String? attendanceDate,
    int limit = 100,
    int offset = 0,
  }) {
    throw UnimplementedError();
  }

  @override
  Future<SectionAttendanceSheet> fetchSectionAttendance({
    required String sectionId,
    String? attendanceDate,
  }) async {
    return sheetToReturn!;
  }

  @override
  Future<SectionAttendanceSheet> saveRosterAttendance({
    required String sectionId,
    required RosterSavePayload payload,
  }) async {
    saveCalls += 1;
    recordedSaves.add(payload);
    return onSaveRoster!(payload);
  }

  @override
  Future<AttendanceRecordResult> scanCard({
    required String sectionId,
    required CardScanPayload payload,
  }) async {
    return onCardScan!(payload);
  }

  @override
  Future<AttendanceRecordResult> correctRecord({
    required String recordId,
    required CorrectAttendancePayload payload,
  }) async {
    return onCorrect!(recordId, payload);
  }
}

SectionAttendanceSheet _buildSheet({
  AttendanceSessionStatus sessionStatus = AttendanceSessionStatus.open,
  bool pastCutoff = false,
  List<AttendanceEntry>? entries,
}) {
  final list = entries ??
      [
        const AttendanceEntry(
          markingStatus: 'NOT_MARKED',
          studentId: 'stu-1',
          enrolmentId: 'enr-1',
          fullName: 'Aarav Sharma',
          admissionNumber: 'ADM-01',
          studentCardCode: 'CARD-01',
          rollNumber: 1,
          enrolmentStatus: 'ACTIVE',
          consentState: AttendanceConsentState.granted,
          attendanceCardGranted: true,
        ),
        const AttendanceEntry(
          markingStatus: 'NOT_MARKED',
          studentId: 'stu-2',
          enrolmentId: 'enr-2',
          fullName: 'Diya Kulkarni',
          admissionNumber: 'ADM-02',
          studentCardCode: 'CARD-02',
          rollNumber: 2,
          enrolmentStatus: 'ACTIVE',
          consentState: AttendanceConsentState.consentPending,
          attendanceCardGranted: false,
        ),
      ];
  return SectionAttendanceSheet(
    sessionId: 'sess-1',
    schoolId: 'sch-1',
    academicYearId: 'ay-1',
    academicYearName: '2026-2027',
    sectionId: 'sec-1',
    sectionName: 'A',
    classId: 'cls-1',
    className: 'Class 8',
    gradeLevel: 8,
    attendanceDate: '2026-12-29',
    sessionStatus: sessionStatus,
    sessionVersion: 1,
    pastTeacherCutoff: pastCutoff,
    teacherEditDeadlineAt: DateTime.utc(2026, 12, 30, 18, 29),
    summary: AttendanceSummaryCounts(totalStudents: list.length, notMarkedCount: list.length),
    entries: list,
    total: list.length,
    limit: 200,
    offset: 0,
  );
}

void main() {
  test('keeps NOT_MARKED separate from ABSENT and preserves drafts on Mark Remaining Present',
      () async {
    final repo = _FakeTeacherRepository()..sheetToReturn = _buildSheet();
    final container = ProviderContainer(
      overrides: [teacherRepositoryProvider.overrideWithValue(repo)],
    );
    addTearDown(container.dispose);

    final notifier = container.read(markAttendanceControllerProvider('sec-1').notifier);
    await notifier.loadAttendance();

    var state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.effectiveSummary.notMarkedCount, 2);
    expect(state.effectiveSummary.absentCount, 0);
    expect(state.unmarkedAfterDraftCount, 2);

    // Explicitly refuse submit: true while students remain NOT_MARKED.
    final blockedSubmit = await notifier.saveRoster(submit: true);
    expect(blockedSubmit, isFalse);
    expect(repo.saveCalls, 0);

    notifier.setDraftStatus('stu-2', AttendanceStatus.absent);
    notifier.markRemainingPresent();

    state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.draftStatuses['stu-1'], AttendanceStatus.present);
    expect(state.draftStatuses['stu-2'], AttendanceStatus.absent);
    expect(state.effectiveSummary.notMarkedCount, 0);
    expect(state.effectiveSummary.presentCount, 1);
    expect(state.effectiveSummary.absentCount, 1);
  });

  test('reuses exact client_request_id on transient retry and rotates ID when edited', () async {
    var seq = 0;
    final repo = _FakeTeacherRepository()..sheetToReturn = _buildSheet();
    var failFirstSave = true;
    repo.onSaveRoster = (payload) {
      if (failFirstSave) {
        failFirstSave = false;
        throw const ApiError(
          statusCode: 0,
          code: 'NETWORK_UNAVAILABLE',
          message: 'Offline',
        );
      }
      return _buildSheet(
        sessionStatus: AttendanceSessionStatus.open,
        entries: [
          AttendanceEntry(
            markingStatus: 'MARKED',
            recordId: 'rec-1',
            studentId: 'stu-1',
            enrolmentId: 'enr-1',
            fullName: 'Aarav Sharma',
            admissionNumber: 'ADM-01',
            studentCardCode: 'CARD-01',
            rollNumber: 1,
            enrolmentStatus: 'ACTIVE',
            status: AttendanceStatus.present,
            captureMode: AttendanceCaptureMode.roster,
            consentState: AttendanceConsentState.granted,
            attendanceCardGranted: true,
            markedAt: DateTime.utc(2026, 12, 29, 4),
            version: 1,
          ),
        ],
      );
    };

    final container = ProviderContainer(
      overrides: [
        teacherRepositoryProvider.overrideWithValue(repo),
        idempotencyKeyGeneratorProvider.overrideWithValue(() => 'req-uuid-${++seq}'),
      ],
    );
    addTearDown(container.dispose);

    final notifier = container.read(markAttendanceControllerProvider('sec-1').notifier);
    await notifier.loadAttendance();
    notifier.setDraftStatus('stu-1', AttendanceStatus.present);

    // First save fails with network drop -> preserves draft and client_request_id.
    expect(await notifier.saveRoster(submit: false), isFalse);
    var state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.canRetrySameRequest, isTrue);
    expect(state.pendingClientRequestId, 'req-uuid-1');
    expect(state.pendingSubmitFlag, isFalse);

    // Retrying unchanged payload reuses req-uuid-1 cleanly.
    expect(await notifier.saveRoster(submit: false), isTrue);
    expect(repo.recordedSaves.length, 2);
    expect(repo.recordedSaves[0].clientRequestId, 'req-uuid-1');
    expect(repo.recordedSaves[1].clientRequestId, 'req-uuid-1');
    expect(repo.recordedSaves[1].submit, isFalse);

    // Changing a draft clears pendingClientRequestId so edited saves mint a new UUID.
    repo.sheetToReturn = _buildSheet();
    await notifier.loadAttendance();
    notifier.setDraftStatus('stu-1', AttendanceStatus.present);
    failFirstSave = true;
    await notifier.saveRoster(submit: false);
    expect(container.read(markAttendanceControllerProvider('sec-1')).pendingClientRequestId,
        'req-uuid-2');

    notifier.setDraftStatus('stu-1', AttendanceStatus.late);
    state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.pendingClientRequestId, isNull);
    expect(state.canRetrySameRequest, isFalse);
  });

  test('surfaces 409 ATTENDANCE_CONFLICT diff without overwriting server state', () async {
    final repo = _FakeTeacherRepository()..sheetToReturn = _buildSheet();
    repo.onSaveRoster = (_) {
      throw const ApiError(
        statusCode: 409,
        code: 'ATTENDANCE_CONFLICT',
        message: 'Attendance already exists with a different status for one or more students.',
        details: {
          'conflicts': [
            {
              'student_id': 'stu-1',
              'existing_record_id': 'rec-99',
              'existing_section_id': 'sec-1',
              'existing_status': 'LATE',
              'existing_version': 2,
              'requested_status': 'PRESENT',
            }
          ],
        },
      );
    };

    final container = ProviderContainer(
      overrides: [teacherRepositoryProvider.overrideWithValue(repo)],
    );
    addTearDown(container.dispose);

    final notifier = container.read(markAttendanceControllerProvider('sec-1').notifier);
    await notifier.loadAttendance();
    notifier.setDraftStatus('stu-1', AttendanceStatus.present);
    notifier.setDraftStatus('stu-2', AttendanceStatus.absent);

    // Simulate another user scanning stu-1 LATE before our roster save reached the server.
    repo.sheetToReturn = _buildSheet(
      entries: [
        AttendanceEntry(
          markingStatus: 'MARKED',
          recordId: 'rec-99',
          studentId: 'stu-1',
          enrolmentId: 'enr-1',
          fullName: 'Aarav Sharma',
          admissionNumber: 'ADM-01',
          studentCardCode: 'CARD-01',
          rollNumber: 1,
          enrolmentStatus: 'ACTIVE',
          status: AttendanceStatus.late,
          captureMode: AttendanceCaptureMode.cardScan,
          consentState: AttendanceConsentState.granted,
          attendanceCardGranted: true,
          markedAt: DateTime.utc(2026, 12, 29, 3, 15),
          version: 2,
        ),
        const AttendanceEntry(
          markingStatus: 'NOT_MARKED',
          studentId: 'stu-2',
          enrolmentId: 'enr-2',
          fullName: 'Diya Kulkarni',
          admissionNumber: 'ADM-02',
          studentCardCode: 'CARD-02',
          rollNumber: 2,
          enrolmentStatus: 'ACTIVE',
          consentState: AttendanceConsentState.consentPending,
          attendanceCardGranted: false,
        ),
      ],
    );

    final saved = await notifier.saveRoster(submit: true);
    expect(saved, isFalse);

    var state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.pendingConflicts.length, 1);
    expect(state.pendingConflicts.first.existingStatus, AttendanceStatus.late);
    expect(state.pendingConflicts.first.requestedStatus, AttendanceStatus.present);
    // Non-conflicting draft for stu-2 stays intact!
    expect(state.draftStatuses['stu-2'], AttendanceStatus.absent);

    // Keep server mark for stu-1 cleanly drops conflict and stu-1 draft while keeping stu-2 draft.
    notifier.resolveConflictKeepServer('stu-1');
    state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.pendingConflicts, isEmpty);
    expect(state.draftStatuses.containsKey('stu-1'), isFalse);
    expect(state.draftStatuses['stu-2'], AttendanceStatus.absent);
  });

  test('correctRecord passes expected_version and reloads sheet on 409 VERSION_CONFLICT', () async {
    final repo = _FakeTeacherRepository()..sheetToReturn = _buildSheet();
    var calls = 0;
    repo.onCorrect = (recordId, payload) {
      calls += 1;
      expect(recordId, 'rec-5');
      expect(payload.expectedVersion, 1);
      expect(payload.correctionReason, 'Gate pass arrived');
      throw const ApiError(
        statusCode: 409,
        code: 'ATTENDANCE_VERSION_CONFLICT',
        message: 'Attendance record was modified by another request; reload before retrying.',
      );
    };

    final container = ProviderContainer(
      overrides: [teacherRepositoryProvider.overrideWithValue(repo)],
    );
    addTearDown(container.dispose);

    final notifier = container.read(markAttendanceControllerProvider('sec-1').notifier);
    await notifier.loadAttendance();

    final errMsg = await notifier.correctRecord(
      recordId: 'rec-5',
      status: AttendanceStatus.present,
      correctionReason: 'Gate pass arrived',
      expectedVersion: 1,
    );
    expect(calls, 1);
    expect(errMsg, contains('Reload the section'));
  });

  test('enforces read-only mode on LOCKED session and handles card-scan CONSENT_REQUIRED cleanly',
      () async {
    final repo = _FakeTeacherRepository()
      ..sheetToReturn = _buildSheet(sessionStatus: AttendanceSessionStatus.locked);
    repo.onCardScan = (_) {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Card scan requires parental consents.',
      );
    };

    final container = ProviderContainer(
      overrides: [teacherRepositoryProvider.overrideWithValue(repo)],
    );
    addTearDown(container.dispose);

    final notifier = container.read(markAttendanceControllerProvider('sec-1').notifier);
    await notifier.loadAttendance();

    final state = container.read(markAttendanceControllerProvider('sec-1'));
    expect(state.isReadOnly, isTrue);

    // Draft writes are ignored on locked sessions.
    notifier.setDraftStatus('stu-1', AttendanceStatus.present);
    expect(container.read(markAttendanceControllerProvider('sec-1')).draftStatuses, isEmpty);

    // Card scan consent refusal returns explicit CardScanConsentBlocked without throwing.
    final scanOutcome = await notifier.scanCard(
      cardCode: 'SUN-CARD-02',
      status: AttendanceStatus.present,
    );
    expect(scanOutcome, isA<CardScanConsentBlocked>());
  });
}
