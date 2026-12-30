// Unit and widget tests for PR 6B Teacher Homework/Doubts, Student Homework/Doubts, Consent Gate, and Parent view.

import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/parent/application/parent_academics_controller.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_academics_models.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/student/data/student_homework_doubts_repository.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_homework_doubts_models.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/features/teacher/data/syllabus_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_homework_doubts_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/homework_doubts_models.dart';
import 'package:schoolsync_mobile/features/teacher/domain/syllabus_models.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';
import 'package:schoolsync_mobile/l10n/app_localizations.dart';
import 'package:schoolsync_mobile/shared/attachments/attachment_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

class _FixedAuthController extends AuthController {
  _FixedAuthController(this._fixedState);

  final AuthState _fixedState;

  @override
  AuthState build() {
    super.build();
    return _fixedState;
  }
}

class _DummyAuthRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeAttachmentRepo implements AttachmentRepository {
  int uploadCalls = 0;

  @override
  Future<AttachmentUploadResult> uploadAttachment(PickedAttachmentBytes picked) async {
    uploadCalls += 1;
    return AttachmentUploadResult(
      storageKey: 'schools/s1/users/u1/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.pdf',
      mimeType: picked.mimeType,
      sizeBytes: picked.bytes.length,
      originalFilename: picked.filename,
      downloadPath: '/api/v1/attachments/content/schools/s1/users/u1/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.pdf',
    );
  }
}

