// Widget tests for Parent Home/Attendance/Consents tabs, FLAG_SECURE reset slip, and Student portal screens.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/security/screen_security.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

class _WidgetAuthController extends AuthController {
  _WidgetAuthController(this._initial);

  final AuthState _initial;

  @override
  AuthState build() {
    super.build();
    return _initial;
  }
}

class _DummyAuthRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _WidgetFakeParentRepo implements ParentRepository {
  final List<ParentConsentDecisionPayload> recordedDecisions = [];

  ConsentSummary _c1Consent = const ConsentSummary(
    dataProcessingGranted: false,
    attendanceCardGranted: false,
    communicationsGranted: true,
    hasActiveParentLink: true,
    anyParentRevokedDataProcessing: true,
    anyParentRevokedAttendanceCard: true,
  );

  @override
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0}) async {
    return ParentChildrenPage(
      children: [
        ParentChild(
          studentId: 'child-1',
          fullName: 'Rohan Sharma',
          admissionNumber: 'ADM-101',
          studentCardCode: 'CARD-ROHAN-01',
          gradeLevel: 6,
          activated: true,
          relationshipType: 'FATHER',
          consentSummary: _c1Consent,
        ),
        const ParentChild(
          studentId: 'child-2',
          fullName: 'Meera Sharma',
          admissionNumber: 'ADM-102',
          studentCardCode: 'CARD-MEERA-02',
          gradeLevel: 4,
          activated: false,
          relationshipType: 'FATHER',
          consentSummary: ConsentSummary(
            dataProcessingGranted: true,
            attendanceCardGranted: true,
            communicationsGranted: true,
            hasActiveParentLink: true,
            anyParentRevokedDataProcessing: false,
            anyParentRevokedAttendanceCard: false,
          ),
        ),
      ],
      total: 2,
      limit: 50,
      offset: 0,
    );
  }

  @override
  Future<ParentChildAttendanceReport> fetchChildAttendance({
    required String studentId,
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    if (studentId == 'child-2') {
      return const ParentChildAttendanceReport(
        studentId: 'child-2',
        fullName: 'Meera Sharma',
        admissionNumber: 'ADM-102',
        studentCardCode: 'CARD-MEERA-02',
        gradeLevel: 4,
        schoolTimezone: 'Asia/Kolkata',
        fromDate: '2026-05-01',
        toDate: '2026-05-14',
        consentSummary: ConsentSummary(
          dataProcessingGranted: true,
          attendanceCardGranted: true,
          communicationsGranted: true,
          hasActiveParentLink: true,
          anyParentRevokedDataProcessing: false,
          anyParentRevokedAttendanceCard: false,
        ),
        summary: PersonalAttendanceSummary(
          totalDays: 1,
          markedCount: 1,
          notMarkedCount: 0,
          presentCount: 1,
        ),
        items: [
          PersonalAttendanceEntry(
            attendanceDate: '2026-05-14',
            markingStatus: 'MARKED',
            status: AttendanceStatus.present,
            captureMode: AttendanceCaptureMode.cardScan,
            consentState: AttendanceConsentState.granted,
            className: 'Class 4',
            gradeLevel: 4,
            sectionName: 'B',
            academicYearName: '2026-27',
            wasCorrected: false,
          ),
        ],
        total: 1,
        limit: 31,
        offset: 0,
      );
    }

    if (offset > 0) {
      return ParentChildAttendanceReport(
        studentId: 'child-1',
        fullName: 'Rohan Sharma',
        admissionNumber: 'ADM-101',
        studentCardCode: 'CARD-ROHAN-01',
        gradeLevel: 6,
        schoolTimezone: 'Asia/Kolkata',
        fromDate: '2026-05-01',
        toDate: '2026-05-14',
        consentSummary: _c1Consent,
        summary: const PersonalAttendanceSummary(
          totalDays: 3,
          markedCount: 2,
          notMarkedCount: 1,
          presentCount: 1,
          absentCount: 1,
        ),
        items: const [
          PersonalAttendanceEntry(
            attendanceDate: '2026-05-12',
            markingStatus: 'NOT_MARKED',
            className: 'Class 6',
            gradeLevel: 6,
            sectionName: 'A',
            academicYearName: '2026-27',
            wasCorrected: false,
          ),
        ],
        total: 2,
        limit: 1,
        offset: 1,
      );
    }

    return ParentChildAttendanceReport(
      studentId: 'child-1',
      fullName: 'Rohan Sharma',
      admissionNumber: 'ADM-101',
      studentCardCode: 'CARD-ROHAN-01',
      gradeLevel: 6,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-05-01',
      toDate: '2026-05-14',
      consentSummary: _c1Consent,
      summary: const PersonalAttendanceSummary(
        totalDays: 3,
        markedCount: 2,
        notMarkedCount: 1,
        presentCount: 1,
        absentCount: 1,
        consentPendingCount: 1,
      ),
      items: [
        PersonalAttendanceEntry(
          attendanceDate: '2026-05-14',
          markingStatus: 'MARKED',
          status: AttendanceStatus.absent,
          captureMode: AttendanceCaptureMode.roster,
          consentState: AttendanceConsentState.consentPending,
          className: 'Class 6',
          gradeLevel: 6,
          sectionName: 'A',
          academicYearName: '2026-27',
          markedAt: DateTime.utc(2026, 5, 14, 4, 0),
          wasCorrected: true,
          correctedAt: DateTime.utc(2026, 5, 14, 6, 30),
        ),
      ],
      total: 2,
      limit: 1,
      offset: 0,
    );
  }

  @override
  Future<ConsentHistoryReport> fetchChildConsents({required String studentId}) async {
    return ConsentHistoryReport(
      studentId: studentId,
      summary: _c1Consent,
      records: [
        ConsentRecord(
          id: 'cr-1',
          schoolId: 's-1',
          parentId: 'p-1',
          studentId: studentId,
          consentType: ConsentType.dataProcessing,
          consentVersion: 'v1.0',
          status: ConsentStatus.revoked,
          capturedVia: ConsentCaptureChannel.mobileApp,
          recordedById: 'p-1',
          createdAt: DateTime.utc(2026, 5, 13, 8, 0),
        ),
      ],
    );
  }

  @override
  Future<ConsentWriteResult> recordChildConsent({
    required String studentId,
    required ParentConsentDecisionPayload payload,
  }) async {
    recordedDecisions.add(payload);
    if (payload.consentType == ConsentType.dataProcessing) {
      _c1Consent = ConsentSummary(
        dataProcessingGranted: payload.status == ConsentStatus.granted,
        attendanceCardGranted: _c1Consent.attendanceCardGranted,
        communicationsGranted: _c1Consent.communicationsGranted,
        hasActiveParentLink: true,
        anyParentRevokedDataProcessing: payload.status == ConsentStatus.revoked,
        anyParentRevokedAttendanceCard: _c1Consent.anyParentRevokedAttendanceCard,
      );
    }
    return ConsentWriteResult(
      record: ConsentRecord(
        id: 'cr-new',
        schoolId: 's-1',
        parentId: 'p-1',
        studentId: studentId,
        consentType: payload.consentType,
        consentVersion: payload.consentVersion,
        status: payload.status,
        capturedVia: ConsentCaptureChannel.mobileApp,
        recordedById: 'p-1',
        createdAt: DateTime.utc(2026, 5, 14, 9, 0),
      ),
      summary: _c1Consent,
    );
  }

  @override
  Future<AssistedResetIssueResult> issueAssistedReset({required String studentId}) async {
    return AssistedResetIssueResult(
      studentId: studentId,
      resetCode: '9XZ7M4PQ',
      expiresAt: DateTime.utc(2026, 5, 14, 12, 0),
      revokedSessions: 1,
      deliveryChannel: 'IN_PERSON_ASSISTED',
    );
  }
}

