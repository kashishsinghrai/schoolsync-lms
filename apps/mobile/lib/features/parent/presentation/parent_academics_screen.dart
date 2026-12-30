// Parent Homework & Quiz screen displaying linked child homework status and doubt counts.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../teacher/domain/homework_doubts_models.dart';
import '../application/parent_academics_controller.dart';
import '../application/parent_portal_controller.dart';
import 'parent_child_switcher.dart';

class ParentHomeworkQuizScreen extends ConsumerWidget {
  const ParentHomeworkQuizScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final portalState = ref.watch(parentPortalControllerProvider);
    final activeChild = portalState.selectedChild;

    if (activeChild == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.homeworkAndQuizTitle)),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Text(l10n.noLinkedChildrenTitle),
          ),
        ),
      );
    }

    final acadState =
        ref.watch(parentChildAcademicsControllerProvider(activeChild.studentId));
    final acadController =
        ref.read(parentChildAcademicsControllerProvider(activeChild.studentId).notifier);
    final data = acadState.data;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.homeworkAndQuizTitle)),
      body: RefreshIndicator(
        onRefresh: () => acadController.load(),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 540),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (portalState.children.length > 1) ...[
                      ParentChildSwitcher(
                        children: portalState.children,
                        selectedChild: activeChild,
                        onSelectChild: (childId) => ref
                            .read(parentPortalControllerProvider.notifier)
                            .selectChild(childId),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (acadState.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.homeworkAndQuizTitle,
                        message: acadState.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (acadState.isLoading && data == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (data != null) ...[
                      if (data.quizSummary != null) ...[
                        VidyaCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                l10n.childQuizProgressTitle,
                                style: theme.textTheme.titleMedium,
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              Wrap(
                                spacing: VidyaSpacing.lg,
                                runSpacing: VidyaSpacing.sm,
                                children: [
                                  _CountColumn(
                                    label: l10n.quizzesAttemptedLabel,
                                    count: data.quizSummary!.attemptedCount,
                                  ),
                                  _CountColumn(
                                    label: l10n.weeklyAverageLabel,
                                    count: data.quizSummary!.weeklyAveragePercent ?? 0,
                                  ),
                                ],
                              ),
                              if (data.quizSummary!.latestQuiz != null) ...[
                                const SizedBox(height: VidyaSpacing.sm),
                                Text(
                                  '${l10n.latestQuizScoreLabel}: ${data.quizSummary!.latestQuiz!.title} '
                                  '(${data.quizSummary!.latestQuiz!.percentage ?? 0}%)',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: VidyaColors.textSecondary,
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ] else if (!data.quizzesAvailable) ...[
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.info,
                          title: l10n.homeworkAndQuizTitle,
                          message: l10n.quizzesComingSoonNotice,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              l10n.childDoubtsSummaryTitle,
                              style: theme.textTheme.titleMedium,
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            Wrap(
                              spacing: VidyaSpacing.lg,
                              runSpacing: VidyaSpacing.sm,
                              children: [
                                _CountColumn(
                                  label: l10n.openDoubtsCountLabel,
                                  count: data.doubtSummary.openCount,
                                ),
                                _CountColumn(
                                  label: l10n.answeredDoubtsCountLabel,
                                  count: data.doubtSummary.answeredCount,
                                ),
                                _CountColumn(
                                  label: l10n.resolvedDoubtsCountLabel,
                                  count: data.doubtSummary.resolvedCount,
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      Text(
                        l10n.childHomeworkProgressTitle,
                        style: theme.textTheme.titleLarge,
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                      if (data.homeworkItems.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noChildHomeworkYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final hw in data.homeworkItems) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(hw.title, style: theme.textTheme.titleMedium),
                                    ),
                                    Text(
                                      hw.mySubmission == null
                                          ? (hw.isOverdue
                                              ? l10n.overdueBadge
                                              : l10n.pendingStatusLabel)
                                          : switch (hw.mySubmission!.status) {
                                              HomeworkSubmissionState.submitted =>
                                                l10n.submittedStatusLabel,
                                              HomeworkSubmissionState.late =>
                                                l10n.lateStatusLabel,
                                              HomeworkSubmissionState.graded =>
                                                l10n.gradedStatusLabel,
                                              HomeworkSubmissionState.needsRedo =>
                                                l10n.needsRedoStatusLabel,
                                              HomeworkSubmissionState.pending =>
                                                l10n.pendingStatusLabel,
                                            },
                                      style: theme.textTheme.labelMedium,
                                    ),
                                  ],
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  '${hw.subjectName} · ${DateFormat('d MMM y', localeTag).format(hw.dueAt.toLocal())}',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: VidyaColors.textSecondary,
                                  ),
                                ),
                                if (hw.mySubmission?.score != null) ...[
                                  const SizedBox(height: VidyaSpacing.xs),
                                  Text(
                                    '${l10n.scoreLabel}: ${hw.mySubmission!.score}'
                                    '${hw.maxMarks != null ? ' / ${hw.maxMarks}' : ''}',
                                    style: VidyaTypography.tabular(theme.textTheme.bodySmall),
                                  ),
                                ],
                                if (hw.mySubmission?.teacherFeedback != null &&
                                    hw.mySubmission!.teacherFeedback!.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    hw.mySubmission!.teacherFeedback!,
                                    style: theme.textTheme.bodySmall,
                                  ),
                                ],
                              ],
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                        ],
                    ],
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CountColumn extends StatelessWidget {
  const _CountColumn({required this.label, required this.count});

  final String label;
  final int count;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('$count', style: VidyaTypography.tabular(theme.textTheme.headlineMedium)),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
        ),
      ],
    );
  }
}
