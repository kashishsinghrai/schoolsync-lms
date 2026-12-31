// Unit and widget tests for extensible LocaleRegistry, SharedPreferences persistence, and live UI switching.

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/localization/locale_controller.dart';
import 'package:schoolsync_mobile/core/localization/locale_registry.dart';
import 'package:schoolsync_mobile/core/security/screen_security.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/l10n/app_localizations.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _TestAuthController extends AuthController {
  _TestAuthController(this._initial);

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

class _SlowLocaleStore implements LocalePreferenceStore {
  final Completer<String?> readCompleter = Completer<String?>();
  String? written;

  @override
  Future<String?> readPreferredLocaleCode() => readCompleter.future;

  @override
  Future<void> writePreferredLocaleCode(String languageCode) async {
    written = languageCode;
  }
}

class _I18nFakeParentRepo implements ParentRepository {
  static const _summary = ConsentSummary(
    dataProcessingGranted: true,
    attendanceCardGranted: true,
    communicationsGranted: true,
    hasActiveParentLink: true,
    anyParentRevokedDataProcessing: false,
    anyParentRevokedAttendanceCard: false,
  );

  @override
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0}) async {
    return const ParentChildrenPage(
      children: [
        ParentChild(
          studentId: 'child-1',
          fullName: 'Rohan Sharma',
          admissionNumber: 'ADM-101',
          studentCardCode: 'CARD-ROHAN-01',
          gradeLevel: 6,
          activated: true,
          relationshipType: 'MOTHER',
          consentSummary: _summary,
        ),
      ],
      total: 1,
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
    return const ParentChildAttendanceReport(
      studentId: 'child-1',
      fullName: 'Rohan Sharma',
      admissionNumber: 'ADM-101',
      studentCardCode: 'CARD-ROHAN-01',
      gradeLevel: 6,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-12-01',
      toDate: '2026-12-29',
      consentSummary: _summary,
      summary: PersonalAttendanceSummary(
        totalDays: 2,
        markedCount: 1,
        notMarkedCount: 1,
        presentCount: 1,
      ),
      items: [
        PersonalAttendanceEntry(
          attendanceDate: '2026-12-29',
          markingStatus: 'MARKED',
          status: AttendanceStatus.present,
          captureMode: AttendanceCaptureMode.cardScan,
          consentState: AttendanceConsentState.granted,
          className: 'Class 6',
          gradeLevel: 6,
          sectionName: 'A',
          academicYearName: '2026-27',
          wasCorrected: false,
        ),
      ],
      total: 1,
      limit: 31,
      offset: 0,
    );
  }

  @override
  Future<ConsentHistoryReport> fetchChildConsents({required String studentId}) async {
    return const ConsentHistoryReport(
      studentId: 'child-1',
      summary: _summary,
      records: [],
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _I18nFakeStudentRepo implements StudentRepository {
  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    return const StudentSelfAttendanceReport(
      studentId: 'stu-1',
      fullName: 'Aarav Sharma',
      admissionNumber: 'ADM-201',
      studentCardCode: 'CARD-AARAV-01',
      gradeLevel: 8,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-12-01',
      toDate: '2026-12-29',
      summary: PersonalAttendanceSummary(
        totalDays: 1,
        markedCount: 1,
        presentCount: 1,
      ),
      items: [
        PersonalAttendanceEntry(
          attendanceDate: '2026-12-29',
          markingStatus: 'MARKED',
          status: AttendanceStatus.present,
          captureMode: AttendanceCaptureMode.roster,
          consentState: AttendanceConsentState.granted,
          className: 'Class 8',
          gradeLevel: 8,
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
}

Widget _buildApp({required AuthState authState}) {
  return ProviderScope(
    overrides: [
      appConfigProvider.overrideWithValue(
        const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
      ),
      secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
      authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
      screenSecurityProvider.overrideWithValue(NoopScreenSecurityController()),
      parentRepositoryProvider.overrideWithValue(_I18nFakeParentRepo()),
      studentRepositoryProvider.overrideWithValue(_I18nFakeStudentRepo()),
      authControllerProvider.overrideWith(() => _TestAuthController(authState)),
    ],
    child: const VidyaSetuApp(triggerInitialRestore: false),
  );
}

void main() {
  group('LocaleRegistry and LocaleController', () {
    test('resolves registered locales cleanly and falls back to English for unknown codes', () {
      expect(LocaleRegistry.resolve(null).languageCode, 'en');
      expect(LocaleRegistry.resolve('').languageCode, 'en');
      expect(LocaleRegistry.resolve('unknown_XX').languageCode, 'en');

      final hindi = LocaleRegistry.resolve('hi-IN');
      expect(hindi.languageCode, 'hi');
      expect(hindi.primaryFontFamily, 'NotoSansDevanagari');
      expect(AppLocalizations.delegate.isSupported(hindi.locale), isTrue);

      final marathi = LocaleRegistry.resolve('MR');
      expect(marathi.languageCode, 'mr');
      expect(marathi.primaryFontFamily, 'NotoSansDevanagari');
      expect(AppLocalizations.delegate.isSupported(marathi.locale), isTrue);
    });

    test('persists selection and ignores slow startup read after explicit choice', () async {
      final store = _SlowLocaleStore();
      final controller = LocaleController(store);

      final startupRead = controller.loadSavedLocale();
      await controller.selectLanguage('mr');
      expect(controller.state.languageCode, 'mr');
      expect(store.written, 'mr');

      store.readCompleter.complete('hi');
      await startupRead;
      expect(controller.state.languageCode, 'mr');
    });
  });

  group('Multi-language UI and persistence across rebuilds', () {
    setUp(() {
      SharedPreferences.setMockInitialValues({});
    });

    testWidgets('switches language from Login screen and persists to SharedPreferences',
        (tester) async {
      await tester.pumpWidget(
        _buildApp(authState: const AuthState.unauthenticated()),
      );
      await tester.pumpAndSettle();

      expect(find.text('Sign in to VidyaSetu'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('language-selector-dropdown')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('हिन्दी').last);
      await tester.pumpAndSettle();

      expect(find.text('विद्यासेतु में साइन इन करें'), findsOneWidget);

      // Rebuild fresh widget tree cleanly to prove SharedPreferences restores Hindi.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(
        _buildApp(authState: const AuthState.unauthenticated()),
      );
      await tester.pumpAndSettle();

      expect(find.text('विद्यासेतु में साइन इन करें'), findsOneWidget);
    });

    testWidgets(
        'translates Parent portals live between English, Marathi, and Hindi and persists across rebuilds',
        (tester) async {
      const parentAuth = AuthState.authenticated(
        user: AuthUser(
          id: 'p-1',
          schoolId: 's-1',
          role: UserRole.parent,
          fullName: 'Priya Sharma',
          email: 'priya@family.test',
          mustChangePassword: false,
        ),
        school: AuthSchool(
          id: 's-1',
          name: 'Sunrise Public School',
          code: 'SUNRISE',
          status: 'APPROVED',
        ),
      );

      await tester.pumpWidget(_buildApp(authState: parentAuth));
      await tester.pumpAndSettle();

      expect(find.text('Home'), findsOneWidget);
      expect(find.text('Account'), findsOneWidget);

      await tester.tap(find.text('Account'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('language-chip-mr')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('language-chip-mr')));
      await tester.pumpAndSettle();

      expect(find.text('मुख्यपृष्ठ'), findsOneWidget);
      expect(find.text('उपस्थिती'), findsOneWidget);
      expect(find.text('संमती'), findsOneWidget);
      expect(find.text('खाते'), findsWidgets);

      // Rebuild widget tree from scratch to simulate app restart under persisted Marathi preference.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(_buildApp(authState: parentAuth));
      await tester.pumpAndSettle();

      expect(find.text('मुख्यपृष्ठ'), findsOneWidget);
      await tester.tap(find.text('उपस्थिती'));
      await tester.pumpAndSettle();
      expect(find.text('मुलाची उपस्थिती'), findsOneWidget);

      await tester.tap(find.text('संमती'));
      await tester.pumpAndSettle();
      expect(find.text('संमती आणि प्रवेश'), findsOneWidget);

      // Switch to Hindi inside Account and verify Parent tabs switch live.
      await tester.tap(find.text('खाते'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const ValueKey('language-chip-hi')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('language-chip-hi')));
      await tester.pumpAndSettle();

      expect(find.text('होम'), findsOneWidget);
      expect(find.text('उपस्थिति'), findsOneWidget);
      expect(find.text('सहमति'), findsOneWidget);
      expect(find.text('खाता'), findsWidgets);

      // Check Student portal uses persisted Hindi locale cleanly too.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(
        _buildApp(
          authState: const AuthState.authenticated(
            user: AuthUser(
              id: 'stu-1',
              schoolId: 's-1',
              role: UserRole.student,
              fullName: 'Aarav Sharma',
              mustChangePassword: false,
            ),
            school: AuthSchool(
              id: 's-1',
              name: 'Sunrise Public School',
              code: 'SUNRISE',
              status: 'APPROVED',
            ),
            studentProfile: StudentProfileSummary(
              admissionNumber: 'ADM-201',
              studentCardCode: 'CARD-AARAV-01',
              gradeLevel: 8,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('विद्यार्थी पहचान'), findsOneWidget);
      expect(find.text('प्लैटिनम विद्यार्थी पास'), findsOneWidget);
      expect(find.text('CARD-AARAV-01'), findsOneWidget);
      await tester.tap(find.text('उपस्थिति'));
      await tester.pumpAndSettle();
      expect(find.text('मेरी उपस्थिति'), findsWidgets);
    });
  });
}
