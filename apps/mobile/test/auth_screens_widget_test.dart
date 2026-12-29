// Widget tests for mobile auth/onboarding/recovery screens, FLAG_SECURE scoping, and no-dead-links shells.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/security/screen_security.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

class _WidgetFakeAuthRepository implements AuthRepository {
  StaffOrParentLoginInput? lastStaffLogin;
  StudentCardLoginInput? lastCardLogin;
  ForgotPasswordInput? lastForgot;
  AcceptInviteInput? lastInvite;
  StudentActivateByAdmissionInput? lastActivateAdm;
  RedeemResetByAdmissionInput? lastRedeemAdm;

  TokenSessionResponse? nextLoginSession;
  ApiError? nextError;
  int logoutAllCalls = 0;

  @override
  Future<TokenSessionResponse> loginStaffOrParent(StaffOrParentLoginInput input) async {
    lastStaffLogin = input;
    if (nextError != null) throw nextError!;
    return nextLoginSession!;
  }

  @override
  Future<TokenSessionResponse> loginStudentByAdmission(StudentAdmissionLoginInput input) async {
    if (nextError != null) throw nextError!;
    return nextLoginSession!;
  }

  @override
  Future<TokenSessionResponse> loginStudentByCard(StudentCardLoginInput input) async {
    lastCardLogin = input;
    if (nextError != null) throw nextError!;
    return nextLoginSession!;
  }

  @override
  Future<MeResponse> fetchMe() async {
    return MeResponse(
      user: nextLoginSession!.user,
      school: nextLoginSession!.school,
      studentProfile: const StudentProfileSummary(
        admissionNumber: 'ADM-101',
        studentCardCode: 'SUN-XYZ-12',
        gradeLevel: 8,
      ),
    );
  }

  @override
  Future<void> logout(String? refreshToken) async {}

  @override
  Future<int> logoutAll() async {
    logoutAllCalls += 1;
    return 2;
  }

  @override
  Future<AcceptInviteResult> acceptInvite(AcceptInviteInput input) async {
    lastInvite = input;
    if (nextError != null) throw nextError!;
    return const AcceptInviteResult(
      accepted: true,
      userId: 'u-1',
      schoolId: 's-1',
      role: UserRole.teacher,
      activated: true,
    );
  }

  @override
  Future<ActivateStudentResult> activateStudentByAdmission(
    StudentActivateByAdmissionInput input,
  ) async {
    lastActivateAdm = input;
    if (nextError != null) throw nextError!;
    return const ActivateStudentResult(
      activated: true,
      studentId: 'stu-1',
      schoolId: 's-1',
      schoolCode: 'SUNRISE',
      admissionNumber: 'ADM-101',
      studentCardCode: 'SUN-XYZ-12',
    );
  }

  @override
  Future<ActivateStudentResult> activateStudentByCard(StudentActivateByCardInput input) async {
    if (nextError != null) throw nextError!;
    return const ActivateStudentResult(
      activated: true,
      studentId: 'stu-1',
      schoolId: 's-1',
      schoolCode: 'SUNRISE',
      admissionNumber: 'ADM-101',
      studentCardCode: 'SUN-XYZ-12',
    );
  }

  @override
  Future<String> requestForgotPassword(ForgotPasswordInput input) async {
    lastForgot = input;
    return 'If an eligible account matches those details, a password reset link has been dispatched.';
  }

  @override
  Future<void> resetPassword(ResetPasswordInput input) async {
    if (nextError != null) throw nextError!;
  }

  @override
  Future<void> redeemAssistedResetByAdmission(RedeemResetByAdmissionInput input) async {
    lastRedeemAdm = input;
    if (nextError != null) throw nextError!;
  }

  @override
  Future<void> redeemAssistedResetByCard(RedeemResetByCardInput input) async {
    if (nextError != null) throw nextError!;
  }
}

class _UnauthenticatedAuthController extends AuthController {
  @override
  AuthState build() {
    super.build();
    return const AuthState.unauthenticated();
  }
}

TokenSessionResponse _buildSession(UserRole role) {
  return TokenSessionResponse(
    accessToken: 'access_123',
    expiresIn: 900,
    refreshToken: 'refresh_token_secret_001',
    user: AuthUser(
      id: 'u-1',
      schoolId: 's-1',
      role: role,
      fullName: 'Aarav Sharma',
      mustChangePassword: false,
    ),
    school: const AuthSchool(
      id: 's-1',
      name: 'Sunrise Public School',
      code: 'SUNRISE',
      status: 'APPROVED',
    ),
  );
}

