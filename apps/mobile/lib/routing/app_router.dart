// Role-gated GoRouter setup enforcing unauthenticated/role route boundaries and clean mobile shells.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/theme/vidya_tokens.dart';
import '../features/account/presentation/account_screen.dart';
import '../features/auth/application/auth_controller.dart';
import '../features/auth/domain/auth_models.dart';
import '../features/auth/presentation/accept_invite_screen.dart';
import '../features/auth/presentation/activate_student_screen.dart';
import '../features/auth/presentation/forgot_password_screen.dart';
import '../features/auth/presentation/gate_screens.dart';
import '../features/auth/presentation/login_screen.dart';
import '../features/auth/presentation/redeem_assisted_reset_screen.dart';
import '../features/auth/presentation/reset_password_screen.dart';
import '../features/parent/presentation/parent_academics_screen.dart';
import '../features/parent/presentation/parent_attendance_screen.dart';
import '../features/parent/presentation/parent_concerns_screen.dart';
import '../features/parent/presentation/parent_consents_screen.dart';
import '../features/parent/presentation/parent_fees_screen.dart';
import '../features/parent/presentation/parent_home_screen.dart';
import '../features/parent/presentation/parent_report_card_screen.dart';
import '../features/parent/presentation/parent_trust_dashboard_screen.dart';
import '../features/student/presentation/student_attendance_screen.dart';
import '../features/student/presentation/student_homework_doubts_screens.dart';
import '../features/student/presentation/student_lesson_check_screen.dart';
import '../features/student/presentation/student_phase7c_study_screens.dart';
import '../features/student/presentation/student_quizzes_screens.dart';
import '../features/student/presentation/student_resources_screen.dart';
import '../features/student/presentation/student_results_study_screens.dart';
import '../features/student/presentation/student_today_screen.dart';
import '../features/teacher/presentation/mark_attendance_screen.dart';
import '../features/teacher/presentation/teacher_attendance_picker_screen.dart';
import '../features/teacher/presentation/teacher_concerns_screen.dart';
import '../features/teacher/presentation/teacher_doubts_screen.dart';
import '../features/teacher/presentation/teacher_enter_marks_screen.dart';
import '../features/teacher/presentation/teacher_homework_screens.dart';
import '../features/teacher/presentation/teacher_lesson_screen.dart';
import '../features/teacher/presentation/teacher_paper_builder_screen.dart';
import '../features/teacher/presentation/teacher_syllabus_plan_screen.dart';
import '../features/teacher/presentation/teacher_today_screen.dart';
import '../l10n/app_localizations.dart';

const Set<String> _publicAuthRoutes = {
  '/login',
  '/accept-invite',
  '/activate-student',
  '/forgot-password',
  '/reset-password',
  '/redeem-assisted-reset',
};

/// Returns the home destination route belonging strictly to [role].
String homeRouteForRole(UserRole role) => switch (role) {
      UserRole.teacher => '/teacher/today',
      UserRole.parent => '/parent/home',
      UserRole.student => '/student/today',
      _ => '/web-portal-required',
    };

/// Evaluates pure route redirect logic cleanly for both GoRouter and unit tests.
String? evaluateRouteRedirect({
  required AuthState authState,
  required String locationPath,
}) {
  switch (authState.status) {
    case AuthStatus.initializing:
      return locationPath == '/splash' ? null : '/splash';
    case AuthStatus.wrongPortal:
      return locationPath == '/web-portal-required' ? null : '/web-portal-required';
    case AuthStatus.consentBlocked:
      return locationPath == '/consent-locked' ? null : '/consent-locked';
    case AuthStatus.unauthenticated:
      if (_publicAuthRoutes.contains(locationPath)) {
        return null;
      }
      return '/login';
    case AuthStatus.authenticated:
      final user = authState.user;
      if (user == null || !user.role.isMobileSupported) {
        return '/web-portal-required';
      }
      final fallback = homeRouteForRole(user.role);
      if (locationPath == '/splash' ||
          locationPath == '/web-portal-required' ||
          locationPath == '/consent-locked' ||
          _publicAuthRoutes.contains(locationPath)) {
        return fallback;
      }
      if (locationPath.startsWith('/teacher') && user.role != UserRole.teacher) {
        return fallback;
      }
      if (locationPath.startsWith('/parent') && user.role != UserRole.parent) {
        return fallback;
      }
      if (locationPath.startsWith('/student') && user.role != UserRole.student) {
        return fallback;
      }
      return null;
  }
}

class _RouterRefreshNotifier extends ChangeNotifier {
  _RouterRefreshNotifier(Ref ref) {
    _sub = ref.listen<AuthState>(
      authControllerProvider,
      (prev, next) => notifyListeners(),
    );
  }

  late final ProviderSubscription<AuthState> _sub;

  @override
  void dispose() {
    _sub.close();
    super.dispose();
  }
}