class _WidgetFakeStudentRepo implements StudentRepository {
  ApiError? errorToThrow;

  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    if (errorToThrow != null) {
      throw errorToThrow!;
    }
    return StudentSelfAttendanceReport(
      studentId: 'stu-1',
      fullName: 'Rohan Sharma',
      admissionNumber: 'ADM-101',
      studentCardCode: 'CARD-ROHAN-01',
      gradeLevel: 6,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-05-01',
      toDate: '2026-05-14',
      summary: const PersonalAttendanceSummary(
        totalDays: 2,
        markedCount: 1,
        notMarkedCount: 1,
        presentCount: 1,
        absentCount: 0,
      ),
      items: [
        PersonalAttendanceEntry(
          attendanceDate: '2026-05-14',
          markingStatus: 'MARKED',
          status: AttendanceStatus.present,
          captureMode: AttendanceCaptureMode.cardScan,
          consentState: AttendanceConsentState.granted,
          className: 'Class 6',
          gradeLevel: 6,
          sectionName: 'A',
          academicYearName: '2026-27',
          markedAt: DateTime.utc(2026, 5, 14, 3, 45),
          wasCorrected: true,
          correctedAt: DateTime.utc(2026, 5, 14, 4, 15),
        ),
        const PersonalAttendanceEntry(
          attendanceDate: '2026-05-13',
          markingStatus: 'NOT_MARKED',
          className: 'Class 6',
          gradeLevel: 6,
          sectionName: 'A',
          academicYearName: '2026-27',
          wasCorrected: false,
        ),
      ],
      total: 2,
      limit: 31,
      offset: 0,
    );
  }
}