class _FakeTeacherRepo implements TeacherRepository {
  @override
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  }) async {
    return TeacherSectionListResult(
      items: [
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
          roomLabel: 'Room 101',
          sectionIsActive: true,
          assignmentRole: TeacherAssignmentRole.classTeacher,
          assignedAt: DateTime.utc(2026, 4, 1),
        ),
      ],
      total: 1,
      limit: 100,
      offset: 0,
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeTeacherSyllabusRepo implements TeacherSyllabusRepository {
  @override
  Future<List<TeacherSyllabusAssignment>> listAssignments() async => const [
        TeacherSyllabusAssignment(
          sectionId: 'sec-1',
          className: 'Class 8',
          gradeLevel: 8,
          sectionName: 'A',
          academicYearId: 'ay-1',
          academicYearName: '2026-2027',
          subjectId: 'subj-1',
          subjectCode: 'MATH',
          subjectName: 'Mathematics',
          weeklyPeriods: 6,
          isClassTeacher: true,
        ),
      ];

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeTeacherHwDoubtsRepo implements TeacherHomeworkDoubtsRepository {
  int reminderCalls = 0;
  int gradedScore = 0;
  bool draftGenerated = false;
  bool replySent = false;
  bool resolved = false;
  bool lastReplyUsedAiDraft = false;

  @override
  Future<List<TeacherHomeworkItem>> fetchSectionHomework({
    required String sectionId,
    String? subjectId,
  }) async {
    return [
      TeacherHomeworkItem(
        id: 'hw-1',
        sectionId: 'sec-1',
        className: 'Class 8',
        sectionName: 'A',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: 'Fractions Worksheet 1',
        instructions: 'Solve exercises 1 to 10 neatly.',
        dueAt: DateTime.utc(2026, 12, 31),
        maxMarks: 20,
        status: HomeworkLifecycleStatus.published,
        attachments: const [],
        submittedCount: 1,
        gradedCount: gradedScore > 0 ? 1 : 0,
        totalEnrolled: 2,
      ),
    ];
  }

  @override
  Future<TeacherHomeworkItem> createHomework({
    required String sectionId,
    required String subjectId,
    String? topicId,
    required String title,
    required String instructions,
    required DateTime dueAt,
    int? maxMarks,
    HomeworkLifecycleStatus status = HomeworkLifecycleStatus.published,
    List<String> attachmentKeys = const [],
  }) async {
    return (await fetchSectionHomework(sectionId: sectionId)).first;
  }

  @override
  Future<TeacherHomeworkSubmissionsPage> fetchHomeworkSubmissions({
    required String homeworkId,
  }) async {
    final hw = (await fetchSectionHomework(sectionId: 'sec-1')).first;
    return TeacherHomeworkSubmissionsPage(
      homework: hw,
      items: [
        TeacherHomeworkRosterStudent(
          submissionId: 'sub-1',
          studentId: 'stu-1',
          studentName: 'Aarav Kulkarni',
          rollNumber: 1,
          admissionNumber: 'ADM-001',
          status: gradedScore > 0
              ? HomeworkSubmissionState.graded
              : HomeworkSubmissionState.submitted,
          submissionText: 'Attached workings PDF.',
          attachments: const [],
          submittedAt: DateTime.utc(2026, 12, 29),
          score: gradedScore > 0 ? gradedScore : null,
        ),
        const TeacherHomeworkRosterStudent(
          submissionId: null,
          studentId: 'stu-2',
          studentName: 'Diya Joshi',
          rollNumber: 2,
          admissionNumber: 'ADM-002',
          status: HomeworkSubmissionState.pending,
          attachments: [],
        ),
      ],
      total: 2,
    );
  }

  @override
  Future<TeacherHomeworkRosterStudent> gradeSubmission({
    required String submissionId,
    String status = 'GRADED',
    int? score,
    String? teacherFeedback,
  }) async {
    gradedScore = score ?? 0;
    return TeacherHomeworkRosterStudent(
      submissionId: submissionId,
      studentId: 'stu-1',
      studentName: 'Aarav Kulkarni',
      rollNumber: 1,
      admissionNumber: 'ADM-001',
      status: HomeworkSubmissionState.graded,
      attachments: const [],
      score: gradedScore,
      teacherFeedback: teacherFeedback,
    );
  }

  @override
  Future<DateTime> sendHomeworkReminder({
    required String homeworkId,
    required String studentId,
  }) async {
    reminderCalls += 1;
    return DateTime.utc(2026, 12, 30);
  }

  @override
  Future<List<TeacherDoubtItem>> listTeacherDoubts({
    DoubtThreadStatus? status,
    String? sectionId,
    String? subjectId,
  }) async {
    final currentStatus = resolved
        ? DoubtThreadStatus.resolved
        : replySent
            ? DoubtThreadStatus.answered
            : DoubtThreadStatus.open;
    if (status != null && status != currentStatus) {
      return const [];
    }
    return [
      TeacherDoubtItem(
        id: 'doubt-1',
        sectionId: 'sec-1',
        className: 'Class 8',
        sectionName: 'A',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        studentId: 'stu-1',
        studentName: 'Aarav Kulkarni',
        title: 'Negative sign flip in inequality',
        status: currentStatus,
        aiDraftSuggestion: draftGenerated
            ? 'Dividing both sides by a negative flips order.'
            : null,
        messageCount: replySent ? 2 : 1,
        messages: [
          PublicDoubtMessage(
            id: 'm1',
            threadId: 'doubt-1',
            senderUserId: 'stu-1',
            senderName: 'Aarav Kulkarni',
            senderRole: 'STUDENT',
            body: 'Why does dividing by -2 reverse > to <?',
            attachments: const [],
            aiAssistedDraft: false,
            humanVerified: true,
            createdAt: DateTime.utc(2026, 12, 30, 8),
          ),
        ],
        createdAt: DateTime.utc(2026, 12, 30, 8),
        updatedAt: DateTime.utc(2026, 12, 30, 9),
      ),
    ];
  }

  @override
  Future<TeacherDoubtAiDraft> generateDoubtAiDraft({required String threadId}) async {
    draftGenerated = true;
    return TeacherDoubtAiDraft(
      threadId: threadId,
      draftAnswer: 'Dividing both sides by a negative flips order.',
      explanationSteps: const ['Test -4 < -2 and multiply both sides by -1.'],
      combinedDraftText: 'Dividing both sides by a negative flips order.',
      piiStrippedFields: 2,
      generatedAt: DateTime.utc(2026, 12, 30, 9),
    );
  }

  @override
  Future<TeacherDoubtItem> replyToDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
    bool aiAssistedDraft = false,
    bool markAnswered = true,
  }) async {
    replySent = true;
    lastReplyUsedAiDraft = aiAssistedDraft;
    return (await listTeacherDoubts()).first;
  }

  @override
  Future<TeacherDoubtItem> resolveDoubt({required String threadId}) async {
    resolved = true;
    return (await listTeacherDoubts()).first;
  }
}

