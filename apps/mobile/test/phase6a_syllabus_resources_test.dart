// Unit and widget tests covering Teacher Syllabus Plan, Lesson Page AI draft, and Student Resources/Lesson Check.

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
import 'package:schoolsync_mobile/features/student/data/student_academics_repository.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_academics_models.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/features/teacher/data/syllabus_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/syllabus_models.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';
import 'package:schoolsync_mobile/shared/models/personal_attendance.dart';

class _TestAuthController extends AuthController {
  _TestAuthController(this._fixedState);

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
  bool topicTaught = false;
  String savedNotes = 'Initial notes';
  bool sharedNotes = false;
  ResourceApprovalState resourceState = ResourceApprovalState.suggested;

  TeacherSyllabusPlan _buildPlan() => TeacherSyllabusPlan(
        sectionId: 'sec-1',
        className: 'Class 8',
        gradeLevel: 8,
        sectionName: 'A',
        academicYearId: 'ay-1',
        academicYearName: '2026-2027',
        schoolTimezone: 'Asia/Kolkata',
        completionPercent: topicTaught ? 100 : 0,
        chapters: [
          SyllabusChapterSummary(
            id: 'chap-1',
            subjectId: 'subj-1',
            subjectName: 'Science',
            termLabel: 'Term 1',
            sequenceNo: 1,
            title: 'Force and Pressure',
            plannedPeriods: 8,
            plannedStartDate: '2026-10-01',
            plannedEndDate: '2026-10-15',
            shiftedEndDate: '2026-10-17',
            pendingShiftDays: 0,
            approvedShiftDays: 2,
            status: topicTaught
                ? SyllabusProgressStatus.completed
                : SyllabusProgressStatus.shifted,
            substituteRequested: false,
            completedTopics: topicTaught ? 1 : 0,
            totalTopics: 1,
            topics: [
              SyllabusTopicSummary(
                id: 'topic-1',
                chapterId: 'chap-1',
                sequenceNo: 1,
                title: 'Contact Forces',
                plannedDate: '2026-10-02',
                shiftedDate: '2026-10-04',
                taughtDate: topicTaught ? '2026-10-04' : null,
                periodsSpent: topicTaught ? 1 : 0,
                status: topicTaught
                    ? SyllabusProgressStatus.completed
                    : SyllabusProgressStatus.shifted,
                summaryNotes: savedNotes,
                summaryShared: sharedNotes,
                lessonCheckCounts: const {'UNDERSTOOD': 10, 'PARTLY': 2, 'NEEDS_HELP': 1},
              ),
            ],
          ),
        ],
      );

  @override
  Future<List<TeacherSyllabusAssignment>> listAssignments() async => const [];

  @override
  Future<TeacherSyllabusPlan> fetchSectionSyllabus({
    required String sectionId,
    String? subjectId,
  }) async =>
      _buildPlan();

  @override
  Future<SyllabusTopicSummary> markTopicTaught({
    required String topicId,
    String? taughtDate,
    int periodsSpent = 1,
  }) async {
    topicTaught = true;
    return _buildPlan().chapters.first.topics.first;
  }

  @override
  Future<SyllabusTopicSummary> updateTopicNotes({
    required String topicId,
    String? summaryNotes,
    bool? summaryShared,
  }) async {
    if (summaryNotes != null) savedNotes = summaryNotes;
    if (summaryShared != null) sharedNotes = summaryShared;
    return _buildPlan().chapters.first.topics.first;
  }

  @override
  Future<LessonAISummaryDraft> draftAiSummary({
    required String topicId,
    String rawOutline = '',
  }) async {
    return LessonAISummaryDraft(
      topicId: topicId,
      providerName: 'mock',
      modelName: 'vidyasetu-mock-v1',
      keyConcepts: const ['Push or pull changes speed', 'Friction opposes slipping'],
      simpleSummary: 'Forces act when two surfaces touch each other.',
      realWorldExample: 'Pushing a bicycle pedal forward.',
      checkPrompt: 'Name one contact force in your classroom.',
    );
  }