final appRouterProvider = Provider<GoRouter>((ref) {
  final refreshNotifier = _RouterRefreshNotifier(ref);
  ref.onDispose(refreshNotifier.dispose);

  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: refreshNotifier,
    redirect: (context, state) {
      final authState = ref.read(authControllerProvider);
      return evaluateRouteRedirect(
        authState: authState,
        locationPath: state.uri.path,
      );
    },
    routes: [
      GoRoute(
        path: '/splash',
        builder: (context, state) => const SplashScreen(),
      ),
      GoRoute(
        path: '/web-portal-required',
        builder: (context, state) => const WrongPortalScreen(),
      ),
      GoRoute(
        path: '/consent-locked',
        builder: (context, state) => const ConsentBlockedScreen(),
      ),
      GoRoute(
        path: '/login',
        builder: (context, state) => const LoginScreen(),
      ),
      GoRoute(
        path: '/accept-invite',
        builder: (context, state) => AcceptInviteScreen(
          initialToken: state.uri.queryParameters['token'],
        ),
      ),
      GoRoute(
        path: '/activate-student',
        builder: (context, state) => const ActivateStudentScreen(),
      ),
      GoRoute(
        path: '/forgot-password',
        builder: (context, state) => const ForgotPasswordScreen(),
      ),
      GoRoute(
        path: '/reset-password',
        builder: (context, state) => ResetPasswordScreen(
          initialToken: state.uri.queryParameters['token'],
        ),
      ),
      GoRoute(
        path: '/redeem-assisted-reset',
        builder: (context, state) => const RedeemAssistedResetScreen(),
      ),
      ShellRoute(
        builder: (context, state, child) => _RolePortalShell(
          currentPath: state.uri.path,
          child: child,
        ),
        routes: [
          GoRoute(
            path: '/teacher/today',
            builder: (context, state) => const TeacherTodayScreen(),
          ),
          GoRoute(
            path: '/teacher/attendance',
            builder: (context, state) => const TeacherAttendancePickerScreen(),
          ),
          GoRoute(
            path: '/parent/home',
            builder: (context, state) => const ParentHomeScreen(),
          ),
          GoRoute(
            path: '/parent/attendance',
            builder: (context, state) => const ParentAttendanceScreen(),
          ),
          GoRoute(
            path: '/parent/consents',
            builder: (context, state) => const ParentConsentsScreen(),
          ),
          GoRoute(
            path: '/student/today',
            builder: (context, state) => const StudentTodayScreen(),
          ),
          GoRoute(
            path: '/student/attendance',
            builder: (context, state) => const StudentAttendanceScreen(),
          ),
          GoRoute(
            path: '/account',
            builder: (context, state) => const AccountScreen(),
          ),
        ],
      ),
      // Pushed outside ShellRoute so bottom-tab switching cannot accidentally discard roster drafts.
      GoRoute(
        path: '/teacher/sections/:sectionId/attendance',
        builder: (context, state) => MarkAttendanceScreen(
          sectionId: state.pathParameters['sectionId']!,
        ),
      ),
      GoRoute(
        path: '/teacher/sections/:sectionId/syllabus',
        builder: (context, state) => TeacherSyllabusPlanScreen(
          sectionId: state.pathParameters['sectionId']!,
        ),
      ),
      GoRoute(
        path: '/teacher/sections/:sectionId/homework',
        builder: (context, state) => TeacherSectionHomeworkScreen(
          sectionId: state.pathParameters['sectionId']!,
        ),
      ),
      GoRoute(
        path: '/teacher/homework/:homeworkId/submissions',
        builder: (context, state) => TeacherHomeworkSubmissionsScreen(
          homeworkId: state.pathParameters['homeworkId']!,
        ),
      ),
      GoRoute(
        path: '/teacher/doubts',
        builder: (context, state) => const TeacherDoubtsScreen(),
      ),
      GoRoute(
        path: '/teacher/lessons/:topicId',
        builder: (context, state) => TeacherLessonScreen(
          topicId: state.pathParameters['topicId']!,
          sectionId: state.uri.queryParameters['sectionId'] ?? '',
          chapterId: state.uri.queryParameters['chapterId'] ?? '',
        ),
      ),
      GoRoute(
        path: '/teacher/sections/:sectionId/question-papers',
        builder: (context, state) => TeacherPaperBuilderScreen(
          sectionId: state.pathParameters['sectionId']!,
        ),
      ),
      GoRoute(
        path: '/teacher/sections/:sectionId/marks',
        builder: (context, state) => TeacherEnterMarksScreen(
          sectionId: state.pathParameters['sectionId']!,
        ),
      ),
      GoRoute(
        path: '/parent/academics',
        builder: (context, state) => const ParentHomeworkQuizScreen(),
      ),
      GoRoute(
        path: '/parent/report-card',
        builder: (context, state) => const ParentReportCardScreen(),
      ),
      GoRoute(
        path: '/parent/fees',
        builder: (context, state) => const ParentFeesScreen(),
      ),
      GoRoute(
        path: '/parent/concerns',
        builder: (context, state) => const ParentConcernsScreen(),
      ),
      GoRoute(
        path: '/parent/trust',
        builder: (context, state) => const ParentTrustDashboardScreen(),
      ),
      GoRoute(
        path: '/teacher/concerns',
        builder: (context, state) => const TeacherConcernsScreen(),
      ),
      GoRoute(
        path: '/student/resources',
        builder: (context, state) => const StudentResourcesScreen(),
      ),
      GoRoute(
        path: '/student/quizzes',
        builder: (context, state) => const StudentQuizzesScreen(),
      ),
      GoRoute(
        path: '/student/quizzes/:quizId',
        builder: (context, state) => StudentDailyQuizScreen(
          quizId: state.pathParameters['quizId']!,
        ),
      ),
      GoRoute(
        path: '/student/results',
        builder: (context, state) => const StudentResultsScreen(),
      ),
      GoRoute(
        path: '/student/study-mode',
        builder: (context, state) => const StudentStudyModeScreen(),
      ),
      GoRoute(
        path: '/student/mind-maps',
        builder: (context, state) => const StudentMindMapsScreen(),
      ),
      GoRoute(
        path: '/student/model-papers',
        builder: (context, state) => const StudentModelPapersScreen(),
      ),
      GoRoute(
        path: '/student/model-papers/:paperId',
        builder: (context, state) => StudentModelPaperPracticeScreen(
          paperId: state.pathParameters['paperId']!,
        ),
      ),
      GoRoute(
        path: '/student/homework',
        builder: (context, state) => const StudentHomeworkScreen(),
      ),
      GoRoute(
        path: '/student/doubts',
        builder: (context, state) => const StudentDoubtsScreen(),
      ),
      GoRoute(
        path: '/student/doubts/:threadId',
        builder: (context, state) => StudentDoubtDetailScreen(
          threadId: state.pathParameters['threadId']!,
        ),
      ),
      GoRoute(
        path: '/student/lesson-check/:topicId',
        builder: (context, state) => StudentLessonCheckScreen(
          topicId: state.pathParameters['topicId']!,
          topicTitle: state.uri.queryParameters['title'],
        ),
      ),
    ],
  );
});