class _FakeStudentRepo implements StudentRepository {
  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    return const StudentSelfAttendanceReport(
      studentId: 'stu-1',
      fullName: 'Aarav Kulkarni',
      admissionNumber: 'ADM-001',
      studentCardCode: 'SS-TEST-001',
      gradeLevel: 8,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-10-01',
      toDate: '2026-10-31',
      summary: PersonalAttendanceSummary(
        totalDays: 1,
        markedCount: 1,
        presentCount: 1,
        absentCount: 0,
        lateCount: 0,
        halfDayCount: 0,
        excusedCount: 0,
        notMarkedCount: 0,
        consentPendingCount: 0,
      ),
      items: [],
      total: 0,
      limit: 31,
      offset: 0,
    );
  }
}

class _FakeStudentHwDoubtsRepo implements StudentHomeworkDoubtsRepository {
  _FakeStudentHwDoubtsRepo({this.consentBlocked = false});

  final bool consentBlocked;
  String? submittedText;
  List<String> submittedKeys = const [];
  String? askedTitle;

  void _checkConsent() {
    if (consentBlocked) {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Parental data processing consent is missing or revoked.',
      );
    }
  }

  @override
  Future<List<StudentSectionSubject>> fetchSubjects() async {
    _checkConsent();
    return const [
      StudentSectionSubject(
        subjectId: 'subj-1',
        subjectCode: 'MATH',
        subjectName: 'Mathematics',
        teacherName: 'Rohan Deshmukh',
      ),
    ];
  }

  @override
  Future<List<StudentHomeworkTask>> fetchHomework({String? subjectId}) async {
    _checkConsent();
    return [
      StudentHomeworkTask(
        homeworkId: 'hw-1',
        sectionId: 'sec-1',
        className: 'Class 8',
        sectionName: 'A',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: 'Fractions Worksheet 1',
        instructions: 'Complete questions 1-5.',
        dueAt: DateTime.utc(2026, 12, 31),
        maxMarks: 10,
        status: HomeworkLifecycleStatus.published,
        attachments: const [],
        mySubmission: submittedText == null
            ? null
            : StudentHomeworkSubmissionView(
                submissionId: 'sub-1',
                status: HomeworkSubmissionState.submitted,
                submissionText: submittedText,
                attachments: const [],
                submittedAt: DateTime.utc(2026, 12, 30),
              ),
        isOverdue: false,
      ),
    ];
  }

  @override
  Future<StudentHomeworkSubmissionView> submitHomework({
    required String homeworkId,
    String? submissionText,
    List<String> attachmentKeys = const [],
  }) async {
    _checkConsent();
    submittedText = submissionText;
    submittedKeys = attachmentKeys;
    return StudentHomeworkSubmissionView(
      submissionId: 'sub-1',
      status: HomeworkSubmissionState.submitted,
      submissionText: submissionText,
      attachments: const [],
      submittedAt: DateTime.utc(2026, 12, 30),
    );
  }

  @override
  Future<List<StudentDoubtSummary>> listDoubts({DoubtThreadStatus? status}) async {
    _checkConsent();
    if (askedTitle == null) {
      return const [];
    }
    return [
      StudentDoubtSummary(
        id: 'doubt-1',
        sectionId: 'sec-1',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: askedTitle!,
        status: DoubtThreadStatus.open,
        messageCount: 1,
        createdAt: DateTime.utc(2026, 12, 30),
        updatedAt: DateTime.utc(2026, 12, 30),
      ),
    ];
  }

  @override
  Future<StudentDoubtDetail> fetchDoubtDetail({required String threadId}) async {
    _checkConsent();
    return StudentDoubtDetail(
      thread: StudentDoubtSummary(
        id: threadId,
        sectionId: 'sec-1',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: askedTitle ?? 'Fractions sign',
        status: DoubtThreadStatus.open,
        messageCount: 1,
        createdAt: DateTime.utc(2026, 12, 30),
        updatedAt: DateTime.utc(2026, 12, 30),
      ),
      messages: [
        PublicDoubtMessage(
          id: 'm1',
          threadId: threadId,
          senderUserId: 'stu-1',
          senderName: 'Aarav Kulkarni',
          senderRole: 'STUDENT',
          body: 'Why do signs reverse?',
          attachments: const [],
          aiAssistedDraft: false,
          humanVerified: true,
          createdAt: DateTime.utc(2026, 12, 30),
        ),
      ],
    );
  }

  @override
  Future<StudentDoubtDetail> createDoubt({
    required String subjectId,
    String? chapterId,
    String? topicId,
    required String title,
    required String body,
    List<String> attachmentKeys = const [],
  }) async {
    _checkConsent();
    askedTitle = title;
    return fetchDoubtDetail(threadId: 'doubt-1');
  }

  @override
  Future<StudentDoubtDetail> replyDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
  }) async =>
      fetchDoubtDetail(threadId: threadId);

  @override
  Future<StudentDoubtDetail> resolveDoubt({required String threadId}) async =>
      fetchDoubtDetail(threadId: threadId);
}

