// Widget tests for verified Concept Mind Maps, timed Practice Model Papers, and consent gates.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/theme/vidya_theme.dart';
import 'package:schoolsync_mobile/features/student/data/phase7c_study_repository.dart';
import 'package:schoolsync_mobile/features/student/domain/phase7c_study_models.dart';
import 'package:schoolsync_mobile/features/student/domain/student_assessments_models.dart';
import 'package:schoolsync_mobile/features/student/presentation/student_phase7c_study_screens.dart';
import 'package:schoolsync_mobile/l10n/app_localizations.dart';

class _FakeStudentPhase7CRepository implements StudentPhase7CRepository {
  _FakeStudentPhase7CRepository({this.blockConsent = false});

  final bool blockConsent;
  Map<int, String>? lastSubmittedAnswers;

  void _checkConsent() {
    if (blockConsent) {
      throw const ApiError(
        statusCode: 403,
        code: 'CONSENT_REQUIRED',
        message: 'Parental data processing consent required.',
      );
    }
  }

  @override
  Future<List<StudentMindMapItem>> listMindMaps() async {
    _checkConsent();
    return [
      StudentMindMapItem(
        id: 'mm-1',
        subjectId: 'subj-sci',
        subjectName: 'Science',
        chapterId: 'ch-1',
        chapterTitle: 'Cell Structure',
        title: 'Cell Transport Overview',
        verifiedAt: DateTime.utc(2026, 12, 31),
        nodes: const [
          MindMapNode(
            id: 'n1',
            label: 'Cell Membrane',
            summary: 'Selectively permeable boundary regulating entry and exit.',
            level: 0,
          ),
          MindMapNode(
            id: 'n2',
            label: 'Osmosis',
            summary: 'Passive movement of water down a concentration gradient.',
            parentId: 'n1',
            level: 1,
          ),
          MindMapNode(
            id: 'n3',
            label: 'Active Transport',
            summary: 'Uses cellular ATP energy to pump solutes against gradient.',
            parentId: 'n1',
            level: 1,
          ),
        ],
        edges: const [
          MindMapEdge(
            id: 'e1',
            sourceId: 'n1',
            targetId: 'n2',
            relationLabel: 'enables',
          ),
          MindMapEdge(
            id: 'e2',
            sourceId: 'n1',
            targetId: 'n3',
            relationLabel: 'powers',
          ),
        ],
      ),
    ];
  }

  @override
  Future<List<StudentModelPaperSummary>> listModelPapers() async {
    _checkConsent();
    return [
      StudentModelPaperSummary(
        id: 'paper-1',
        subjectId: 'subj-math',
        subjectName: 'Mathematics',
        title: 'Board Practice Model Set 1',
        boardName: 'CBSE',
        durationMinutes: 15,
        totalMarks: 5,
        questionCount: 2,
        practiceLabel: 'Practice Draft — Teacher Verified',
        verifiedAt: DateTime.utc(2026, 12, 31),
        weightage: const [
          ModelPaperWeightage(
            chapterTitle: 'Fractions',
            weightagePercent: 60,
            predictedMarks: 3,
            trendNote: 'High frequency in recent term sets',
          ),
          ModelPaperWeightage(
            chapterTitle: 'Whole Numbers',
            weightagePercent: 40,
            predictedMarks: 2,
            trendNote: 'Standard 1-step arithmetic practice',
          ),
        ],
      ),
    ];
  }

  @override
  Future<StudentModelPaperDetail> fetchModelPaperDetail({
    required String paperId,
  }) async {
    _checkConsent();
    return StudentModelPaperDetail(
      id: paperId,
      subjectId: 'subj-math',
      subjectName: 'Mathematics',
      title: 'Board Practice Model Set 1',
      boardName: 'CBSE',
      durationMinutes: 15,
      totalMarks: 5,
      practiceLabel: 'Practice Draft — Teacher Verified',
      verifiedAt: DateTime.utc(2026, 12, 31),
      weightage: const [
        ModelPaperWeightage(
          chapterTitle: 'Fractions',
          weightagePercent: 60,
          predictedMarks: 3,
          trendNote: 'High frequency in recent term sets',
        ),
      ],
      instructions: const [
        'Teacher-verified practice paper only; not an official exam.',
      ],
      questions: const [
        ModelPaperQuestionView(
          questionNo: 1,
          prompt: 'Which fraction equals three quarters?',
          questionType: 'MCQ',
          difficulty: 'EASY',
          marks: 2,
          chapterTitle: 'Fractions',
          options: [
            QuizQuestionOption(key: 'A', text: '2/4'),
            QuizQuestionOption(key: 'B', text: '6/8'),
          ],
        ),
        ModelPaperQuestionView(
          questionNo: 2,
          prompt: 'What is 6 multiplied by 7?',
          questionType: 'SHORT_ANSWER',
          difficulty: 'EASY',
          marks: 3,
          chapterTitle: 'Whole Numbers',
          options: [],
        ),
      ],
    );
  }