class _RolePortalShell extends ConsumerWidget {
  const _RolePortalShell({
    required this.currentPath,
    required this.child,
  });

  final String currentPath;
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final authState = ref.watch(authControllerProvider);
    final user = authState.user;
    if (user == null || !user.role.isMobileSupported) {
      return const SizedBox.shrink();
    }

    final homeRoute = homeRouteForRole(user.role);
    final homeLabel = user.role == UserRole.parent ? l10n.homeTabLabel : l10n.todayTabLabel;
    final homeIcon = user.role == UserRole.parent ? Icons.home_outlined : Icons.today_outlined;
    final destinations = <(String route, NavigationDestination dest)>[
      (homeRoute, NavigationDestination(icon: Icon(homeIcon), label: homeLabel)),
      if (user.role == UserRole.teacher)
        (
          '/teacher/attendance',
          NavigationDestination(
            icon: const Icon(Icons.fact_check_outlined),
            label: l10n.attendanceTabLabel,
          ),
        ),
      if (user.role == UserRole.parent) ...[
        (
          '/parent/attendance',
          NavigationDestination(
            icon: const Icon(Icons.fact_check_outlined),
            label: l10n.attendanceTabLabel,
          ),
        ),
        (
          '/parent/consents',
          NavigationDestination(
            icon: const Icon(Icons.verified_user_outlined),
            label: l10n.consentsTabLabel,
          ),
        ),
      ],
      if (user.role == UserRole.student)
        (
          '/student/attendance',
          NavigationDestination(
            icon: const Icon(Icons.fact_check_outlined),
            label: l10n.attendanceTabLabel,
          ),
        ),
      (
        '/account',
        NavigationDestination(
          icon: const Icon(Icons.person_outline),
          label: l10n.accountTabLabel,
        ),
      ),
    ];
    final activeIndex = destinations.indexWhere((d) => currentPath.startsWith(d.$1));
    final selectedIndex = activeIndex >= 0 ? activeIndex : 0;

    return Scaffold(
      appBar: AppBar(
        titleSpacing: VidyaSpacing.md,
        title: Row(
          children: [
            Container(
              width: 34,
              height: 34,
              decoration: BoxDecoration(
                color: VidyaColors.primarySoft,
                borderRadius: BorderRadius.circular(VidyaRadii.sm),
              ),
              child: const Icon(
                Icons.verified_user_outlined,
                color: VidyaColors.primary,
                size: 18,
              ),
            ),
            const SizedBox(width: VidyaSpacing.sm),
            Expanded(
              child: Text(
                l10n.appTitle,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
      ),
      body: SafeArea(child: child),
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(
          border: Border(top: BorderSide(color: VidyaColors.border)),
        ),
        child: NavigationBar(
          selectedIndex: selectedIndex,
          onDestinationSelected: (index) => context.go(destinations[index].$1),
          destinations: destinations.map((d) => d.$2).toList(),
        ),
      ),
    );
  }
}
