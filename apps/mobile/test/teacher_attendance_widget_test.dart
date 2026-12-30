// Widget tests for Teacher Today, Mark Attendance, Card Scan camera fallback, and Correction UI.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/permissions/camera_permission.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';
import 'package:schoolsync_mobile/features/teacher/presentation/mark_attendance_screen.dart';
import 'package:schoolsync_mobile/l10n/app_localizations.dart';

class _WidgetTeacherAuthController extends AuthController {
  @override
  AuthState build() {
    super.build();
    return const AuthState.authenticated(
      user: AuthUser(
        id: 't-1',
        schoolId: 's-1',
        role: UserRole.teacher,
        fullName: 'Ananya Deshmukh',
        email: 'ananya@sunrise.edu',
        mustChangePassword: false,
      ),
      school: AuthSchool(
        id: 's-1',
        name: 'Sunrise Public School',
        code: 'SUNRISE',
        status: 'APPROVED',
      ),
    );
  }
}

class _DummyAuthRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeCameraPermissionService implements CameraPermissionService {
  _FakeCameraPermissionService(this.currentStatus);

  CameraAccessStatus currentStatus;
  bool openedSettings = false;
  int requestCalls = 0;

  @override
  Future<CameraAccessStatus> checkStatus() async => currentStatus;

  @override
  Future<CameraAccessStatus> requestPermission() async {
    requestCalls += 1;
    return currentStatus;
  }

  @override
  Future<bool> openAppSettingsPage() async {
    openedSettings = true;
    return true;
  }
}

class _WidgetFakeTeacherRepository implements TeacherRepository {
  List<TeacherSectionSummary> sections = [
    TeacherSectionSummary(
      sectionId: 'sec-1',
      schoolId: 's-1',
      academicYearId: 'ay-1',
      academicYearName: '2026-2027',
      academicYearStartDate: '2026-04-01',
      academicYearEndDate: '2027-03-31',
      academicYearIsCurrent: true,
      classId: 'c-1',
      className: 'Class 8',
      gradeLevel: 8,
      sectionName: 'A',
      roomLabel: 'Room 204',
      sectionIsActive: true,
      assignmentRole: TeacherAssignmentRole.classTeacher,
      assignedAt: DateTime.utc(2026, 4, 1),
    ),
  ];

  late SectionAttendanceSheet activeSheet;
  final List<CardScanPayload> scans = [];
  final List<CorrectAttendancePayload> corrections = [];
  ApiError? nextSaveError;
  ApiError? nextScanError;

  @override
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  }) async {
    return TeacherSectionListResult(
      items: sections,
      total: sections.length,
      limit: limit,
      offset: offset,
    );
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
    return activeSheet;
  }

  @override
  Future<SectionAttendanceSheet> saveRosterAttendance({
    required String sectionId,
    required RosterSavePayload payload,
  }) async {
    if (nextSaveError != null) {
      throw nextSaveError!;
    }
    return activeSheet;
  }

  @override
  Future<AttendanceRecordResult> scanCard({
    required String sectionId,
    required CardScanPayload payload,
  }) async {
    scans.add(payload);
    if (nextScanError != null) {
      throw nextScanError!;
    }
    return AttendanceRecordResult(
      id: 'rec-scan-1',
      schoolId: 's-1',
      sessionId: 'sess-1',
      sectionId: sectionId,
      studentId: 'stu-1',
      attendanceDate: '2026-12-29',
      status: payload.status,
      captureMode: AttendanceCaptureMode.cardScan,
      consentState: AttendanceConsentState.granted,
      markedAt: DateTime.utc(2026, 12, 29, 4),
      version: 1,
      sessionStatus: AttendanceSessionStatus.open,
      sessionVersion: 1,
      idempotentReplay: false,
    );
  }

  @override
  Future<AttendanceRecordResult> correctRecord({
    required String recordId,
    required CorrectAttendancePayload payload,
  }) async {
    corrections.add(payload);
    return AttendanceRecordResult(
      id: recordId,
      schoolId: 's-1',
      sessionId: 'sess-1',
      sectionId: 'sec-1',
      studentId: 'stu-1',
      attendanceDate: '2026-12-29',
      status: payload.status,
      captureMode: AttendanceCaptureMode.cardScan,
      consentState: AttendanceConsentState.granted,
      markedAt: DateTime.utc(2026, 12, 29, 4),
      correctedAt: DateTime.utc(2026, 12, 29, 5),
      correctionReason: payload.correctionReason,
      version: (payload.expectedVersion ?? 1) + 1,
      sessionStatus: AttendanceSessionStatus.open,
      sessionVersion: 2,
      idempotentReplay: false,
    );
  }
}