class _WidgetStubStudentRepository implements StudentRepository {
  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    return const StudentSelfAttendanceReport(
      studentId: 'u-1',
      fullName: 'Aarav Sharma',
      admissionNumber: 'ADM-2026-001',
      studentCardCode: 'SUN-XYZ-12',
      gradeLevel: 8,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-05-01',
      toDate: '2026-05-14',
      summary: PersonalAttendanceSummary(),
      items: [],
      total: 0,
      limit: 31,
      offset: 0,
    );
  }
}

Widget _buildTestHarness({
  required _WidgetFakeAuthRepository repo,
  required NoopScreenSecurityController security,
  required InMemorySecureStorage storage,
}) {
  return ProviderScope(
    overrides: [
      appConfigProvider.overrideWithValue(
        const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
      ),
      secureStorageProvider.overrideWithValue(storage),
      authRepositoryProvider.overrideWithValue(repo),
      studentRepositoryProvider.overrideWithValue(_WidgetStubStudentRepository()),
      screenSecurityProvider.overrideWithValue(security),
      authControllerProvider.overrideWith(_UnauthenticatedAuthController.new),
    ],
    child: const VidyaSetuApp(triggerInitialRestore: false),
  );
}

void main() {
  testWidgets('Login shows mobile roles only, redirects admin accounts, and loads clean home shell',
      (tester) async {
    final repo = _WidgetFakeAuthRepository();
    final security = NoopScreenSecurityController();
    final storage = InMemorySecureStorage();

    await tester.pumpWidget(_buildTestHarness(repo: repo, security: security, storage: storage));
    await tester.pumpAndSettle();

    expect(find.text('Sign in to VidyaSetu'), findsOneWidget);
    expect(find.text('Teacher'), findsOneWidget);
    expect(find.text('Parent'), findsOneWidget);
    expect(find.text('Student'), findsOneWidget);
    expect(find.textContaining('web portal'), findsOneWidget);

    // Unbuilt module labels and admin buttons must remain hidden.
    expect(find.text('Super Admin'), findsNothing);
    expect(find.text('Syllabus'), findsNothing);
    expect(find.text('Fees'), findsNothing);

    // Attempt admin sign-in payload returning SCHOOL_ADMIN role -> WrongPortalScreen.
    repo.nextLoginSession = _buildSession(UserRole.schoolAdmin);
    await tester.enterText(find.widgetWithText(TextFormField, 'School code'), 'SUNRISE');
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Email address'),
      'admin@sunrise.edu',
    );
    await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'StrongPassword!123');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();

    expect(find.text('Use the Web Portal'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Back to sign in'));
    await tester.pumpAndSettle();

    // Sign in as Student using Student Card Code + password.
    repo.nextLoginSession = _buildSession(UserRole.student);
    await tester.tap(find.text('Student'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Card Code'));
    await tester.pumpAndSettle();

    await tester.enterText(find.widgetWithText(TextFormField, 'Student card code'), 'sun-xyz-12');
    await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'StudentPass1');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();

    expect(repo.lastCardLogin?.studentCardCode, 'SUN-XYZ-12');
    expect(find.text('Welcome, Aarav Sharma'), findsOneWidget);
    expect(find.text('Student Identity'), findsOneWidget);
    expect(find.text('SUN-XYZ-12'), findsOneWidget);

    // Navigate to Account tab and test Sign out everywhere confirmation.
    await tester.tap(find.text('Account'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Sign out from all devices'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sign out from all devices'));
    await tester.pumpAndSettle();
    expect(find.text('Sign out everywhere?'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Sign out'));
    await tester.pumpAndSettle();

    expect(repo.logoutAllCalls, 1);
    expect(find.text('Sign in to VidyaSetu'), findsOneWidget);
  });

  testWidgets('ActivateStudentScreen acquires FLAG_SECURE and explains consent wait calmly',
      (tester) async {
    final repo = _WidgetFakeAuthRepository()
      ..nextError = const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Parental consent required.',
      );
    final security = NoopScreenSecurityController();
    final storage = InMemorySecureStorage();

    await tester.pumpWidget(_buildTestHarness(repo: repo, security: security, storage: storage));
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Activate student account'));
    await tester.tap(find.text('Activate student account'));
    await tester.pumpAndSettle();

    expect(security.acquireCount, 1);

    await tester.enterText(find.widgetWithText(TextFormField, 'School code'), 'SUNRISE');
    await tester.enterText(find.widgetWithText(TextFormField, 'Admission number'), 'ADM-101');
    await tester.enterText(find.widgetWithText(TextFormField, 'Activation code'), 'ABCD2345');
    await tester.enterText(find.widgetWithText(TextFormField, 'New password'), 'StudentPass1');
    await tester.enterText(find.widgetWithText(TextFormField, 'Confirm password'), 'StudentPass1');

    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Activate account'));
    await tester.tap(find.widgetWithText(FilledButton, 'Activate account'));
    await tester.pumpAndSettle();

    expect(find.text('Waiting for parent consent'), findsOneWidget);
    expect(find.textContaining('code has not been used up'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(security.releaseCount, 1);
  });

  testWidgets('Recovery screens (Forgot, Reset, Assisted Reset, Invite) validate and guard screens',
      (tester) async {
    final repo = _WidgetFakeAuthRepository();
    final security = NoopScreenSecurityController();
    final storage = InMemorySecureStorage();

    await tester.pumpWidget(_buildTestHarness(repo: repo, security: security, storage: storage));
    await tester.pumpAndSettle();

    // Forgot Password flow.
    await tester.ensureVisible(find.text('Forgot password?'));
    await tester.tap(find.text('Forgot password?'));
    await tester.pumpAndSettle();

    await tester.enterText(find.widgetWithText(TextFormField, 'School code'), 'SUNRISE');
    await tester.enterText(find.widgetWithText(TextFormField, 'Email address'), 'teacher@sunrise.edu');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Send reset instructions'));
    await tester.tap(find.widgetWithText(FilledButton, 'Send reset instructions'));
    await tester.pumpAndSettle();

    expect(find.text('Check your email'), findsOneWidget);

    // Navigate to ResetPasswordScreen -> acquires FLAG_SECURE.
    await tester.ensureVisible(find.text('Already have an email reset token?'));
    await tester.tap(find.text('Already have an email reset token?'));
    await tester.pumpAndSettle();
    expect(security.acquireCount, 1);

    await tester.enterText(
      find.widgetWithText(TextFormField, 'Reset token'),
      'reset_token_example_123456',
    );
    await tester.enterText(
      find.widgetWithText(TextFormField, 'New password'),
      'TeacherStrongPass!1',
    );
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Confirm password'),
      'TeacherStrongPass!1',
    );
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Update password'));
    await tester.tap(find.widgetWithText(FilledButton, 'Update password'));
    await tester.pumpAndSettle();
    expect(find.text('Password updated'), findsOneWidget);

    await tester.tap(find.widgetWithText(FilledButton, 'Back to sign in'));
    await tester.pumpAndSettle();
    expect(security.releaseCount, 1);

    // Redeem Assisted Reset Code flow -> acquires FLAG_SECURE.
    await tester.ensureVisible(find.text('Have a parent or school reset code?'));
    await tester.tap(find.text('Have a parent or school reset code?'));
    await tester.pumpAndSettle();
    expect(security.acquireCount, 2);

    await tester.enterText(find.widgetWithText(TextFormField, 'School code'), 'SUNRISE');
    await tester.enterText(find.widgetWithText(TextFormField, 'Admission number'), 'ADM-101');
    await tester.enterText(
      find.widgetWithText(TextFormField, '8-character reset code'),
      'WXYZ3456',
    );
    await tester.enterText(find.widgetWithText(TextFormField, 'New password'), 'StudentNew1');
    await tester.enterText(find.widgetWithText(TextFormField, 'Confirm password'), 'StudentNew1');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Update password'));
    await tester.tap(find.widgetWithText(FilledButton, 'Update password'));
    await tester.pumpAndSettle();
    expect(repo.lastRedeemAdm?.resetCode, 'WXYZ3456');
    expect(find.text('Password updated'), findsOneWidget);

    await tester.tap(find.widgetWithText(FilledButton, 'Back to sign in'));
    await tester.pumpAndSettle();
    expect(security.releaseCount, 2);

    // Accept Invite flow -> acquires FLAG_SECURE.
    await tester.ensureVisible(find.text('Have an invite token?'));
    await tester.tap(find.text('Have an invite token?'));
    await tester.pumpAndSettle();
    expect(security.acquireCount, 3);

    await tester.enterText(
      find.widgetWithText(TextFormField, 'Invitation token'),
      'invite_token_value_12345678',
    );
    await tester.enterText(find.widgetWithText(TextFormField, 'Full name'), 'Ananya Deshmukh');
    await tester.enterText(
      find.widgetWithText(TextFormField, 'New password'),
      'TeacherStrongPass!1',
    );
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Confirm password'),
      'TeacherStrongPass!1',
    );
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Accept invitation'));
    await tester.tap(find.widgetWithText(FilledButton, 'Accept invitation'));
    await tester.pumpAndSettle();
    expect(repo.lastInvite?.fullName, 'Ananya Deshmukh');
    expect(find.text('Account activated'), findsOneWidget);
  });
}
