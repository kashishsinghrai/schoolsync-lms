// Widget and route tests for Phase 6D Parent Fees, Concerns, Trust Dashboard, and Teacher SLAs.

import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/localization/dynamic_translator.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_trust_ops_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/parent/domain/trust_ops_models.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_trust_ops_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';
import 'package:schoolsync_mobile/routing/app_router.dart';
import 'package:schoolsync_mobile/shared/attachments/attachment_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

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

class _FakeParentBaseRepo implements ParentRepository {
  @override
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0}) async {
    return const ParentChildrenPage(
      children: [
        ParentChild(
          studentId: 'child-1',
          fullName: 'Aarav Patil',
          admissionNumber: 'SVM-8A-01',
          studentCardCode: 'SVM-AARAV-01',
          gradeLevel: 8,
          activated: true,
          relationshipType: 'MOTHER',
          consentSummary: ConsentSummary(
            dataProcessingGranted: true,
            attendanceCardGranted: true,
            communicationsGranted: true,
            hasActiveParentLink: true,
            anyParentRevokedDataProcessing: false,
            anyParentRevokedAttendanceCard: false,
          ),
        ),
        ParentChild(
          studentId: 'child-no-consent',
          fullName: 'Kavya Patil',
          admissionNumber: 'SVM-5A-09',
          studentCardCode: 'SVM-KAVYA-09',
          gradeLevel: 5,
          activated: true,
          relationshipType: 'MOTHER',
          consentSummary: ConsentSummary(
            dataProcessingGranted: false,
            attendanceCardGranted: false,
            communicationsGranted: true,
            hasActiveParentLink: true,
            anyParentRevokedDataProcessing: true,
            anyParentRevokedAttendanceCard: true,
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
    return const ParentChildAttendanceReport(
      studentId: 'child-1',
      fullName: 'Aarav Patil',
      admissionNumber: 'SVM-8A-01',
      studentCardCode: 'SVM-AARAV-01',
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-12-01',
      toDate: '2026-12-31',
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
        absentCount: 0,
      ),
      items: [],
      total: 0,
      limit: 31,
      offset: 0,
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeAttachmentRepo implements AttachmentRepository {
  String? lastFilename;

  @override
  Future<AttachmentUploadResult> uploadAttachment(PickedAttachmentBytes picked) async {
    lastFilename = picked.filename;
    return AttachmentUploadResult(
      storageKey: 'school-1/uploads/${picked.filename}',
      mimeType: picked.mimeType,
      sizeBytes: picked.bytes.length,
      originalFilename: picked.filename,
      downloadPath: '/api/v1/attachments/school-1/uploads/${picked.filename}',
    );
  }
}

class _FakeParentTrustOpsRepo implements ParentTrustOpsRepository {
  String? submittedAttachmentKey;
  String? submittedSubject;
  final List<ConcernSummaryItem> _extraConcerns = [];

  @override
  Future<ParentChildFeesSummary> fetchChildFees({required String studentId}) async {
    if (studentId == 'child-no-consent') {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Data processing consent required.',
      );
    }
    return ParentChildFeesSummary(
      studentId: studentId,
      fullName: 'Aarav Patil',
      className: 'Class 8',
      sectionName: 'A',
      totalDuePaise: 500000,
      totalPaidPaise: 1000000,
      paymentInstructions: 'Pay at the school accounts desk or via verified school UPI.',
      invoices: [
        ParentFeeInvoiceItem(
          id: 'inv-1',
          title: 'Term 2 Tuition',
          category: FeeCategory.tuition,
          amountPaise: 1500000,
          paidPaise: 1000000,
          balancePaise: 500000,
          dueDate: DateTime.utc(2026, 12, 30),
          status: InvoiceStatus.partial,
          payments: [
            FeePaymentReceiptItem(
              id: 'pmt-1',
              invoiceId: 'inv-1',
              studentId: studentId,
              amountPaise: 1000000,
              paymentMode: PaymentMode.upi,
              receiptNumber: 'REC-2026-0001',
              externalReference: 'UTR-998877',
              recordedByName: 'Meera Kulkarni',
              paidAt: DateTime.utc(2026, 12, 20, 10, 0),
              createdAt: DateTime.utc(2026, 12, 20, 10, 0),
            ),
          ],
        ),
      ],
    );
  }

  @override
  Future<FeePaymentReceiptDetail> fetchReceiptDetail({
    required String paymentId,
  }) async {
    return FeePaymentReceiptDetail(
      id: paymentId,
      receiptNumber: 'REC-2026-0001',
      schoolName: 'Saraswati Vidya Mandir',
      schoolCode: 'SVM-PUNE',
      invoiceId: 'inv-1',
      invoiceTitle: 'Term 2 Tuition',
      category: FeeCategory.tuition,
      studentId: 'child-1',
      studentName: 'Aarav Patil',
      admissionNumber: 'SVM-8A-01',
      className: 'Class 8',
      sectionName: 'A',
      amountPaise: 1000000,
      invoiceTotalPaise: 1500000,
      invoicePaidPaise: 1000000,
      balancePaise: 500000,
      paymentMode: PaymentMode.upi,
      externalReference: 'UTR-998877',
      recordedByName: 'Meera Kulkarni',
      paidAt: DateTime.utc(2026, 12, 20, 10, 0),
    );
  }

  @override
  Future<ConcernListResponse> fetchChildConcerns({
    required String studentId,
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  }) async {
    if (studentId == 'child-no-consent') {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Data processing consent required.',
      );
    }
    final all = [
      ConcernSummaryItem(
        id: 'con-1',
        ticketCode: 'CON-2026-0001',
        studentId: studentId,
        studentName: 'Aarav Patil',
        parentName: 'Sunita Patil',
        category: ConcernCategory.bus,
        subject: 'Morning pickup running late',
        status: ConcernStatus.inProgress,
        slaDueAt: DateTime.utc(2026, 12, 29, 10, 0),
        slaBreached: true,
        version: 2,
        createdAt: DateTime.utc(2026, 12, 28, 10, 0),
        updatedAt: DateTime.utc(2026, 12, 28, 12, 0),
      ),
      ..._extraConcerns,
    ];
    final filtered =
        status == null ? all : all.where((item) => item.status == status).toList();
    return ConcernListResponse(
      openCount: 0,
      inProgressCount: filtered.length,
      resolvedCount: 0,
      overdueSlaCount: 1,
      items: filtered,
      total: filtered.length,
    );
  }

  @override
  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId}) async {
    return ConcernDetailResponse(
      id: concernId,
      ticketCode: 'CON-2026-0001',
      studentId: 'child-1',
      studentName: 'Aarav Patil',
      parentName: 'Sunita Patil',
      category: ConcernCategory.bus,
      subject: 'Morning pickup running late',
      messageText: 'Bus 14 was delayed by 20 minutes.',
      status: ConcernStatus.inProgress,
      slaDueAt: DateTime.utc(2026, 12, 29, 10, 0),
      slaBreached: true,
      version: 2,
      createdAt: DateTime.utc(2026, 12, 28, 10, 0),
      updatedAt: DateTime.utc(2026, 12, 28, 12, 0),
      updates: [
        ConcernTimelineEntry(
          id: 'upd-1',
          actorName: 'Rohan Deshmukh',
          actorRole: 'TEACHER',
          statusSnapshot: ConcernStatus.inProgress,
          noteText: 'Coordinating with transport desk today.',
          createdAt: DateTime.utc(2026, 12, 28, 12, 0),
        ),
      ],
    );
  }

  @override
  Future<ConcernDetailResponse> createChildConcern({
    required String studentId,
    required ConcernCategory category,
    required String subject,
    required String messageText,
    String? attachmentKey,
  }) async {
    submittedSubject = subject;
    submittedAttachmentKey = attachmentKey;
    final item = ConcernSummaryItem(
      id: 'con-2',
      ticketCode: 'CON-2026-0002',
      studentId: studentId,
      studentName: 'Aarav Patil',
      parentName: 'Sunita Patil',
      category: category,
      subject: subject,
      status: ConcernStatus.open,
      slaDueAt: DateTime.utc(2026, 12, 31, 10, 0),
      slaBreached: false,
      version: 1,
      createdAt: DateTime.utc(2026, 12, 30, 10, 0),
      updatedAt: DateTime.utc(2026, 12, 30, 10, 0),
    );
    _extraConcerns.add(item);
    return ConcernDetailResponse(
      id: 'con-2',
      ticketCode: 'CON-2026-0002',
      studentId: studentId,
      studentName: 'Aarav Patil',
      parentName: 'Sunita Patil',
      category: category,
      subject: subject,
      messageText: messageText,
      status: ConcernStatus.open,
      slaDueAt: DateTime.utc(2026, 12, 31, 10, 0),
      slaBreached: false,
      version: 1,
      createdAt: DateTime.utc(2026, 12, 30, 10, 0),
      updatedAt: DateTime.utc(2026, 12, 30, 10, 0),
      updates: const [],
    );
  }

  @override
  Future<TrustDashboardScorecard> fetchTrustDashboard({required String studentId}) async {
    if (studentId == 'child-no-consent') {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Data processing consent required.',
      );
    }
    return const TrustDashboardScorecard(
      studentId: 'child-1',
      fullName: 'Aarav Patil',
      academicYearName: '2026-2027',
      metCount: 2,
      evaluatedCount: 3,
      summaryLabel: '2/3 Met',
      metrics: [
        TrustSlaMetricEvaluation(
          metricKey: 'doubt_turnaround',
          displayTitle: 'Student Doubts Answered Within 24h',
          targetLabel: '24h',
          actualLabel: '0/1 answered within 24h (0%)',
          compliancePercent: 0,
          sampleCount: 1,
          met: false,
          statusTag: TrustSlaStatusTag.delayed,
        ),
        TrustSlaMetricEvaluation(
          metricKey: 'attendance_sla',
          displayTitle: 'Daily Attendance Submitted',
          targetLabel: '90%',
          actualLabel: '5/5 days on time (100%)',
          compliancePercent: 100,
          sampleCount: 5,
          met: true,
          statusTag: TrustSlaStatusTag.met,
        ),
      ],
    );
  }
}