SectionAttendanceSheet _sampleSheet({
  AttendanceSessionStatus status = AttendanceSessionStatus.open,
  bool pastCutoff = false,
  bool firstMarked = false,
}) {
  return SectionAttendanceSheet(
    sessionId: 'sess-1',
    schoolId: 's-1',
    academicYearId: 'ay-1',
    academicYearName: '2026-2027',
    sectionId: 'sec-1',
    sectionName: 'A',
    classId: 'c-1',
    className: 'Class 8',
    gradeLevel: 8,
    attendanceDate: '2026-12-29',
    sessionStatus: status,
    sessionVersion: 1,
    pastTeacherCutoff: pastCutoff,
    teacherEditDeadlineAt: DateTime.utc(2026, 12, 30, 18, 29),
    summary: AttendanceSummaryCounts(
      totalStudents: 2,
      markedCount: firstMarked ? 1 : 0,
      notMarkedCount: firstMarked ? 1 : 2,
      presentCount: firstMarked ? 1 : 0,
      consentPendingCount: 1,
    ),
    entries: [
      AttendanceEntry(
        markingStatus: firstMarked ? 'MARKED' : 'NOT_MARKED',
        recordId: firstMarked ? 'rec-1' : null,
        studentId: 'stu-1',
        enrolmentId: 'enr-1',
        fullName: 'Aarav Sharma',
        admissionNumber: 'ADM-01',
        studentCardCode: 'SUN-CARD-01',
        rollNumber: 1,
        enrolmentStatus: 'ACTIVE',
        status: firstMarked ? AttendanceStatus.present : null,
        captureMode: firstMarked ? AttendanceCaptureMode.cardScan : null,
        consentState: AttendanceConsentState.granted,
        attendanceCardGranted: true,
        markedAt: firstMarked ? DateTime.utc(2026, 12, 29, 4) : null,
        version: firstMarked ? 2 : null,
      ),
      const AttendanceEntry(
        markingStatus: 'NOT_MARKED',
        studentId: 'stu-2',
        enrolmentId: 'enr-2',
        fullName: 'Diya Kulkarni',
        admissionNumber: 'ADM-02',
        studentCardCode: 'SUN-CARD-02',
        rollNumber: 2,
        enrolmentStatus: 'ACTIVE',
        consentState: AttendanceConsentState.consentPending,
        attendanceCardGranted: false,
      ),
    ],
    total: 2,
    limit: 200,
    offset: 0,
  );
}

