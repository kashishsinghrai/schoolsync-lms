// Unit and widget tests for PR 6C Teacher Paper Builder, Enter Marks, Student Quiz/Results/Study Mode, and Parent Report Card.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/app.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/core/theme/vidya_theme.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/features/parent/application/parent_academics_controller.dart';
import 'package:schoolsync_mobile/features/parent/data/parent_repository.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_academics_models.dart';
import 'package:schoolsync_mobile/features/parent/domain/parent_models.dart';
import 'package:schoolsync_mobile/features/student/data/student_assessments_repository.dart';
import 'package:schoolsync_mobile/features/student/data/student_homework_doubts_repository.dart';
import 'package:schoolsync_mobile/features/student/data/student_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/student_assessments_models.dart';
import 'package:schoolsync_mobile/features/student/domain/student_homework_doubts_models.dart';
import 'package:schoolsync_mobile/features/student/domain/student_models.dart';
import 'package:schoolsync_mobile/features/student/presentation/student_results_study_screens.dart';
import 'package:schoolsync_mobile/features/teacher/data/syllabus_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_assessments_repository.dart';
import 'package:schoolsync_mobile/features/teacher/data/teacher_repository.dart';
import 'package:schoolsync_mobile/features/teacher/domain/syllabus_models.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_assessments_models.dart';
import 'package:schoolsync_mobile/features/teacher/domain/teacher_models.dart';
import 'package:schoolsync_mobile/l10n/app_localizations.dart';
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
          weeklyPeriods: 5,
          isClassTeacher: true,
        ),
      ];

  @override
  Future<TeacherSyllabusPlan> fetchSectionSyllabus({
    required String sectionId,
    String? subjectId,
  }) async {
    return TeacherSyllabusPlan(
      sectionId: sectionId,
      className: 'Class 8',
      gradeLevel: 8,
      sectionName: 'A',
      academicYearId: 'ay-1',
      academicYearName: '2026-2027',
      schoolTimezone: 'Asia/Kolkata',
      completionPercent: 40,
      chapters: const [
        SyllabusChapterSummary(
          id: 'chap-1',
          subjectId: 'subj-1',
          subjectName: 'Mathematics',
          termLabel: 'Term 1',
          sequenceNo: 1,
          title: 'Linear Equations',
          plannedPeriods: 6,
          plannedStartDate: '2026-06-01',
          plannedEndDate: '2026-06-20',
          shiftedEndDate: null,
          pendingShiftDays: 0,
          approvedShiftDays: 0,
          status: SyllabusProgressStatus.planned,
          substituteRequested: false,
          completedTopics: 0,
          totalTopics: 0,
          topics: [],
        ),
      ],
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeTeacherAssessmentsRepo implements TeacherAssessmentsRepository {
  bool q1Verified = false;
  bool shuffled = false;
  bool submitted = false;
  bool throwVersionConflictOnSave = false;
  int assessmentVersion = 1;
  AssessmentPublishStatus assessmentStatus = AssessmentPublishStatus.draft;
  double? aaravMarks;
  bool aaravAbsent = false;

  @override
  Future<List<TeacherQuestionPaper>> listQuestionPapers({required String sectionId}) async {
    final items = [
      TeacherQuestionPaperItemView(
        questionId: 'q-1',
        sequenceNo: shuffled ? 2 : 1,
        marks: 4,
        questionType: 'MCQ',
        difficulty: QuizQuestionDifficulty.easy,
        promptText: 'Solve x + 2 = 6',
        aiGenerated: true,
        humanVerified: q1Verified,
      ),
      TeacherQuestionPaperItemView(
        questionId: 'q-2',
        sequenceNo: shuffled ? 1 : 2,
        marks: 6,
        questionType: 'SHORT_ANSWER',
        difficulty: QuizQuestionDifficulty.medium,
        promptText: 'Explain balancing an equation.',
        aiGenerated: false,
        humanVerified: true,
      ),
    ];
    return [
      TeacherQuestionPaper(
        id: 'paper-1',
        sectionId: sectionId,
        className: 'Class 8',
        sectionName: 'A',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: 'Unit 1 Practice Paper',
        totalMarks: 10,
        easyMarks: 4,
        mediumMarks: 6,
        hardMarks: 0,
        status: submitted
            ? PaperApprovalState.submittedForApproval
            : PaperApprovalState.draft,
        aiAssisted: true,
        unverifiedCount: q1Verified ? 0 : 1,
        createdAt: DateTime.utc(2026, 12, 30),
        items: shuffled ? items.reversed.toList() : items,
      ),
    ];
  }

  @override
  Future<TeacherQuestionPaper> draftAiQuestionPaper({
    required String sectionId,
    required String subjectId,
    required String title,
    required List<String> chapterIds,
    required int easyMarks,
    required int mediumMarks,
    required int hardMarks,
  }) async {
    return (await listQuestionPapers(sectionId: sectionId)).first;
  }

  @override
  Future<void> verifyQuestionBankItem({required String questionId}) async {
    if (questionId == 'q-1') {
      q1Verified = true;
    }
  }

  @override
  Future<TeacherQuestionPaper> shuffleQuestionPaper({
    required String paperId,
    required List<String> questionIds,
  }) async {
    shuffled = true;
    return (await listQuestionPapers(sectionId: 'sec-1')).first;
  }

  @override
  Future<TeacherQuestionPaper> submitQuestionPaper({required String paperId}) async {
    submitted = true;
    return (await listQuestionPapers(sectionId: 'sec-1')).first;
  }

  TeacherAssessmentSummary _currentSummary() {
    return TeacherAssessmentSummary(
      id: 'ass-1',
      sectionId: 'sec-1',
      className: 'Class 8',
      sectionName: 'A',
      subjectId: 'subj-1',
      subjectName: 'Mathematics',
      termLabel: 'Term 1',
      name: 'Midterm Algebra',
      assessmentType: ExamAssessmentType.unitTest,
      assessmentDate: '2026-12-30',
      maxMarks: 25,
      passMarks: 10,
      status: assessmentStatus,
      version: assessmentVersion,
      enteredCount: aaravMarks != null || aaravAbsent ? 1 : 0,
      enrolledCount: 2,
    );
  }

  @override
  Future<List<TeacherAssessmentSummary>> listAssessments({required String sectionId}) async {
    return [_currentSummary()];
  }

  @override
  Future<TeacherAssessmentSummary> createAssessment({
    required String sectionId,
    required String subjectId,
    required String termLabel,
    required String name,
    required ExamAssessmentType assessmentType,
    required String assessmentDate,
    required double maxMarks,
    required double passMarks,
  }) async {
    return _currentSummary();
  }

  @override
  Future<AssessmentMarksDetail> fetchAssessmentMarks({required String assessmentId}) async {
    return AssessmentMarksDetail(
      assessment: _currentSummary(),
      roster: [
        StudentMarkRosterEntry(
          studentId: 'stu-1',
          fullName: 'Aarav Kulkarni',
          rollNumber: 1,
          marksObtained: aaravMarks,
          isAbsent: aaravAbsent,
          resultBand: aaravAbsent
              ? StudentResultBand.absent
              : aaravMarks == null
                  ? StudentResultBand.notEntered
                  : (aaravMarks! >= 10 ? StudentResultBand.pass : StudentResultBand.needsHelp),
          version: assessmentVersion,
        ),
        const StudentMarkRosterEntry(
          studentId: 'stu-2',
          fullName: 'Riya Joshi',
          rollNumber: 2,
          marksObtained: null,
          isAbsent: true,
          resultBand: StudentResultBand.absent,
          version: 1,
        ),
      ],
    );
  }

  @override
  Future<AssessmentMarksDetail> saveAssessmentMarks({
    required String assessmentId,
    required int expectedVersion,
    required List<MarkEntrySubmission> entries,
  }) async {
    if (throwVersionConflictOnSave) {
      throwVersionConflictOnSave = false;
      assessmentVersion += 1;
      aaravMarks = 19;
      throw const ApiError(
        statusCode: 409,
        code: 'ASSESSMENT_VERSION_CONFLICT',
        message: 'Marks were updated by another teacher.',
      );
    }
    assessmentVersion += 1;
    final first = entries.firstWhere((e) => e.studentId == 'stu-1', orElse: () => entries.first);
    aaravAbsent = first.isAbsent;
    aaravMarks = first.marksObtained;
    return fetchAssessmentMarks(assessmentId: assessmentId);
  }

  @override
  Future<TeacherAssessmentSummary> publishAssessment({required String assessmentId}) async {
    assessmentStatus = AssessmentPublishStatus.published;
    return _currentSummary();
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
  @override
  Future<List<StudentSectionSubject>> fetchSubjects() async {
    return const [
      StudentSectionSubject(
        subjectId: 'subj-1',
        subjectCode: 'MATH',
        subjectName: 'Mathematics',
      ),
    ];
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FakeStudentAssessmentsRepo implements StudentAssessmentsRepository {
  _FakeStudentAssessmentsRepo({
    this.consentBlocked = false,
    this.hintsDisabledBySchool = false,
  });

  final bool consentBlocked;
  final bool hintsDisabledBySchool;
  QuizAttemptResult? submittedAttempt;
  String? lastClientRequestId;
  Map<String, String>? lastSubmittedAnswers;

  void _checkConsent() {
    if (consentBlocked) {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Parental data processing consent is missing.',
      );
    }
  }

  @override
  Future<List<StudentQuizSummary>> listQuizzes() async {
    _checkConsent();
    return [
      StudentQuizSummary(
        id: 'quiz-1',
        sectionId: 'sec-1',
        subjectId: 'subj-1',
        subjectName: 'Mathematics',
        title: 'Fractions Daily Check',
        quizType: 'DAILY_QUIZ',
        quizDate: '2026-12-30',
        questionCount: 2,
        totalMarks: 2,
        attemptStatus: submittedAttempt != null ? 'SUBMITTED' : null,
        autoScore: submittedAttempt?.autoScore,
        maxScore: submittedAttempt?.maxScore,
        submittedAt: submittedAttempt?.submittedAt,
      ),
    ];
  }

  @override
  Future<StudentQuizDetail> fetchQuizDetail({required String quizId}) async {
    _checkConsent();
    return StudentQuizDetail(
      id: quizId,
      subjectId: 'subj-1',
      subjectName: 'Mathematics',
      title: 'Fractions Daily Check',
      quizType: 'DAILY_QUIZ',
      quizDate: '2026-12-30',
      totalMarks: 2,
      questions: const [
        StudentQuizQuestionView(
          questionId: 'q-1',
          sequenceNo: 1,
          questionType: 'MCQ',
          difficulty: 'EASY',
          marks: 1,
          promptText: 'What is 1/2 + 1/2?',
          options: [
            QuizQuestionOption(key: 'A', text: '1'),
            QuizQuestionOption(key: 'B', text: '2'),
          ],
        ),
        StudentQuizQuestionView(
          questionId: 'q-2',
          sequenceNo: 2,
          questionType: 'FILL_BLANK',
          difficulty: 'MEDIUM',
          marks: 1,
          promptText: 'Simplify 4/8 to lowest denominator.',
          options: [],
        ),
      ],
      attempt: submittedAttempt,
    );
  }

  @override
  Future<QuizAttemptResult> submitQuiz({
    required String quizId,
    required Map<String, String> answers,
    required String clientRequestId,
  }) async {
    _checkConsent();
    lastClientRequestId = clientRequestId;
    lastSubmittedAnswers = Map<String, String>.from(answers);
    submittedAttempt = QuizAttemptResult(
      attemptId: 'att-1',
      quizId: quizId,
      status: 'SUBMITTED',
      autoScore: 2,
      maxScore: 2,
      percentage: 100,
      submittedAt: DateTime.utc(2026, 12, 30, 10, 0),
      results: const [
        QuizAttemptQuestionFeedback(
          questionId: 'q-1',
          sequenceNo: 1,
          submittedAnswer: 'A',
          correctKey: 'A',
          isCorrect: true,
          awardedMarks: 1,
          maxMarks: 1,
          explanationText: 'Two halves equal one whole.',
        ),
        QuizAttemptQuestionFeedback(
          questionId: 'q-2',
          sequenceNo: 2,
          submittedAnswer: '1/2',
          correctKey: '1/2',
          isCorrect: true,
          awardedMarks: 1,
          maxMarks: 1,
          explanationText: 'Divide numerator and denominator by 4.',
        ),
      ],
    );
    return submittedAttempt!;
  }

  @override
  Future<StudentResultsOverview> fetchResults() async {
    _checkConsent();
    return StudentResultsOverview(
      studentId: 'stu-1',
      fullName: 'Aarav Kulkarni',
      terms: [
        TermResultsGroup(
          termLabel: 'Term 1',
          overallPercentage: 88,
          totalObtained: 44,
          totalMax: 50,
          items: const [
            PublishedSubjectResultItem(
              assessmentId: 'ass-1',
              subjectId: 'subj-1',
              subjectName: 'Mathematics',
              termLabel: 'Term 1',
              assessmentName: 'Unit Test 1',
              assessmentType: 'UNIT_TEST',
              assessmentDate: '2026-12-30',
              maxMarks: 25,
              passMarks: 10,
              marksObtained: 22,
              isAbsent: false,
              percentage: 88,
              performanceBand: ResultPerformanceBand.strong,
            ),
          ],
          note: ReportCardGuidanceNote(
            termLabel: 'Term 1',
            strengthLabel: 'Steady calculation speed',
            helpAtHomeTip: 'Practise one word problem twice a week.',
            updatedAt: DateTime.utc(2026, 12, 30),
          ),
        ),
      ],
      nextFocusResources: const [
        NextFocusResourceSuggestion(
          resourceId: 'res-1',
          subjectId: 'subj-1',
          subjectName: 'Mathematics',
          chapterTitle: 'Fractions',
          title: 'Visual Fraction Strips Guide',
        ),
      ],
    );
  }

  @override
  Future<StudyModeHint> requestStudyHint({
    required String subjectId,
    required String taskTitle,
    String? chapterTitle,
  }) async {
    _checkConsent();
    if (hintsDisabledBySchool) {
      throw const ApiError(
        statusCode: 403,
        code: 'AI_STUDY_HINTS_DISABLED',
        message: 'Study hints are turned off for this school.',
      );
    }
    return const StudyModeHint(
      socraticHint: 'Try rewriting both fractions with the same bottom number first.',
      steps: [
        'Find a common denominator.',
        'Add only the top numbers.',
      ],
      disclaimer: 'Draft educational guidance only. Check solved examples in your notebook.',
    );
  }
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
      homeworkItems: const [],
      doubtSummary: const ParentDoubtOverview(
        totalThreads: 1,
        openCount: 1,
        answeredCount: 0,
        resolvedCount: 0,
        recentThreads: [],
      ),
      quizzesAvailable: true,
      quizSummary: ParentQuizOverview(
        attemptedCount: 2,
        totalPublished: 2,
        weeklyAveragePercent: 90,
        latestQuiz: ParentQuizTrendEntry(
          quizId: 'quiz-1',
          title: 'Fractions Daily Check',
          subjectName: 'Mathematics',
          quizDate: '2026-12-30',
          autoScore: 9,
          maxScore: 10,
          percentage: 90,
          submittedAt: DateTime.utc(2026, 12, 30),
        ),
        recentQuizzes: const [],
      ),
    );
  }
}

class _FakeParentReportCardRepo implements ParentReportCardRepository {
  @override
  Future<ParentReportCard> fetchReportCard({required String studentId}) async {
    return ParentReportCard(
      studentId: studentId,
      fullName: 'Aarav Kulkarni',
      className: 'Class 8',
      sectionName: 'A',
      terms: [
        TermResultsGroup(
          termLabel: 'Term 1',
          overallPercentage: 88,
          totalObtained: 44,
          totalMax: 50,
          items: const [
            PublishedSubjectResultItem(
              assessmentId: 'ass-1',
              subjectId: 'subj-1',
              subjectName: 'Mathematics',
              termLabel: 'Term 1',
              assessmentName: 'Unit Test 1',
              assessmentType: 'UNIT_TEST',
              assessmentDate: '2026-12-30',
              maxMarks: 25,
              passMarks: 10,
              marksObtained: 22,
              isAbsent: false,
              percentage: 88,
              performanceBand: ResultPerformanceBand.strong,
            ),
          ],
          note: ReportCardGuidanceNote(
            termLabel: 'Term 1',
            strengthLabel: 'Steady calculation speed',
            helpAtHomeTip: 'Practise one word problem twice a week.',
            updatedAt: DateTime.utc(2026, 12, 30),
          ),
        ),
      ],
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
    'Teacher verifies unverified paper items before submit and resolves marks version conflict',
    (tester) async {
      final assessRepo = _FakeTeacherAssessmentsRepo()..throwVersionConflictOnSave = true;

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(apiBaseUrl: 'http://localhost:4000', appEnv: 'test'),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.teacher)),
            ),
            teacherRepositoryProvider.overrideWithValue(_FakeTeacherRepo()),
            teacherSyllabusRepositoryProvider.overrideWithValue(_FakeTeacherSyllabusRepo()),
            teacherAssessmentsRepositoryProvider.overrideWithValue(assessRepo),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      // Open Question Paper Builder from Teacher Today.
      await tester.ensureVisible(find.text('Question Paper Builder'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Question Paper Builder'));
      await tester.pumpAndSettle();

      expect(find.text('Unit 1 Practice Paper'), findsOneWidget);
      expect(find.text('Needs review'), findsOneWidget);

      // Verify pending draft item, shuffle order, and submit for approval.
      await tester.ensureVisible(find.text('Verify'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Verify'));
      await tester.pumpAndSettle();
      expect(assessRepo.q1Verified, isTrue);

      await tester.ensureVisible(find.text('Shuffle Order'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Shuffle Order'));
      await tester.pumpAndSettle();
      expect(assessRepo.shuffled, isTrue);

      await tester.tap(find.text('Submit for Approval'));
      await tester.pumpAndSettle();
      expect(assessRepo.submitted, isTrue);
      expect(find.text('Question paper submitted for approval.'), findsOneWidget);

      // Return to Teacher Today and open Enter Marks.
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Enter Marks'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Enter Marks'));
      await tester.pumpAndSettle();

      // Confirm Not Entered is distinct from Absent.
      expect(find.text('Not entered'), findsOneWidget);
      expect(find.text('Absent'), findsAtLeastNWidgets(2));

      await tester.enterText(find.byType(TextField).first, '21');
      await tester.ensureVisible(find.text('Save Draft Marks'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Save Draft Marks'));
      await tester.pumpAndSettle();

      // First save hit simulated 409 version conflict and surfaced warning without overwriting.
      expect(
        find.text(
          'Marks were updated by another teacher. Review the latest roster before saving again.',
        ),
        findsOneWidget,
      );

      // Retrying save on fresh version succeeds cleanly, followed by Publish Marks.
      await tester.ensureVisible(find.text('Save Draft Marks'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Save Draft Marks'));
      await tester.pumpAndSettle();
      expect(find.text('Draft marks saved successfully.'), findsOneWidget);

      await tester.ensureVisible(find.text('Publish Marks'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Publish Marks'));
      await tester.pumpAndSettle();
      expect(find.text('Marks published for students and parents.'), findsOneWidget);
    },
  );

  testWidgets(
    'Student takes Daily Quiz without pre-submit answer leakage, views Results, and sees Study Hints disabled state',
    (tester) async {
      final stuAssessRepo = _FakeStudentAssessmentsRepo(hintsDisabledBySchool: true);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(apiBaseUrl: 'http://localhost:4000', appEnv: 'test'),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.student)),
            ),
            studentRepositoryProvider.overrideWithValue(_FakeStudentRepo()),
            studentHomeworkDoubtsRepositoryProvider.overrideWithValue(_FakeStudentHwDoubtsRepo()),
            studentAssessmentsRepositoryProvider.overrideWithValue(stuAssessRepo),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      // Navigate to Daily Quiz.
      await tester.ensureVisible(find.text('Daily Quiz'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Daily Quiz'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Start Quiz'));
      await tester.pumpAndSettle();

      expect(find.text('Question 1 of 2'), findsOneWidget);
      expect(find.text('What is 1/2 + 1/2?'), findsOneWidget);
      expect(find.textContaining('Two halves equal one whole.'), findsNothing);
      expect(find.textContaining('Correct answer'), findsNothing);

      await tester.tap(find.text('A. 1'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Next Question'));
      await tester.pumpAndSettle();

      expect(find.text('Question 2 of 2'), findsOneWidget);
      await tester.enterText(find.byType(TextField).first, '1/2');
      await tester.tap(find.text('Submit Quiz'));
      await tester.pumpAndSettle();

      expect(stuAssessRepo.lastClientRequestId, isNotNull);
      expect(stuAssessRepo.lastSubmittedAnswers?['q-1'], 'A');
      expect(find.text('Score: 2.0 / 2.0 (100%)'), findsOneWidget);
      expect(find.textContaining('Two halves equal one whole.'), findsOneWidget);

      // Navigate back twice to Student Today, open Results.
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.pageBack();
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Results'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Results'));
      await tester.pumpAndSettle();

      expect(find.text('Term 1'), findsOneWidget);
      expect(find.text('88%'), findsOneWidget);
      expect(find.text('Strong'), findsOneWidget);
      expect(find.text('Visual Fraction Strips Guide'), findsOneWidget);

      // Return to Student Today and open Study Mode to confirm school flag gate.
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Study Mode'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Study Mode'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byType(TextField).first, 'Linear Equations Help');
      await tester.tap(find.text('Get Study Hint'));
      await tester.pumpAndSettle();
      expect(
        find.text('Guided study hints are currently turned off by your school.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Study Mode counts down focus timer to hydration break and displays Socratic hint with disclaimer',
    (tester) async {
      final stuAssessRepo = _FakeStudentAssessmentsRepo(hintsDisabledBySchool: false);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            studentHomeworkDoubtsRepositoryProvider.overrideWithValue(_FakeStudentHwDoubtsRepo()),
            studentAssessmentsRepositoryProvider.overrideWithValue(stuAssessRepo),
          ],
          child: MaterialApp(
            theme: buildVidyaTheme(),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: const StudentStudyModeScreen(initialFocusSeconds: 2),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('00:02'), findsOneWidget);
      await tester.tap(find.text('Start Focus'));
      await tester.pump(const Duration(seconds: 3));
      await tester.pumpAndSettle();

      expect(
        find.text('Time for a quick water and stretch break before your next round.'),
        findsOneWidget,
      );

      await tester.enterText(find.byType(TextField).first, 'Adding unlike fractions');
      await tester.ensureVisible(find.text('Get Study Hint'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Get Study Hint'));
      await tester.pumpAndSettle();

      expect(
        find.text('Try rewriting both fractions with the same bottom number first.'),
        findsOneWidget,
      );
      expect(
        find.text('Draft educational guidance only. Check solved examples in your notebook.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Student sees parental consent gate on Daily Quiz when DATA_PROCESSING is revoked',
    (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(apiBaseUrl: 'http://localhost:4000', appEnv: 'test'),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.student)),
            ),
            studentRepositoryProvider.overrideWithValue(_FakeStudentRepo()),
            studentAssessmentsRepositoryProvider.overrideWithValue(
              _FakeStudentAssessmentsRepo(consentBlocked: true),
            ),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Daily Quiz'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Daily Quiz'));
      await tester.pumpAndSettle();

      expect(find.text('Parental consent required'), findsOneWidget);
    },
  );

  testWidgets(
    'Parent views Report Card and live Quiz trend, and en/hi/mr ARB keys load cleanly',
    (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appConfigProvider.overrideWithValue(
              const AppConfig(apiBaseUrl: 'http://localhost:4000', appEnv: 'test'),
            ),
            secureStorageProvider.overrideWithValue(InMemorySecureStorage()),
            authRepositoryProvider.overrideWithValue(_DummyAuthRepo()),
            authControllerProvider.overrideWith(
              () => _FixedAuthController(_authForRole(UserRole.parent)),
            ),
            parentRepositoryProvider.overrideWithValue(_FakeParentRepo()),
            parentAcademicsRepositoryProvider.overrideWithValue(_FakeParentAcadRepo()),
            parentReportCardRepositoryProvider.overrideWithValue(_FakeParentReportCardRepo()),
          ],
          child: const VidyaSetuApp(triggerInitialRestore: false),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Report Card'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Report Card'));
      await tester.pumpAndSettle();

      expect(find.text('Term 1'), findsOneWidget);
      expect(find.text('88%'), findsOneWidget);
      expect(find.text('Steady calculation speed'), findsOneWidget);
      expect(find.text('Practise one word problem twice a week.'), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Homework & Quiz'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Homework & Quiz'));
      await tester.pumpAndSettle();

      expect(find.text('Daily Quiz Progress'), findsOneWidget);
      expect(find.text('90'), findsOneWidget);
      expect(find.textContaining('Fractions Daily Check (90%)'), findsOneWidget);

      for (final lang in const ['en', 'hi', 'mr']) {
        final l10n = await AppLocalizations.delegate.load(Locale(lang));
        expect(l10n.questionPaperBuilderTitle, isNotEmpty);
        expect(l10n.enterMarksTitle, isNotEmpty);
        expect(l10n.dailyQuizTitle, isNotEmpty);
        expect(l10n.resultsTitle, isNotEmpty);
        expect(l10n.studyModeTitle, isNotEmpty);
        expect(l10n.reportCardTitle, isNotEmpty);
      }
    },
  );
}