  @override
  Future<List<LearningResourceItem>> fetchChapterResources({
    required String chapterId,
  }) async {
    return [
      LearningResourceItem(
        id: 'res-1',
        chapterId: chapterId,
        topicId: 'topic-1',
        resourceType: 'VIDEO',
        title: 'DIKSHA Contact Forces Explainer',
        providerLabel: 'DIKSHA NCERT',
        durationSeconds: 320,
        contentUrl: 'https://diksha.gov.in/play/do_123',
        contentMarkdown: null,
        approvalStatus: resourceState,
        aiGenerated: false,
      ),
    ];
  }

  @override
  Future<LearningResourceItem> updateResourceStatus({
    required String resourceId,
    required ResourceApprovalState status,
  }) async {
    resourceState = status;
    return (await fetchChapterResources(chapterId: 'chap-1')).first;
  }

  @override
  Future<LessonCheckSummary> fetchTopicLessonChecks({
    required String topicId,
  }) async {
    return LessonCheckSummary(
      topicId: topicId,
      totalResponses: 13,
      understoodCount: 10,
      partlyCount: 2,
      needsHelpCount: 1,
      trickyNotes: const ['Need one friction example'],
    );
  }
}

class _FakeStudentBaseRepo implements StudentRepository {
  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    return StudentSelfAttendanceReport(
      studentId: 'stu-1',
      fullName: 'Rohan Sharma',
      admissionNumber: 'ADM-101',
      studentCardCode: 'CARD-ROHAN-01',
      gradeLevel: 8,
      schoolTimezone: 'Asia/Kolkata',
      fromDate: '2026-10-01',
      toDate: '2026-10-31',
      summary: const PersonalAttendanceSummary(
        totalDays: 1,
        markedCount: 1,
        notMarkedCount: 0,
        presentCount: 1,
        absentCount: 0,
        lateCount: 0,
        halfDayCount: 0,
        excusedCount: 0,
        consentPendingCount: 0,
      ),
      items: const [],
      total: 0,
      limit: limit,
      offset: offset,
    );
  }
}

class _FakeStudentAcademicsRepo implements StudentAcademicsRepository {
  UnderstandingLevel? submittedLevel;
  String? submittedNote;
  bool blockWithConsent = false;

  @override
  Future<StudentResourcesFeed> fetchResourcesFeed({
    String? subjectId,
    int limit = 20,
    int offset = 0,
  }) async {
    if (blockWithConsent) {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Consent required',
      );
    }
    return StudentResourcesFeed(
      studentId: 'stu-1',
      sectionId: 'sec-1',
      className: 'Class 8',
      sectionName: 'A',
      sharedLessons: [
        StudentSharedLesson(
          topicId: 'topic-1',
          chapterId: 'chap-1',
          chapterTitle: 'Force and Pressure',
          subjectId: 'subj-1',
          subjectName: 'Science',
          title: 'Contact Forces',
          status: 'COMPLETED',
          taughtDate: '2026-10-04',
          summaryNotes: 'Forces act when two surfaces touch.',
          myUnderstandingLevel: submittedLevel,
          myTrickyNote: submittedNote,
        ),
      ],
      items: const [
        StudentApprovedResource(
          id: 'res-1',
          chapterId: 'chap-1',
          chapterTitle: 'Force and Pressure',
          topicId: 'topic-1',
          topicTitle: 'Contact Forces',
          subjectId: 'subj-1',
          subjectName: 'Science',
          resourceType: 'NOTES',
          title: 'Force Formula Sheet',
          providerLabel: 'School Notes',
          durationSeconds: null,
          contentUrl: null,
          contentMarkdown: 'Pressure equals Force divided by Area.',
        ),
      ],
      total: 1,
    );
  }

  @override
  Future<LessonCheckResult> submitLessonCheck({
    required String topicId,
    required UnderstandingLevel understandingLevel,
    String? trickyNote,
  }) async {
    submittedLevel = understandingLevel;
    submittedNote = trickyNote;
    return LessonCheckResult(
      id: 'lc-1',
      topicId: topicId,
      studentId: 'stu-1',
      understandingLevel: understandingLevel,
      trickyNote: trickyNote,
    );
  }
}