class _FakeTeacherBaseRepo implements TeacherRepository {
  @override
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  }) async =>
      const TeacherSectionListResult(items: [], total: 0, limit: 100, offset: 0);

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeTeacherTrustOpsRepo implements TeacherTrustOpsRepository {
  int? lastExpectedVersion;
  String? lastNoteText;

  @override
  Future<ConcernListResponse> fetchAssignedConcerns({
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  }) async {
    return ConcernListResponse(
      openCount: 1,
      inProgressCount: 0,
      resolvedCount: 0,
      overdueSlaCount: 0,
      items: [
        ConcernSummaryItem(
          id: 'con-t-1',
          ticketCode: 'CON-2026-0005',
          studentId: 'child-1',
          studentName: 'Aarav Patil',
          parentName: 'Sunita Patil',
          category: ConcernCategory.studies,
          subject: 'Extra practice worksheet request',
          status: ConcernStatus.open,
          slaDueAt: DateTime.utc(2026, 12, 31, 9, 0),
          slaBreached: false,
          version: 3,
          createdAt: DateTime.utc(2026, 12, 30, 9, 0),
          updatedAt: DateTime.utc(2026, 12, 30, 9, 0),
        ),
      ],
      total: 1,
    );
  }

  @override
  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId}) async {
    return ConcernDetailResponse(
      id: concernId,
      ticketCode: 'CON-2026-0005',
      studentId: 'child-1',
      studentName: 'Aarav Patil',
      parentName: 'Sunita Patil',
      category: ConcernCategory.studies,
      subject: 'Extra practice worksheet request',
      messageText: 'Could Aarav get additional algebra worksheets?',
      status: ConcernStatus.open,
      slaDueAt: DateTime.utc(2026, 12, 31, 9, 0),
      slaBreached: false,
      version: 3,
      createdAt: DateTime.utc(2026, 12, 30, 9, 0),
      updatedAt: DateTime.utc(2026, 12, 30, 9, 0),
      updates: const [],
    );
  }

  @override
  Future<ConcernDetailResponse> updateConcern({
    required String concernId,
    required int expectedVersion,
    ConcernStatus? status,
    String? noteText,
    String? resolutionSummary,
  }) async {
    lastExpectedVersion = expectedVersion;
    lastNoteText = noteText;
    return ConcernDetailResponse(
      id: concernId,
      ticketCode: 'CON-2026-0005',
      studentId: 'child-1',
      studentName: 'Aarav Patil',
      parentName: 'Sunita Patil',
      category: ConcernCategory.studies,
      subject: 'Extra practice worksheet request',
      messageText: 'Could Aarav get additional algebra worksheets?',
      status: status ?? ConcernStatus.resolved,
      slaDueAt: DateTime.utc(2026, 12, 31, 9, 0),
      slaBreached: false,
      resolutionSummary: resolutionSummary,
      version: expectedVersion + 1,
      createdAt: DateTime.utc(2026, 12, 30, 9, 0),
      updatedAt: DateTime.utc(2026, 12, 30, 10, 0),
      updates: const [],
    );
  }

  @override
  Future<TrustDashboardScorecard> fetchTeacherTrustSlas() async {
    return const TrustDashboardScorecard(
      academicYearName: '2026-2027',
      metCount: 1,
      evaluatedCount: 1,
      metrics: [
        TrustSlaMetricEvaluation(
          metricKey: 'concern_sla',
          displayTitle: 'Parent Concerns Addressed Within 24h',
          targetLabel: '24h',
          actualLabel: '1/1 responded on time (100%)',
          compliancePercent: 100,
          sampleCount: 1,
          met: true,
          statusTag: TrustSlaStatusTag.met,
        ),
      ],
    );
  }
}