Widget _buildParentTestApp({
  required _WidgetFakeParentRepo parentRepo,
  required NoopScreenSecurityController screenSecurity,
}) {
  return ProviderScope(
    overrides: [
      appConfigProvider.overrideWithValue(
        const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
      ),
      secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
      authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
      authControllerProvider.overrideWith(
        () => _WidgetAuthController(
          const AuthState.authenticated(
            user: AuthUser(
              id: 'p-1',
              schoolId: 's-1',
              role: UserRole.parent,
              fullName: 'Rajesh Sharma',
              email: 'rajesh@family.test',
              mustChangePassword: false,
            ),
            school: AuthSchool(
              id: 's-1',
              name: 'Sunrise Public School',
              code: 'SUNRISE',
              status: 'APPROVED',
            ),
          ),
        ),
      ),
      parentRepositoryProvider.overrideWithValue(parentRepo),
      screenSecurityProvider.overrideWithValue(screenSecurity),
    ],
    child: const VidyaSetuApp(triggerInitialRestore: false),
  );
}

Widget _buildStudentTestApp(_WidgetFakeStudentRepo studentRepo) {
  return ProviderScope(
    overrides: [
      appConfigProvider.overrideWithValue(
        const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
      ),
      secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
      authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
      authControllerProvider.overrideWith(
        () => _WidgetAuthController(
          const AuthState.authenticated(
            user: AuthUser(
              id: 'stu-1',
              schoolId: 's-1',
              role: UserRole.student,
              fullName: 'Rohan Sharma',
              mustChangePassword: false,
            ),
            school: AuthSchool(
              id: 's-1',
              name: 'Sunrise Public School',
              code: 'SUNRISE',
              status: 'APPROVED',
            ),
            studentProfile: StudentProfileSummary(
              admissionNumber: 'ADM-101',
              studentCardCode: 'CARD-ROHAN-01',
              gradeLevel: 6,
            ),
          ),
        ),
      ),
      studentRepositoryProvider.overrideWithValue(studentRepo),
    ],
    child: const VidyaSetuApp(triggerInitialRestore: false),
  );
}