void main() {
  testWidgets(
      'Teacher navigates from Today to Syllabus Plan, marks taught, drafts AI summary, and approves resource',
      (tester) async {
    final syllabusRepo = _FakeTeacherSyllabusRepo();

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
                  fullName: 'Ananya Deshmukh',
                  email: 'ananya@svm.edu',
                  mustChangePassword: false,
                ),
                school: AuthSchool(
                  id: 's-1',
                  name: 'VidyaSetu Academy',
                  code: 'VSA',
                  status: 'APPROVED',
                ),
              ),
            ),
          ),
          teacherRepositoryProvider.overrideWithValue(_FakeTeacherRepo()),
          teacherSyllabusRepositoryProvider.overrideWithValue(syllabusRepo),
        ],
        child: const VidyaSetuApp(triggerInitialRestore: false),
      ),
    );
    await tester.pumpAndSettle();

    // Open Syllabus Plan from Teacher Today section card.
    await tester.tap(find.text('Syllabus Plan'));
    await tester.pumpAndSettle();

    expect(find.text('Ch 1: Force and Pressure'), findsOneWidget);
    expect(find.text('Shifted +2 days'), findsOneWidget);
    expect(find.text('1. Contact Forces'), findsOneWidget);

    // Mark topic taught today -> completion rolls up to 100%.
    await tester.tap(find.text('Mark Taught Today'));
    await tester.pumpAndSettle();
    expect(syllabusRepo.topicTaught, isTrue);
    expect(find.text('100%'), findsOneWidget);

    // Open Lesson Page -> draft AI summary -> apply -> approve suggested resource.
    await tester.ensureVisible(find.text('Lesson Page'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Lesson Page'));
    await tester.pumpAndSettle();

    expect(find.text('DIKSHA Contact Forces Explainer'), findsOneWidget);
    expect(find.text('“Need one friction example”'), findsOneWidget);

    await tester.ensureVisible(find.text('Draft Summary with Assistant'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Draft Summary with Assistant'));
    await tester.pumpAndSettle();
    expect(find.text('Forces act when two surfaces touch each other.'), findsOneWidget);

    await tester.ensureVisible(find.text('Use Draft in Notes'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use Draft in Notes'));
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Save Notes'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save Notes'));
    await tester.pumpAndSettle();
    expect(syllabusRepo.savedNotes, contains('Forces act when two surfaces touch each other.'));

    await tester.ensureVisible(find.text('Approve'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Approve'));
    await tester.pumpAndSettle();
    expect(syllabusRepo.resourceState, ResourceApprovalState.approved);
  });

  testWidgets(
      'Student views teacher-approved resources and submits Lesson Check pulse',
      (tester) async {
    final academicsRepo = _FakeStudentAcademicsRepo();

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
                  id: 'stu-1',
                  schoolId: 's-1',
                  role: UserRole.student,
                  fullName: 'Rohan Sharma',
                  mustChangePassword: false,
                ),
                school: AuthSchool(
                  id: 's-1',
                  name: 'VidyaSetu Academy',
                  code: 'VSA',
                  status: 'APPROVED',
                ),
                studentProfile: StudentProfileSummary(
                  admissionNumber: 'ADM-101',
                  studentCardCode: 'CARD-ROHAN-01',
                  gradeLevel: 8,
                ),
              ),
            ),
          ),
          studentRepositoryProvider.overrideWithValue(_FakeStudentBaseRepo()),
          studentAcademicsRepositoryProvider.overrideWithValue(academicsRepo),
        ],
        child: const VidyaSetuApp(triggerInitialRestore: false),
      ),
    );
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Open Learning Resources'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Open Learning Resources'));
    await tester.pumpAndSettle();

    expect(find.text('Force Formula Sheet'), findsOneWidget);
    expect(find.text('Teacher Approved'), findsOneWidget);
    expect(find.text('Forces act when two surfaces touch.'), findsOneWidget);

    await tester.ensureVisible(find.text('Check Understanding'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Check Understanding'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Partly, need 1 example'));
    await tester.enterText(find.byType(TextField), 'Pressure numerical step');
    await tester.ensureVisible(find.text('Save Lesson Check'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save Lesson Check'));
    await tester.pumpAndSettle();

    expect(academicsRepo.submittedLevel, UnderstandingLevel.partly);
    expect(academicsRepo.submittedNote, 'Pressure numerical step');
  });
}