class _FakeParentRepo implements ParentRepository {
  @override
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0}) async {
    return const ParentChildrenPage(
      children: [
        ParentChild(
          studentId: 'stu-1',
          fullName: 'Aarav Kulkarni',
          admissionNumber: 'ADM-001',
          studentCardCode: 'SS-TEST-001',
          gradeLevel: 8,
          activated: true,
          relationshipType: 'MOTHER',
          consentSummary: ConsentSummary(
            dataProcessingGranted: true,
            attendanceCardGranted: true,
            communicationsGranted: false,
            hasActiveParentLink: true,
            anyParentRevokedDataProcessing: false,
            anyParentRevokedAttendanceCard: false,
          ),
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
      studentId: 'stu-1',
      fullName: 'Aarav Kulkarni',
      admissionNumber: 'ADM-001',
      studentCardCode: 'SS-TEST-001',
      gradeLevel: 8,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-10-01',
      toDate: '2026-10-31',
      consentSummary: ConsentSummary(
        dataProcessingGranted: true,
        attendanceCardGranted: true,
        communicationsGranted: false,
        hasActiveParentLink: true,
        anyParentRevokedDataProcessing: false,
        anyParentRevokedAttendanceCard: false,
      ),
      summary: PersonalAttendanceSummary(
        totalDays: 1,
        markedCount: 1,
        presentCount: 1,
        absentCount: 0,
        lateCount: 0,
        halfDayCount: 0,
        excusedCount: 0,
        notMarkedCount: 0,
        consentPendingCount: 0,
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

class _FakeParentAcadRepo implements ParentAcademicsRepository {
  @override
  Future<ParentChildAcademics> fetchChildAcademics({required String studentId}) async {
    return ParentChildAcademics(
      studentId: studentId,
      fullName: 'Aarav Kulkarni',
      className: 'Class 8',
      sectionName: 'A',
      homeworkItems: [
        StudentHomeworkTask(
          homeworkId: 'hw-1',
          sectionId: 'sec-1',
          className: 'Class 8',
          sectionName: 'A',
          subjectId: 'subj-1',
          subjectName: 'Mathematics',
          title: 'Fractions Worksheet 1',
          instructions: 'Complete 1-10.',
          dueAt: DateTime.utc(2026, 12, 31),
          maxMarks: 20,
          status: HomeworkLifecycleStatus.published,
          attachments: const [],
          mySubmission: StudentHomeworkSubmissionView(
            submissionId: 'sub-1',
            status: HomeworkSubmissionState.graded,
            attachments: const [],
            submittedAt: DateTime.utc(2026, 12, 29),
            score: 18,
            teacherFeedback: 'Good work',
          ),
          isOverdue: false,
        ),
      ],
      doubtSummary: const ParentDoubtOverview(
        totalThreads: 2,
        openCount: 1,
        answeredCount: 1,
        resolvedCount: 0,
        recentThreads: [],
      ),
      quizzesAvailable: false,
    );
  }
}

AuthState _authForRole(UserRole role) {
  return AuthState.authenticated(
    user: AuthUser(
      id: role == UserRole.teacher
          ? 't-1'
          : role == UserRole.parent
              ? 'p-1'
              : 'stu-1',
      role: role,
      fullName: role == UserRole.teacher
          ? 'Rohan Deshmukh'
          : role == UserRole.parent
              ? 'Meera Kulkarni'
              : 'Aarav Kulkarni',
      email: 'user@school.test',
      schoolId: 's-1',
      mustChangePassword: false,
    ),
    school: const AuthSchool(
      id: 's-1',
      name: 'VidyaSetu Public School',
      code: 'VSP01',
      status: 'APPROVED',
    ),
    studentProfile: role == UserRole.student
        ? const StudentProfileSummary(
            admissionNumber: 'ADM-001',
            studentCardCode: 'SS-TEST-001',
            gradeLevel: 8,
          )
        : null,
  );
}

void main() {
  testWidgets(
    'Teacher manages Homework & Submissions (reminders + grading) and Student Doubts with teacher-only AI draft',
    (tester) async {
      final hwDoubtsRepo = _FakeTeacherHwDoubtsRepo();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(
                apiBaseUrl: 'http://localhost:4000',
                appEnv: 'test',
              ),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.teacher)),
            ),
            teacherRepositoryProvider.overrideWithValue(_FakeTeacherRepo()),
            teacherSyllabusRepositoryProvider.overrideWithValue(_FakeTeacherSyllabusRepo()),
            teacherHomeworkDoubtsRepositoryProvider.overrideWithValue(hwDoubtsRepo),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      // Open section Homework & Submissions screen.
      await tester.ensureVisible(find.text('Homework & Submissions'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Homework & Submissions'));
      await tester.pumpAndSettle();

      expect(find.text('Fractions Worksheet 1'), findsOneWidget);
      await tester.tap(find.text('Submissions'));
      await tester.pumpAndSettle();

      // Send gentle reminder to pending student (Diya Joshi is 2nd row) & grade submitted student.
      expect(find.text('Diya Joshi'), findsOneWidget);
      await tester.ensureVisible(find.text('Send Gentle Reminder').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Send Gentle Reminder').last);
      await tester.pumpAndSettle();
      expect(hwDoubtsRepo.reminderCalls, 1);

      await tester.ensureVisible(find.text('Grade'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Grade'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).first, '19');
      await tester.tap(find.text('Save Grade'));
      await tester.pumpAndSettle();
      expect(hwDoubtsRepo.gradedScore, 19);

      // Pop back to Teacher Today and open Student Doubts queue.
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.pageBack();
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Student Doubts'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Student Doubts'));
      await tester.pumpAndSettle();
      expect(find.text('Negative sign flip in inequality'), findsOneWidget);

      await tester.tap(find.text('Send Verified Reply'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Draft Reply Suggestion'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Draft Reply Suggestion'));
      await tester.pumpAndSettle();
      expect(find.text('Teacher-Only Reply Suggestion'), findsOneWidget);
      expect(
        find.text('Students never see this draft until you review, edit, and send it.'),
        findsOneWidget,
      );

      await tester.ensureVisible(find.text('Copy Draft into Reply'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Copy Draft into Reply'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Send Verified Reply').last);
      await tester.pumpAndSettle();
      expect(hwDoubtsRepo.replySent, isTrue);
      expect(hwDoubtsRepo.lastReplyUsedAiDraft, isTrue);
    },
  );

  testWidgets(
    'Student submits Homework with attachment and opens Ask a Doubt, blocking gracefully on missing consent',
    (tester) async {
      final stuRepo = _FakeStudentHwDoubtsRepo();
      final attRepo = _FakeAttachmentRepo();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(
                apiBaseUrl: 'http://localhost:4000',
                appEnv: 'test',
              ),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.student)),
            ),
            studentRepositoryProvider.overrideWithValue(_FakeStudentRepo()),
            studentHomeworkDoubtsRepositoryProvider.overrideWithValue(stuRepo),
            attachmentRepositoryProvider.overrideWithValue(attRepo),
            attachmentPickerProvider.overrideWithValue(
              () async => PickedAttachmentBytes(
                filename: 'work.pdf',
                mimeType: 'application/pdf',
                bytes: Uint8List.fromList(const [0x25, 0x50, 0x44, 0x46, 0x2d]),
              ),
            ),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('My Homework'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('My Homework'));
      await tester.pumpAndSettle();

      expect(find.text('Fractions Worksheet 1'), findsOneWidget);
      await tester.tap(find.text('Submit Homework'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byType(TextField).first, 'Solved all problems');
      await tester.tap(find.text('Attach Photo or PDF'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Submit Homework').last);
      await tester.pumpAndSettle();

      expect(attRepo.uploadCalls, 1);
      expect(stuRepo.submittedText, 'Solved all problems');
      expect(stuRepo.submittedKeys, hasLength(1));

      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Ask a Doubt'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Ask a Doubt'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Ask Question'));
      await tester.pumpAndSettle();
      final fields = find.byType(TextField);
      await tester.enterText(fields.at(0), 'Fraction signs');
      await tester.enterText(fields.at(1), 'How do signs behave when dividing?');
      await tester.tap(find.text('Send Question to Teacher'));
      await tester.pumpAndSettle();

      expect(stuRepo.askedTitle, 'Fraction signs');
      expect(find.text('Teacher-Only Reply Suggestion'), findsNothing);
    },
  );

  testWidgets(
    'Student sees parental consent gate on Homework when DATA_PROCESSING is revoked',
    (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(
                apiBaseUrl: 'http://localhost:4000',
                appEnv: 'test',
              ),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.student)),
            ),
            studentRepositoryProvider.overrideWithValue(_FakeStudentRepo()),
            studentHomeworkDoubtsRepositoryProvider.overrideWithValue(
              _FakeStudentHwDoubtsRepo(consentBlocked: true),
            ),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('My Homework'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('My Homework'));
      await tester.pumpAndSettle();

      expect(find.text('Parental consent required'), findsOneWidget);
    },
  );

  testWidgets(
    'Parent views Homework & Quiz summary safely and ARB locales compile for en, hi, and mr',
    (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(
                apiBaseUrl: 'http://localhost:4000',
                appEnv: 'test',
              ),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.parent)),
            ),
            parentRepositoryProvider.overrideWithValue(_FakeParentRepo()),
            parentAcademicsRepositoryProvider.overrideWithValue(_FakeParentAcadRepo()),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Homework & Quiz'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Homework & Quiz'));
      await tester.pumpAndSettle();

      expect(find.text('Fractions Worksheet 1'), findsOneWidget);
      expect(find.text('Score: 18 / 20'), findsOneWidget);
      expect(find.text('Good work'), findsOneWidget);
      expect(
        find.text('Daily quizzes and marks entry will unlock in the upcoming assessment release.'),
        findsOneWidget,
      );

      for (final lang in const ['en', 'hi', 'mr']) {
        final l10n = await AppLocalizations.delegate.load(Locale(lang));
        expect(l10n.homeworkAndSubmissionsTitle, isNotEmpty);
        expect(l10n.askDoubtTitle, isNotEmpty);
        expect(l10n.homeworkAndQuizTitle, isNotEmpty);
      }
    },
  );
}