void main() {
  testWidgets('Teacher Today hides unbuilt tabs, opens Mark Attendance, and keeps Not Marked separate',
      (tester) async {
    final repo = _WidgetFakeTeacherRepository()..activeSheet = _sampleSheet(firstMarked: true);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
          authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
          teacherRepositoryProvider.overrideWithValue(repo),
          authControllerProvider.overrideWith(_WidgetTeacherAuthController.new),
        ],
        child: const VidyaSetuApp(triggerInitialRestore: false),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Hello, Ananya'), findsOneWidget);
    expect(find.text('Class 8 · A'), findsOneWidget);

    // Unbuilt Stitch Teacher navigation tabs/tasks stay hidden (Enter Marks shipped in PR 6C).
    expect(find.text('Syllabus'), findsNothing);
    expect(find.text('Homework'), findsNothing);
    expect(find.text('Doubts'), findsNothing);
    expect(find.text('Fees'), findsNothing);

    // Verify bottom nav destinations: Today, Attendance, Account.
    expect(find.text('Today'), findsOneWidget);
    expect(find.text('Attendance'), findsOneWidget);
    expect(find.text('Account'), findsOneWidget);

    await tester.tap(find.text('Mark Class 8 · A Attendance'));
    await tester.pumpAndSettle();

    expect(find.text('Mark Attendance'), findsOneWidget);
    expect(find.text('Aarav Sharma'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Diya Kulkarni'),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Diya Kulkarni'), findsOneWidget);
    expect(find.text('Not marked'), findsOneWidget);
    expect(find.text('Consent pending'), findsOneWidget);

    // Submit Class stays disabled while Diya remains Not marked.
    final submitButton = tester.widget<FilledButton>(
      find.widgetWithText(FilledButton, 'Submit Class'),
    );
    expect(submitButton.onPressed, isNull);

    // Scroll back up to Aarav's marked card and edit with expected_version and >= 3 char reason.
    await tester.scrollUntilVisible(
      find.text('Edit Mark'),
      -200,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(find.text('Edit Mark'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Late'));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Correction reason'),
      'Arrived late with bus',
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Save Correction'));
    await tester.pumpAndSettle();

    expect(repo.corrections.length, 1);
    expect(repo.corrections.first.expectedVersion, 2);
    expect(repo.corrections.first.status, AttendanceStatus.late);
    expect(repo.corrections.first.correctionReason, 'Arrived late with bus');
  });

  testWidgets('CardScanSheet enforces camera rationale, manual fallback, debounce, and consent error',
      (tester) async {
    final repo = _WidgetFakeTeacherRepository()..activeSheet = _sampleSheet();
    final camera = _FakeCameraPermissionService(CameraAccessStatus.denied);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
          authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
          teacherRepositoryProvider.overrideWithValue(repo),
          cameraPermissionProvider.overrideWithValue(camera),
        ],
        child: MaterialApp(
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: MarkAttendanceScreen(
            sectionId: 'sec-1',
            scannerBuilder: (context, onDetected) {
              return OutlinedButton(
                onPressed: () => onDetected('sun-card-01'),
                child: const Text('Simulate QR Read'),
              );
            },
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Scan Card'));
    await tester.pumpAndSettle();

    // Camera not granted initially -> shows rationale + manual card code fallback immediately.
    expect(find.text('Camera Access Needed'), findsOneWidget);
    expect(find.text('Manual card code fallback'), findsOneWidget);

    // Manual card code works even when camera permission is denied!
    await tester.enterText(find.widgetWithText(TextFormField, 'Manual card code fallback'), 'sun-card-01');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Mark Present by Card Code'));
    await tester.tap(find.widgetWithText(FilledButton, 'Mark Present by Card Code'));
    await tester.pumpAndSettle();

    expect(repo.scans.length, 1);
    expect(repo.scans.first.studentCardCode, 'SUN-CARD-01');
    expect(find.textContaining('Aarav Sharma marked Present'), findsOneWidget);

    // Grant camera permission via prompt -> mounts scanner widget cleanly.
    camera.currentStatus = CameraAccessStatus.granted;
    await tester.ensureVisible(find.text('Allow Camera for Card Scan'));
    await tester.tap(find.text('Allow Camera for Card Scan'));
    await tester.pumpAndSettle();
    expect(camera.requestCalls, 1);
    expect(find.text('Simulate QR Read'), findsOneWidget);

    // Scan same code twice rapidly -> client 2s debounce ensures only 1 additional API call fires.
    await tester.tap(find.text('Simulate QR Read'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Simulate QR Read'));
    await tester.pumpAndSettle();
    expect(repo.scans.length, 2);

    // Scanning an unconsented card surfaces explicit consent warning inline.
    repo.nextScanError = const ApiError(
      statusCode: 403,
      code: 'CONSENT_REQUIRED',
      message: 'Consent missing',
    );
    await tester.enterText(find.widgetWithText(TextFormField, 'Manual card code fallback'), 'sun-card-02');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Mark Present by Card Code'));
    await tester.tap(find.widgetWithText(FilledButton, 'Mark Present by Card Code'));
    await tester.pumpAndSettle();

    expect(find.text('Parental consent needed for card scan'), findsOneWidget);
  });

  testWidgets('MarkAttendanceScreen disables editing and hides Scan Card when past cutoff or LOCKED',
      (tester) async {
    final repo = _WidgetFakeTeacherRepository()
      ..activeSheet = _sampleSheet(pastCutoff: true, firstMarked: true);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
          authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
          teacherRepositoryProvider.overrideWithValue(repo),
        ],
        child: const MaterialApp(
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: MarkAttendanceScreen(sectionId: 'sec-1'),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Edit Window Closed'), findsOneWidget);
    expect(find.text('Scan Card'), findsNothing);
    expect(find.text('Edit Mark'), findsNothing);
    expect(find.text('Save Progress'), findsNothing);
    expect(find.text('Submit Class'), findsNothing);
  });

  testWidgets('MarkAttendanceScreen displays 409 conflict diff and resolves Keep Server cleanly',
      (tester) async {
    final repo = _WidgetFakeTeacherRepository()..activeSheet = _sampleSheet();
    repo.nextSaveError = const ApiError(
      statusCode: 409,
      code: 'ATTENDANCE_CONFLICT',
      message: 'Conflict detected.',
      details: {
        'conflicts': [
          {
            'student_id': 'stu-1',
            'existing_record_id': 'rec-1',
            'existing_section_id': 'sec-1',
            'existing_status': 'LATE',
            'existing_version': 3,
            'requested_status': 'PRESENT',
          }
        ],
      },
    );

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
          authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
          teacherRepositoryProvider.overrideWithValue(repo),
        ],
        child: const MaterialApp(
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: MarkAttendanceScreen(sectionId: 'sec-1'),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Mark both students Present, triggering 409 conflict on stu-1.
    await tester.tap(find.text('Mark Remaining 2 Present'));
    await tester.pumpAndSettle();

    repo.activeSheet = _sampleSheet(firstMarked: true);
    await tester.tap(find.widgetWithText(FilledButton, 'Submit Class'));
    await tester.pumpAndSettle();

    expect(find.text('1 conflicting mark needs review'), findsOneWidget);
    expect(find.textContaining('Saved on server: Late'), findsOneWidget);
    expect(find.textContaining('Your choice: Present'), findsOneWidget);

    await tester.tap(find.text('Keep Server'));
    await tester.pumpAndSettle();
    expect(find.text('1 conflicting mark needs review'), findsNothing);
  });

  testWidgets('CardScanSheet offers Open App Settings on permanent camera denial', (tester) async {
    final repo = _WidgetFakeTeacherRepository()..activeSheet = _sampleSheet();
    final camera = _FakeCameraPermissionService(CameraAccessStatus.permanentlyDenied);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
          authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
          teacherRepositoryProvider.overrideWithValue(repo),
          cameraPermissionProvider.overrideWithValue(camera),
        ],
        child: const MaterialApp(
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: MarkAttendanceScreen(sectionId: 'sec-1'),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Scan Card'));
    await tester.pumpAndSettle();

    expect(find.text('Camera Permission Disabled'), findsOneWidget);
    await tester.tap(find.text('Open App Settings'));
    await tester.pumpAndSettle();
    expect(camera.openedSettings, isTrue);
  });
}
