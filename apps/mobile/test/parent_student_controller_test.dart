// Unit tests for Parent and Student controllers: child isolation, 93-day window, consent gates, and non-logging.

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/network/auth_interceptor.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/parent/application/parent_portal_controller.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/student/application/student_portal_controller.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

class _FakeParentRepository implements ParentRepository {
  ParentChildrenPage childrenPage = const ParentChildrenPage(
    children: [],
    total: 0,
    limit: 50,
    offset: 0,
  );
  Future<ParentChildAttendanceReport> Function({
    required String studentId,
    String? fromDate,
    String? toDate,
    int limit,
    int offset,
  })? onFetchAttendance;
  Future<ConsentHistoryReport> Function({required String studentId})? onFetchConsents;
  ConsentWriteResult Function(String studentId, ParentConsentDecisionPayload payload)?
      onRecordConsent;
  AssistedResetIssueResult Function(String studentId)? onIssueReset;

  int attendanceCalls = 0;
  final List<ParentConsentDecisionPayload> recordedConsentPayloads = [];

  @override
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0}) async {
    return childrenPage;
  }

  @override
  Future<ParentChildAttendanceReport> fetchChildAttendance({
    required String studentId,
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    attendanceCalls += 1;
    return onFetchAttendance!(
      studentId: studentId,
      fromDate: fromDate,
      toDate: toDate,
      limit: limit,
      offset: offset,
    );
  }

  @override
  Future<ConsentHistoryReport> fetchChildConsents({required String studentId}) async {
    return onFetchConsents!(studentId: studentId);
  }

  @override
  Future<ConsentWriteResult> recordChildConsent({
    required String studentId,
    required ParentConsentDecisionPayload payload,
  }) async {
    recordedConsentPayloads.add(payload);
    return onRecordConsent!(studentId, payload);
  }

  @override
  Future<AssistedResetIssueResult> issueAssistedReset({required String studentId}) async {
    return onIssueReset!(studentId);
  }
}

class _FakeStudentRepository implements StudentRepository {
  Future<StudentSelfAttendanceReport> Function({
    String? fromDate,
    String? toDate,
    int limit,
    int offset,
  })? onFetch;

  int calls = 0;

  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    calls += 1;
    return onFetch!(
      fromDate: fromDate,
      toDate: toDate,
      limit: limit,
      offset: offset,
    );
  }
}

class _ConsentBlockedHttpAdapter implements HttpClientAdapter {
  @override
  void close({bool force = false}) {}

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    final payload = jsonEncode({
      'success': false,
      'error': {
        'code': 'CONSENT_REQUIRED',
        'message': 'Parental DATA_PROCESSING consent is missing or revoked.',
        'details': null,
      },
      'request_id': 'req-consent-block',
    });
    return ResponseBody.fromString(
      payload,
      403,
      headers: {
        Headers.contentTypeHeader: ['application/json'],
      },
    );
  }
}

ParentChild _child(String id, String name, {bool dp = true, bool card = true}) {
  return ParentChild(
    studentId: id,
    fullName: name,
    admissionNumber: 'ADM-$id',
    studentCardCode: 'CARD-$id',
    gradeLevel: 6,
    activated: true,
    relationshipType: 'MOTHER',
    consentSummary: ConsentSummary(
      dataProcessingGranted: dp,
      attendanceCardGranted: card,
      communicationsGranted: true,
      hasActiveParentLink: true,
      anyParentRevokedDataProcessing: !dp,
      anyParentRevokedAttendanceCard: !card,
    ),
  );
}