class _StubTranslator implements DynamicTextTranslator {
  @override
  Future<String> translate(
    String text, {
    required String targetLanguageCode,
    String sourceLanguageCode = 'en',
  }) async {
    return '[Translated:$targetLanguageCode] $text';
  }
}

Widget _buildParentApp({
  required _FakeParentTrustOpsRepo trustRepo,
  _FakeAttachmentRepo? attachmentRepo,
  Future<PickedAttachmentBytes?> Function()? picker,
  DynamicTextTranslator? translator,
}) {
  return ProviderScope(
    overrides: [
      appConfigProvider.overrideWithValue(
        const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
      ),
      secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
      authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
      authControllerProvider.overrideWith(
        () => _TestAuthController(
          const AuthState.authenticated(
            user: AuthUser(
              id: 'p-1',
              schoolId: 's-1',
              role: UserRole.parent,
              fullName: 'Sunita Patil',
              mustChangePassword: false,
            ),
            school: AuthSchool(
              id: 's-1',
              name: 'Saraswati Vidya Mandir',
              code: 'SVM-PUNE',
              status: 'APPROVED',
            ),
          ),
        ),
      ),
      parentRepositoryProvider.overrideWithValue(_FakeParentBaseRepo()),
      parentTrustOpsRepositoryProvider.overrideWithValue(trustRepo),
      if (attachmentRepo != null)
        attachmentRepositoryProvider.overrideWithValue(attachmentRepo),
      if (picker != null) attachmentPickerProvider.overrideWithValue(picker),
      if (translator != null) dynamicTranslatorProvider.overrideWithValue(translator),
    ],
    child: const VidyaSetuApp(triggerInitialRestore: false),
  );
}

