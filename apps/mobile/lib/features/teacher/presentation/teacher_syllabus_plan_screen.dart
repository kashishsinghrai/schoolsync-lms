// Teacher Syllabus Plan screen displaying chapters, taught tracking, shifts, and Lesson Page entry.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_syllabus_controller.dart';
import '../domain/syllabus_models.dart';

class TeacherSyllabusPlanScreen extends ConsumerStatefulWidget {
  const TeacherSyllabusPlanScreen({super.key, required this.sectionId});

  final String sectionId;

  @override
  ConsumerState<TeacherSyllabusPlanScreen> createState() =>
      _TeacherSyllabusPlanScreenState();
}

class _TeacherSyllabusPlanScreenState
    extends ConsumerState<TeacherSyllabusPlanScreen> {
  String? _selectedSubjectId;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final planState = ref.watch(teacherSyllabusPlanControllerProvider(widget.sectionId));
    final controller =
        ref.read(teacherSyllabusPlanControllerProvider(widget.sectionId).notifier);
    final plan = planState.plan;

    final subjectMap = <String, String>{};
    if (plan != null) {
      for (final chap in plan.chapters) {
        subjectMap[chap.subjectId] = chap.subjectName;
      }
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.syllabusPlanTitle)),
      body: RefreshIndicator(
        onRefresh: () => controller.load(
          sectionId: widget.sectionId,
          subjectId: _selectedSubjectId,
        ),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 560),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (plan != null) ...[
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(plan.sectionDisplayName, style: theme.textTheme.titleLarge),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(
                              plan.academicYearName,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Expanded(
                                  child: Text(
                                    l10n.syllabusPlanSubtitle,
                                    style: theme.textTheme.bodySmall,
                                  ),
                                ),
                                const SizedBox(width: VidyaSpacing.sm),
                                Text(
                                  '${plan.completionPercent}%',
                                  style: VidyaTypography.tabular(theme.textTheme.titleMedium),
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.xs),
                            LinearProgressIndicator(
                              value: (plan.completionPercent.clamp(0, 100)) / 100,
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (subjectMap.length > 1) ...[
                      Wrap(
                        spacing: VidyaSpacing.sm,
                        runSpacing: VidyaSpacing.xs,
                        children: [
                          ChoiceChip(
                            label: Text(l10n.allSubjectsOption),
                            selected: _selectedSubjectId == null,
                            onSelected: (_) {
                              setState(() => _selectedSubjectId = null);
                              controller.load(sectionId: widget.sectionId);
                            },
                          ),
                          for (final entry in subjectMap.entries)
                            ChoiceChip(
                              label: Text(entry.value),
                              selected: _selectedSubjectId == entry.key,
                              onSelected: (_) {
                                setState(() => _selectedSubjectId = entry.key);
                                controller.load(
                                  sectionId: widget.sectionId,
                                  subjectId: entry.key,
                                );
                              },
                            ),
                        ],
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (planState.statusBanner != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.success,
                        title: planState.statusBanner!,
                        message: l10n.topicMarkedTaughtSuccess,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (planState.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.syllabusPlanTitle,
                        message: planState.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (planState.isLoading && plan == null)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (plan == null || plan.chapters.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noSyllabusYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final chapter in plan.chapters) ...[
                        _ChapterCard(
                          chapter: chapter,
                          sectionId: widget.sectionId,
                          isMutating: planState.isMutating,
                          onMarkTaught: controller.markTopicTaughtToday,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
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

class _ChapterCard extends StatelessWidget {
  const _ChapterCard({
    required this.chapter,
    required this.sectionId,
    required this.isMutating,
    required this.onMarkTaught,
  });

  final SyllabusChapterSummary chapter;
  final String sectionId;
  final bool isMutating;
  final Future<bool> Function(String topicId) onMarkTaught;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '${chapter.subjectName} · ${chapter.termLabel}',
                      style: theme.textTheme.labelMedium?.copyWith(
                        color: VidyaColors.primary,
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.xs),
                    Text(
                      'Ch ${chapter.sequenceNo}: ${chapter.title}',
                      style: theme.textTheme.titleMedium,
                    ),
                  ],
                ),
              ),
              Text(
                '${chapter.completedTopics}/${chapter.totalTopics}',
                style: VidyaTypography.tabular(theme.textTheme.labelLarge),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            '${chapter.plannedStartDate} → ${chapter.shiftedEndDate ?? chapter.plannedEndDate}',
            style: VidyaTypography.tabular(
              theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
            ),
          ),
          if (chapter.pendingShiftDays > 0 || chapter.approvedShiftDays > 0) ...[
            const SizedBox(height: VidyaSpacing.xs),
            Wrap(
              spacing: VidyaSpacing.xs,
              children: [
                if (chapter.pendingShiftDays > 0)
                  _StatusPill(
                    label: l10n.shiftPendingBadge(chapter.pendingShiftDays),
                    bgColor: VidyaColors.warningSoft,
                    fgColor: VidyaColors.warning,
                  ),
                if (chapter.approvedShiftDays > 0)
                  _StatusPill(
                    label: l10n.shiftApprovedBadge(chapter.approvedShiftDays),
                    bgColor: VidyaColors.primarySoft,
                    fgColor: VidyaColors.primary,
                  ),
              ],
            ),
          ],
          const SizedBox(height: VidyaSpacing.md),
          for (final topic in chapter.topics) ...[
            Container(
              padding: const EdgeInsets.all(VidyaSpacing.sm),
              margin: const EdgeInsets.only(bottom: VidyaSpacing.sm),
              decoration: BoxDecoration(
                color: VidyaColors.surfaceSubtle,
                borderRadius: BorderRadius.circular(VidyaRadii.sm),
                border: Border.all(color: VidyaColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${topic.sequenceNo}. ${topic.title}',
                          style: theme.textTheme.titleSmall,
                        ),
                      ),
                      _StatusPill(
                        label: switch (topic.status) {
                          SyllabusProgressStatus.completed => l10n.lessonTaughtStatus,
                          SyllabusProgressStatus.shifted => l10n.lessonShiftedStatus,
                          SyllabusProgressStatus.inProgress => l10n.lessonInProgressStatus,
                          SyllabusProgressStatus.planned => l10n.lessonPlannedStatus,
                        },
                        bgColor: topic.isCompleted
                            ? VidyaColors.successSoft
                            : VidyaColors.primarySoft,
                        fgColor: topic.isCompleted
                            ? VidyaColors.success
                            : VidyaColors.primary,
                      ),
                    ],
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    topic.taughtDate ?? topic.shiftedDate ?? topic.plannedDate,
                    style: VidyaTypography.tabular(
                      theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.sm),
                  Row(
                    children: [
                      if (!topic.isCompleted)
                        Expanded(
                          child: FilledButton(
                            onPressed: isMutating ? null : () => onMarkTaught(topic.id),
                            child: Text(l10n.markTaughtTodayButton),
                          ),
                        ),
                      if (!topic.isCompleted) const SizedBox(width: VidyaSpacing.sm),
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () => context.push(
                            '/teacher/lessons/${topic.id}'
                            '?sectionId=$sectionId&chapterId=${chapter.id}',
                          ),
                          child: Text(l10n.openLessonPageButton),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _StatusPill extends StatelessWidget {
  const _StatusPill({
    required this.label,
    required this.bgColor,
    required this.fgColor,
  });

  final String label;
  final Color bgColor;
  final Color fgColor;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
      ),
      child: Text(
        label,
        style: theme.textTheme.labelSmall?.copyWith(color: fgColor),
      ),
    );
  }
}