ParentChildAttendanceReport _childAttendance(String id, String name) {
  return ParentChildAttendanceReport(
    studentId: id,
    fullName: name,
    admissionNumber: 'ADM-$id',
    studentCardCode: 'CARD-$id',
    gradeLevel: 6,
    schoolTimezone: 'Asia/Kolkata',
    fromDate: '2026-05-01',
    toDate: '2026-05-14',
    consentSummary: _child(id, name).consentSummary,
    summary: const PersonalAttendanceSummary(
      totalDays: 10,
      markedCount: 8,
      notMarkedCount: 2,
      presentCount: 6,
      absentCount: 2,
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
        wasCorrected: false,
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

void main() {
  group('Bounded attendance date validation', () {
    test('allows exactly 93 inclusive days and blocks 94 days or inverted bounds', () {
      final end = DateTime(2026, 5, 14);
      final validStart = end.subtract(const Duration(days: 92));
      expect(
        validateAttendanceDateWindow(
          fromDate: validStart,
          toDate: end,
          maxAllowedDate: end,
        ),
        isNull,
      );

      final tooOldStart = end.subtract(const Duration(days: 93));
      expect(
        validateAttendanceDateWindow(
          fromDate: tooOldStart,
          toDate: end,
          maxAllowedDate: end,
        ),
        'Choose 93 days or fewer in a single range.',
      );

      expect(
        validateAttendanceDateWindow(
          fromDate: end.add(const Duration(days: 1)),
          toDate: end,
          maxAllowedDate: end,
        ),
        contains('today'),
      );

      expect(
        validateAttendanceDateWindow(
          fromDate: end,
          toDate: validStart,
          maxAllowedDate: end,
        ),
        'Start date must be on or before the end date.',
      );
    });
  });

  group('ParentPortalController', () {
    test('discards stale child A async results when parent switches to child B mid-flight',
        () async {
      final slowChildAAttendance = Completer<ParentChildAttendanceReport>();
      final repo = _FakeParentRepository()
        ..childrenPage = ParentChildrenPage(
          children: [_child('c1', 'Rohan'), _child('c2', 'Meera')],
          total: 2,
          limit: 50,
          offset: 0,
        )
        ..onFetchAttendance = ({
          required studentId,
          fromDate,
          toDate,
          limit = 31,
          offset = 0,
        }) {
          if (studentId == 'c1') {
            return slowChildAAttendance.future;
          }
          return Future.value(_childAttendance('c2', 'Meera'));
        }
        ..onFetchConsents = ({required studentId}) async => ConsentHistoryReport(
              studentId: studentId,
              summary: _child(studentId, studentId).consentSummary,
              records: const [],
            );

      final controller = ParentPortalController(repo);
      final initialFuture = controller.loadInitial();
      await Future<void>.delayed(Duration.zero);

      await controller.selectChild('c2');
      expect(controller.state.selectedChildId, 'c2');
      expect(controller.state.attendanceReport?.fullName, 'Meera');

      // Complete stale Child A request after Child B already loaded.
      slowChildAAttendance.complete(_childAttendance('c1', 'Rohan'));
      await initialFuture;

      expect(controller.state.selectedChildId, 'c2');
      expect(controller.state.attendanceReport?.fullName, 'Meera');
    });

    test('blocks >93-day query before hitting API and submits consent with MOBILE_APP channel',
        () async {
      final repo = _FakeParentRepository();
      repo.childrenPage = ParentChildrenPage(
        children: [_child('c1', 'Rohan')],
        total: 1,
        limit: 50,
        offset: 0,
      );
      repo.onFetchAttendance = ({
        required studentId,
        fromDate,
        toDate,
        limit = 31,
        offset = 0,
      }) async =>
          _childAttendance('c1', 'Rohan');
      repo.onFetchConsents = ({required studentId}) async => ConsentHistoryReport(
            studentId: 'c1',
            summary: _child('c1', 'Rohan').consentSummary,
            records: const [],
          );
      repo.onRecordConsent = (studentId, payload) => ConsentWriteResult(
            record: ConsentRecord(
              id: 'rec-1',
              schoolId: 's1',
              parentId: 'p1',
              studentId: studentId,
              consentType: payload.consentType,
              consentVersion: payload.consentVersion,
              status: payload.status,
              capturedVia: ConsentCaptureChannel.mobileApp,
              recordedById: 'p1',
              createdAt: DateTime.utc(2026, 5, 14, 9, 0),
            ),
            summary: _child(studentId, 'Rohan', dp: false).consentSummary,
          );
      repo.onIssueReset = (studentId) => AssistedResetIssueResult(
            studentId: studentId,
            resetCode: 'ABC9K2M4',
            expiresAt: DateTime.utc(2026, 5, 14, 12, 0),
            revokedSessions: 2,
            deliveryChannel: 'IN_PERSON_ASSISTED',
          );

      final controller = ParentPortalController(repo);
      await controller.loadInitial();
      final baselineCalls = repo.attendanceCalls;

      await controller.applyAttendanceDateRange(
        fromDate: DateTime(2026, 1, 1),
        toDate: DateTime(2026, 5, 14),
      );
      expect(repo.attendanceCalls, baselineCalls);
      expect(controller.state.attendanceError, 'Choose 93 days or fewer in a single range.');

      final saved = await controller.submitConsentDecision(
        consentType: ConsentType.dataProcessing,
        status: ConsentStatus.revoked,
      );
      expect(saved, isTrue);
      expect(repo.recordedConsentPayloads.single.toJson()['captured_via'], 'MOBILE_APP');
      expect(controller.state.effectiveConsentSummary?.dataProcessingGranted, isFalse);

      final slip = await controller.issueChildResetCode();
      expect(slip?.resetCode, 'ABC9K2M4');
      expect(slip.toString(), isNot(contains('ABC9K2M4')));
    });
  });

  group('StudentPortalController and consent gate', () {
    test('separates NOT_MARKED from ABSENT and surfaces CONSENT_REQUIRED errors cleanly',
        () async {
      final repo = _FakeStudentRepository()
        ..onFetch = ({fromDate, toDate, limit = 31, offset = 0}) async {
          if (offset == 0) {
            return StudentSelfAttendanceReport(
              studentId: 'st-1',
              fullName: 'Aarav Sharma',
              admissionNumber: 'ADM-2026-001',
              studentCardCode: 'SSC-8A-1042',
              gradeLevel: 8,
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
              items: const [
                PersonalAttendanceEntry(
                  attendanceDate: '2026-05-14',
                  markingStatus: 'NOT_MARKED',
                  className: 'Class 8',
                  gradeLevel: 8,
                  sectionName: 'A',
                  academicYearName: '2026-27',
                  wasCorrected: false,
                ),
              ],
              total: 2,
              limit: 1,
              offset: 0,
            );
          }
          throw const ApiError(
            statusCode: 403,
            code: 'CONSENT_REQUIRED',
            message: 'Parental consent missing.',
          );
        };

      final controller = StudentPortalController(repo);
      await controller.loadAttendance();
      expect(controller.state.report?.summary.notMarkedCount, 1);
      expect(controller.state.report?.summary.absentCount, 0);
      expect(controller.state.hasMore, isTrue);

      await controller.loadMore();
      expect(controller.state.isConsentBlocked, isTrue);
    });

    test('DioStudentRepository triggers token wipe via AuthSessionCoordinator on 403 CONSENT_REQUIRED',
        () async {
      final tokenStore = TokenStore(InMemorySecureStorage());
      await tokenStore.saveSession(
        accessToken: 'student-access-jwt',
        expiresInSeconds: 900,
        refreshToken: 'student-refresh-secret',
      );

      String? invalidatedCode;
      final apiDio = Dio(BaseOptions(baseUrl: 'https://api.example.com'))
        ..httpClientAdapter = _ConsentBlockedHttpAdapter();
      final retryDio = Dio(BaseOptions(baseUrl: 'https://api.example.com'));
      final coordinator = AuthSessionCoordinator(
        tokenStore: tokenStore,
        refreshDio: retryDio,
        retryDio: retryDio,
        onSessionInvalidated: (code, _, _) => invalidatedCode = code,
      );
      apiDio.interceptors.add(coordinator);

      final repo = DioStudentRepository(apiDio);
      await expectLater(
        () => repo.fetchSelfAttendance(),
        throwsA(isA<ApiError>().having((e) => e.code, 'code', 'CONSENT_REQUIRED')),
      );

      expect(invalidatedCode, 'CONSENT_REQUIRED');
      expect(tokenStore.accessToken, isNull);
      expect(await tokenStore.readRefreshToken(), isNull);
    });
  });
}