void main() {
  testWidgets(
    'Parent Fees & Receipts renders INR amounts, receipt modal, and enforces consent gate',
    (tester) async {
      final trustRepo = _FakeParentTrustOpsRepo();
      await tester.pumpWidget(_buildParentApp(trustRepo: trustRepo));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Fees & Receipts'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Fees & Receipts'));
      await tester.pumpAndSettle();

      expect(find.text('Term 2 Tuition'), findsOneWidget);
      expect(find.textContaining('₹5,000'), findsWidgets);
      expect(find.textContaining('Pay at the school accounts desk'), findsOneWidget);

      await tester.ensureVisible(find.textContaining('View Receipt'));
      await tester.pumpAndSettle();
      await tester.tap(find.textContaining('View Receipt'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Receipt number: REC-2026-0001'), findsOneWidget);
      await tester.tap(find.text('Close'));
      await tester.pumpAndSettle();

      // Switch to second child with revoked consent: expect gated notice.
      await tester.ensureVisible(find.byKey(const ValueKey('child-switch-child-no-consent')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('child-switch-child-no-consent')));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('Grant consent before viewing child fee records'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Parent Concerns raises ticket with image attachment and toggles translator in timeline',
    (tester) async {
      final trustRepo = _FakeParentTrustOpsRepo();
      final attachmentRepo = _FakeAttachmentRepo();
      await tester.pumpWidget(
        _buildParentApp(
          trustRepo: trustRepo,
          attachmentRepo: attachmentRepo,
          picker: () async => PickedAttachmentBytes(
            filename: 'bus_stop.png',
            mimeType: 'image/png',
            bytes: Uint8List.fromList([1, 2, 3, 4]),
          ),
          translator: _StubTranslator(),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Raise & Track Concern'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Raise & Track Concern'));
      await tester.pumpAndSettle();

      expect(find.text('Morning pickup running late'), findsOneWidget);
      expect(find.text('SLA Delayed'), findsOneWidget);

      await tester.tap(find.text('Morning pickup running late'));
      await tester.pumpAndSettle();
      expect(find.text('Coordinating with transport desk today.'), findsOneWidget);

      await tester.tap(find.text('Translate'));
      await tester.pumpAndSettle();
      expect(
        find.text('[Translated:en] Coordinating with transport desk today.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Close'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Raise Concern').last);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).at(0), 'Bus stop shelter');
      await tester.enterText(
        find.byType(TextField).at(1),
        'Please share updated route schedule.',
      );
      await tester.tap(find.text('Attach Image (PNG/JPEG)'));
      await tester.pumpAndSettle();
      expect(find.text('bus_stop.png'), findsOneWidget);

      await tester.tap(find.text('Raise Concern').last);
      await tester.pumpAndSettle();
      expect(trustRepo.submittedSubject, 'Bus stop shelter');
      expect(trustRepo.submittedAttachmentKey, 'school-1/uploads/bus_stop.png');
    },
  );

  testWidgets(
    'Parent Trust Dashboard renders unmet-first compliance scorecard',
    (tester) async {
      final trustRepo = _FakeParentTrustOpsRepo();
      await tester.pumpWidget(_buildParentApp(trustRepo: trustRepo));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Trust Dashboard'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Trust Dashboard'));
      await tester.pumpAndSettle();

      expect(find.text('2/3 Met'), findsOneWidget);
      expect(find.text('Student Doubts Answered Within 24h'), findsOneWidget);
      expect(find.text('Delayed'), findsOneWidget);
      expect(find.text('Met'), findsOneWidget);
    },
  );

  testWidgets(
    'Teacher Assigned Concerns loads queue, SLA card, and saves optimistic update',
    (tester) async {
      final teacherOpsRepo = _FakeTeacherTrustOpsRepo();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _TestAuthController(
                const AuthState.authenticated(
                  user: AuthUser(
                    id: 't-1',
                    schoolId: 's-1',
                    role: UserRole.teacher,
                    fullName: 'Rohan Deshmukh',
                    mustChangePassword: false,
                  ),
                  school: AuthSchool(
                    id: 's-1',
                    name: 'Saraswati Vidya Mandir',
                    code: 'SVM-PUNE',
                    status: 'APPROVED',
                  ),
                ),
              ),
            ),
            teacherRepositoryProvider.overrideWithValue(_FakeTeacherBaseRepo()),
            teacherTrustOpsRepositoryProvider.overrideWithValue(teacherOpsRepo),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Assigned Concerns & Trust SLAs'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Assigned Concerns & Trust SLAs'));
      await tester.pumpAndSettle();

      expect(find.text('Extra practice worksheet request'), findsOneWidget);
      expect(find.text('Parent Concerns Addressed Within 24h'), findsOneWidget);

      await tester.tap(find.text('Respond / Update'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).first, 'Shared practice sheet');
      await tester.tap(find.text('Save'));
      await tester.pumpAndSettle();

      expect(teacherOpsRepo.lastExpectedVersion, 3);
      expect(teacherOpsRepo.lastNoteText, 'Shared practice sheet');
    },
  );

  test('Phase 6D routes strictly enforce Parent and Teacher role guards', () {
    const studentAuth = AuthState.authenticated(
      user: AuthUser(
        id: 'st-1',
        schoolId: 's-1',
        role: UserRole.student,
        fullName: 'Student',
        mustChangePassword: false,
      ),
    );
    const teacherAuth = AuthState.authenticated(
      user: AuthUser(
        id: 't-1',
        schoolId: 's-1',
        role: UserRole.teacher,
        fullName: 'Teacher',
        mustChangePassword: false,
      ),
    );

    expect(
      evaluateRouteRedirect(authState: studentAuth, locationPath: '/parent/fees'),
      '/student/today',
    );
    expect(
      evaluateRouteRedirect(authState: studentAuth, locationPath: '/teacher/concerns'),
      '/student/today',
    );
    expect(
      evaluateRouteRedirect(authState: teacherAuth, locationPath: '/parent/trust'),
      '/teacher/today',
    );
    expect(
      evaluateRouteRedirect(authState: teacherAuth, locationPath: '/teacher/concerns'),
      isNull,
    );
  });
}