  @override
  Future<StudentModelPaperSubmitResult> submitModelPaperPractice({
    required String paperId,
    required Map<int, String> answers,
  }) async {
    _checkConsent();
    lastSubmittedAnswers = Map<int, String>.from(answers);
    return const StudentModelPaperSubmitResult(
      paperId: 'paper-1',
      title: 'Board Practice Model Set 1',
      practiceLabel: 'Practice Draft — Teacher Verified',
      earnedMarks: 4,
      totalMarks: 5,
      percentage: 80,
      results: [
        PracticeQuestionResult(
          questionNo: 1,
          prompt: 'Which fraction equals three quarters?',
          questionType: 'MCQ',
          submittedAnswer: 'B',
          correctKey: 'B',
          isCorrect: true,
          marksAwarded: 2,
          maxMarks: 2,
          explanation: 'Dividing numerator and denominator by 2 gives 3/4.',
        ),
        PracticeQuestionResult(
          questionNo: 2,
          prompt: 'What is 6 multiplied by 7?',
          questionType: 'SHORT_ANSWER',
          submittedAnswer: '40',
          correctKey: '42',
          isCorrect: false,
          marksAwarded: 2,
          maxMarks: 3,
          explanation: 'Check the multiplication table for 6 x 7.',
        ),
      ],
    );
  }
}

void main() {
  testWidgets(
    'Student Mind Maps screen renders interactive verified nodes and updates selected summary',
    (tester) async {
      final repo = _FakeStudentPhase7CRepository();

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            studentPhase7CRepositoryProvider.overrideWithValue(repo),
          ],
          child: MaterialApp(
            theme: buildVidyaTheme(),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: const StudentMindMapsScreen(),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Cell Transport Overview'), findsOneWidget);
      expect(find.text('Verified for Study'), findsOneWidget);
      expect(
        find.text('Selectively permeable boundary regulating entry and exit.'),
        findsOneWidget,
      );

      await tester.tap(find.text('Active Transport'));
      await tester.pumpAndSettle();

      expect(
        find.text('Uses cellular ATP energy to pump solutes against gradient.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Student Mind Maps screen renders parental consent gate on 403 CONSENT_REQUIRED',
    (tester) async {
      final repo = _FakeStudentPhase7CRepository(blockConsent: true);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            studentPhase7CRepositoryProvider.overrideWithValue(repo),
          ],
          child: MaterialApp(
            theme: buildVidyaTheme(),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: const StudentMindMapsScreen(),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Parental consent required'), findsOneWidget);
      expect(find.text('Cell Transport Overview'), findsNothing);
    },
  );

  testWidgets(
    'Practice Model Paper enforces Practice Draft badge, countdown timer, and post-submit key reveal',
    (tester) async {
      final repo = _FakeStudentPhase7CRepository();
      final router = GoRouter(
        initialLocation: '/student/model-papers',
        routes: [
          GoRoute(
            path: '/student/model-papers',
            builder: (_, _) => const StudentModelPapersScreen(),
          ),
          GoRoute(
            path: '/student/model-papers/:paperId',
            builder: (_, state) => StudentModelPaperPracticeScreen(
              paperId: state.pathParameters['paperId']!,
            ),
          ),
        ],
      );
      addTearDown(router.dispose);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            studentPhase7CRepositoryProvider.overrideWithValue(repo),
          ],
          child: MaterialApp.router(
            theme: buildVidyaTheme(),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            routerConfig: router,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Board Practice Model Set 1'), findsOneWidget);
      expect(find.text('Practice Draft — Teacher Verified'), findsOneWidget);

      await tester.tap(find.text('Start Practice'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(find.text('Predicted Chapter Weightage'), findsOneWidget);
      expect(find.text('Time left: 15:00'), findsOneWidget);
      // Explanations stay hidden until explicit student submission.
      expect(find.textContaining('Dividing numerator and denominator'), findsNothing);
      expect(find.textContaining('Correct answer'), findsNothing);

      // Verify countdown ticks live while answering.
      await tester.pump(const Duration(seconds: 2));
      expect(find.text('Time left: 14:58'), findsOneWidget);

      await tester.ensureVisible(find.text('B. 6/8'));
      await tester.pump();
      await tester.tap(find.text('B. 6/8'));
      await tester.pump();
      await tester.ensureVisible(find.byType(TextField).first);
      await tester.pump();
      await tester.enterText(find.byType(TextField).first, '40');
      await tester.pump();

      await tester.ensureVisible(find.text('Submit Practice Paper'));
      await tester.pump();
      await tester.tap(find.text('Submit Practice Paper'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(repo.lastSubmittedAnswers?[1], 'B');
      expect(repo.lastSubmittedAnswers?[2], '40');
      expect(find.text('Practice Score: 4 / 5 (80%)'), findsOneWidget);
      expect(
        find.text('Explanation: Dividing numerator and denominator by 2 gives 3/4.'),
        findsOneWidget,
      );
      expect(find.text('Correct answer: B'), findsOneWidget);
    },
  );
}
