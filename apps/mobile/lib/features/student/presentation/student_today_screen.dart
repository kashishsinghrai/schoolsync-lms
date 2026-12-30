// Stitch-aligned Student Today screen featuring text-only Student Identity card and attendance snapshot.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_portal_controller.dart';

/// Displays student identity (text-only `student_card_code`, no QR) and current attendance summary.
class StudentTodayScreen extends ConsumerWidget {
  const StudentTodayScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final authState = ref.watch(authControllerProvider);
    final portalState = ref.watch(studentPortalControllerProvider);
    final controller = ref.read(studentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final user = authState.user;
    final school = authState.school;
    final profile = authState.studentProfile;
    final report = portalState.report;

    final admissionNumber =
        report?.admissionNumber ?? profile?.admissionNumber ?? l10n.unavailableValue;
    final cardCode =
        report?.studentCardCode ?? profile?.studentCardCode ?? l10n.unavailableValue;
    final gradeLevel = report?.gradeLevel ?? profile?.gradeLevel;
    final latestEntry = portalState.items.isNotEmpty ? portalState.items.first : null;
    final studentDisplayName = report?.fullName ?? user?.fullName ?? l10n.roleStudent;

    if (portalState.isConsentBlocked) {
      return _ConsentGateNotice(
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return RefreshIndicator(
      onRefresh: () => controller.loadAttendance(),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    l10n.welcomeStudentGreeting(studentDisplayName),
                    style: theme.textTheme.displaySmall,
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    school != null
                        ? l10n.studentPortalForSchool(school.name)
                        : l10n.studentPortalFallback,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                l10n.studentIdentityTitle,
                                style: theme.textTheme.titleLarge,
                              ),
                            ),
                            if (gradeLevel != null)
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: VidyaSpacing.sm,
                                  vertical: VidyaSpacing.xs,
                                ),
                                decoration: BoxDecoration(
                                  color: VidyaColors.primarySoft,
                                  borderRadius: BorderRadius.circular(VidyaRadii.sm),
                                ),
                                child: Text(
                                  l10n.gradeWithLevel(gradeLevel),
                                  style: theme.textTheme.labelMedium?.copyWith(
                                    color: VidyaColors.primary,
                                  ),
                                ),
                              ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        _StudentIdField(
                          label: l10n.studentNameLabel,
                          value: studentDisplayName,
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        _StudentIdField(
                          label: l10n.admissionNumberLabel,
                          value: admissionNumber,
                          monospace: true,
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        _StudentIdField(
                          key: const ValueKey('student-card-code-text'),
                          label: l10n.studentCardCodeLabel,
                          value: cardCode,
                          monospace: true,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                l10n.myAttendanceCardTitle,
                                style: theme.textTheme.titleLarge,
                              ),
                            ),
                            TextButton(
                              onPressed: () => context.go('/student/attendance'),
                              child: Text(l10n.fullHistoryButton),
                            ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        if (portalState.isLoading && report == null)
                          const Padding(
                            padding: EdgeInsets.symmetric(vertical: VidyaSpacing.md),
                            child: Center(child: CircularProgressIndicator()),
                          )
                        else if (portalState.errorMessage != null && report == null)
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              VidyaAlertBanner(
                                variant: VidyaAlertVariant.error,
                                title: l10n.couldNotLoadAttendanceTitle,
                                message: portalState.errorMessage!,
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              FilledButton(
                                onPressed: () => controller.loadAttendance(),
                                child: Text(l10n.retryButton),
                              ),
                            ],
                          )
                        else if (report != null) ...[
                          if (latestEntry != null)
                            Container(
                              width: double.infinity,
                              padding: const EdgeInsets.all(VidyaSpacing.sm),
                              decoration: BoxDecoration(
                                color: VidyaColors.surfaceSubtle,
                                borderRadius: BorderRadius.circular(VidyaRadii.sm),
                                border: Border.all(color: VidyaColors.border),
                              ),
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(
                                    l10n.latestAttendanceLabel(
                                      formatHumanDate(
                                        latestEntry.attendanceDate,
                                        localeTag: localeTag,
                                      ),
                                    ),
                                    style: theme.textTheme.bodyMedium,
                                  ),
                                  Text(
                                    latestEntry.isNotMarked
                                        ? l10n.statusNotMarked
                                        : localizedAttendanceStatus(l10n, latestEntry.status!),
                                    style: theme.textTheme.labelLarge?.copyWith(
                                      color: latestEntry.isNotMarked
                                          ? VidyaColors.textSecondary
                                          : latestEntry.status == AttendanceStatus.present
                                              ? VidyaColors.success
                                              : VidyaColors.textPrimary,
                                    ),
                                  ),
                                ],
                              ),
                            )
                          else
                            Text(
                              l10n.noMarksThisMonth,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                          const SizedBox(height: VidyaSpacing.md),
                          Wrap(
                            spacing: VidyaSpacing.md,
                            runSpacing: VidyaSpacing.sm,
                            children: [
                              _MetricTile(
                                label: l10n.statusPresent,
                                count: report.summary.presentCount,
                              ),
                              _MetricTile(
                                label: l10n.statusAbsent,
                                count: report.summary.absentCount,
                              ),
                              _MetricTile(
                                label: l10n.statusLate,
                                count: report.summary.lateCount,
                              ),
                              _MetricTile(
                                label: l10n.statusNotMarked,
                                count: report.summary.notMarkedCount,
                              ),
                            ],
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.go('/student/attendance'),
                              icon: const Icon(Icons.fact_check_outlined, size: 18),
                              label: Text(l10n.viewAttendanceButton),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          l10n.learningResourcesTitle,
                          style: theme.textTheme.titleLarge,
                        ),
                        const SizedBox(height: VidyaSpacing.xs),
                        Text(
                          l10n.learningResourcesSubtitle,
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        FilledButton.tonalIcon(
                          onPressed: () => context.push('/student/resources'),
                          icon: const Icon(Icons.library_books_outlined, size: 18),
                          label: Text(l10n.openLearningResourcesButton),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => context.push('/student/homework'),
                                icon: const Icon(Icons.assignment_outlined, size: 18),
                                label: Text(l10n.myHomeworkTitle),
                              ),
                            ),
                            const SizedBox(width: VidyaSpacing.sm),
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => context.push('/student/doubts'),
                                icon: const Icon(Icons.help_outline, size: 18),
                                label: Text(l10n.askDoubtTitle),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => context.push('/student/quizzes'),
                                icon: const Icon(Icons.quiz_outlined, size: 18),
                                label: Text(l10n.dailyQuizTitle),
                              ),
                            ),
                            const SizedBox(width: VidyaSpacing.sm),
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => context.push('/student/results'),
                                icon: const Icon(Icons.assessment_outlined, size: 18),
                                label: Text(l10n.resultsTitle),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        OutlinedButton.icon(
                          onPressed: () => context.push('/student/study-mode'),
                          icon: const Icon(Icons.timer_outlined, size: 18),
                          label: Text(l10n.studyModeTitle),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StudentIdField extends StatelessWidget {
  const _StudentIdField({
    super.key,
    required this.label,
    required this.value,
    this.monospace = false,
  });

  final String label;
  final String value;
  final bool monospace;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(
        horizontal: VidyaSpacing.md,
        vertical: VidyaSpacing.sm,
      ),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: VidyaColors.border),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: theme.textTheme.bodySmall?.copyWith(
              color: VidyaColors.textSecondary,
            ),
          ),
          const SizedBox(width: VidyaSpacing.md),
          Flexible(
            child: SelectableText(
              value,
              textAlign: TextAlign.right,
              style: monospace
                  ? VidyaTypography.tabular(theme.textTheme.titleMedium)
                  : theme.textTheme.titleMedium,
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricTile extends StatelessWidget {
  const _MetricTile({required this.label, required this.count});

  final String label;
  final int count;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '$count',
          style: VidyaTypography.tabular(theme.textTheme.headlineMedium),
        ),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(
            color: VidyaColors.textSecondary,
          ),
        ),
      ],
    );
  }
}

class _ConsentGateNotice extends StatelessWidget {
  const _ConsentGateNotice({required this.onSignOut});

  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: VidyaCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                VidyaAlertBanner(
                  variant: VidyaAlertVariant.warning,
                  title: l10n.parentalConsentGateTitle,
                  message: l10n.parentalConsentGateTodayBody,
                ),
                const SizedBox(height: VidyaSpacing.md),
                FilledButton(
                  onPressed: onSignOut,
                  child: Text(l10n.returnToSignInButton),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