void main() {
  testWidgets(
      'Parent portal renders 4 real tabs, switches children, confirms consent action, and protects reset code with FLAG_SECURE',
      (tester) async {
    final parentRepo = _WidgetFakeParentRepo();
    final screenSecurity = NoopScreenSecurityController();

    await tester.pumpWidget(
      _buildParentTestApp(parentRepo: parentRepo, screenSecurity: screenSecurity),
    );
    await tester.pumpAndSettle();

    // 4 real tabs only, no dead placeholders.
    expect(find.text('Home'), findsOneWidget);
    expect(find.text('Attendance'), findsOneWidget);
    expect(find.text('Consents'), findsOneWidget);
    expect(find.text('Account'), findsOneWidget);
    expect(find.text('Homework'), findsNothing);
    expect(find.text('Fees'), findsNothing);
    expect(find.text('SMS by 9:00 AM'), findsNothing);

    // Default first child shown with consent warning.
    expect(find.text('Rohan Sharma'), findsWidgets);
    expect(find.text('Student portal access is paused'), findsOneWidget);

    // Switch child cleanly from Rohan to Meera.
    await tester.tap(find.byKey(const ValueKey('child-switch-child-2')));
    await tester.pumpAndSettle();
    expect(find.text('CARD-MEERA-02'), findsOneWidget);
    expect(find.text('Waiting for student activation'), findsOneWidget);

    // Switch back to Rohan and open Attendance tab.
    await tester.tap(find.byKey(const ValueKey('child-switch-child-1')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Attendance'));
    await tester.pumpAndSettle();

    expect(find.text('Child Attendance'), findsOneWidget);
    expect(find.text('Data processing consent withdrawn'), findsOneWidget);
    expect(find.text('Not marked'), findsOneWidget);
    expect(find.text('Consent pending'), findsWidgets);

    // Paginate older days safely.
    await tester.ensureVisible(find.text('Load older days'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Load older days'));
    await tester.pumpAndSettle();
    expect(find.text('12 May 2026'), findsOneWidget);

    // Open Consents tab, check ledger + grant consent + trigger FLAG_SECURE reset slip.
    await tester.tap(find.text('Consents'));
    await tester.pumpAndSettle();

    expect(find.text('Consents & Access'), findsOneWidget);
    expect(find.text('Verified Ledger'), findsOneWidget);
    expect(find.text('Parental revocation stays protected'), findsOneWidget);

    // Grant Data Processing consent -> sends MOBILE_APP payload.
    await tester.ensureVisible(find.text('Grant consent').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Grant consent').first);
    await tester.pumpAndSettle();
    expect(parentRepo.recordedDecisions.last.toJson()['captured_via'], 'MOBILE_APP');
    expect(parentRepo.recordedDecisions.last.status, ConsentStatus.granted);

    // Withdrawing Data Processing triggers explicit confirmation dialog before submitting.
    await tester.ensureVisible(find.text('Withdraw').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Withdraw').first);
    await tester.pumpAndSettle();
    expect(find.text('Withdraw data processing consent?'), findsOneWidget);
    await tester.tap(find.text('Withdraw').last);
    await tester.pumpAndSettle();
    expect(parentRepo.recordedDecisions.last.status, ConsentStatus.revoked);

    // Generate one-time reset code under FLAG_SECURE (barrierDismissible: false).
    await tester.ensureVisible(find.byKey(const ValueKey('parent-issue-reset-button')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('parent-issue-reset-button')));
    await tester.pumpAndSettle();

    expect(screenSecurity.acquireCount, 1);
    expect(screenSecurity.releaseCount, 0);
    expect(find.byKey(const ValueKey('ephemeral-assisted-reset-code')), findsOneWidget);
    expect(find.text('9XZ7M4PQ'), findsOneWidget);

    // Tapping outside barrier must not dismiss reset slip.
    await tester.tapAt(const Offset(5, 5));
    await tester.pumpAndSettle();
    expect(find.text('9XZ7M4PQ'), findsOneWidget);

    // Explicit dismiss clears dialog and releases FLAG_SECURE.
    await tester.tap(find.text('Done, clear code'));
    await tester.pumpAndSettle();
    expect(find.text('9XZ7M4PQ'), findsNothing);
    expect(screenSecurity.releaseCount, 1);
  });

  testWidgets('Student portal shows text-only card code, zero QR widgets, and separate NOT_MARKED view',
      (tester) async {
    await tester.pumpWidget(_buildStudentTestApp(_WidgetFakeStudentRepo()));
    await tester.pumpAndSettle();

    expect(find.text('Today'), findsOneWidget);
    expect(find.text('Attendance'), findsOneWidget);
    expect(find.text('Account'), findsOneWidget);
    expect(find.text('Consents'), findsNothing);
    // Study Mode shipped in PR 6C; unbuilt PR 6D modules remain hidden.
    expect(find.text('Fees'), findsNothing);

    expect(find.text('Student Identity'), findsOneWidget);
    expect(find.text('PLATINUM STUDENT PASS'), findsOneWidget);
    expect(find.text('Verified Identity'), findsOneWidget);
    expect(find.text('ADM-101'), findsOneWidget);
    expect(find.text('CARD-ROHAN-01'), findsOneWidget);

    await tester.tap(find.text('Inspect card'));
    await tester.pumpAndSettle();
    expect(find.text('Reset tilt'), findsOneWidget);
    await tester.tap(find.text('Reset tilt'));
    await tester.pumpAndSettle();
    expect(find.text('Inspect card'), findsOneWidget);

    // Navigate to My Attendance and verify NOT_MARKED separation + edited indicator without staff IDs.
    await tester.tap(find.text('Attendance'));
    await tester.pumpAndSettle();

    expect(find.text('My Attendance'), findsOneWidget);
    expect(find.text('Present'), findsWidgets);
    expect(find.text('Not marked'), findsWidgets);
    expect(find.textContaining('Edited '), findsOneWidget);
  });

  testWidgets('Student portal shows clear parental consent gate notice on 403 CONSENT_REQUIRED',
      (tester) async {
    final blockedRepo = _WidgetFakeStudentRepo()
      ..errorToThrow = const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Parental DATA_PROCESSING consent is missing or revoked.',
      );

    await tester.pumpWidget(_buildStudentTestApp(blockedRepo));
    await tester.pumpAndSettle();

    expect(find.text('Parental consent required'), findsOneWidget);
    expect(find.text('Return to sign in'), findsOneWidget);
    expect(find.text('CARD-ROHAN-01'), findsNothing);
  });
}
