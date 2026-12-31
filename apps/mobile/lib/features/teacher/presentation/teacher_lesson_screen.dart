// Teacher Lesson Page screen for editing summary notes, AI summary draft, resource approvals, and pulse.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_syllabus_controller.dart';
import '../domain/syllabus_models.dart';

class TeacherLessonScreen extends ConsumerStatefulWidget {
  const TeacherLessonScreen({
    super.key,
    required this.topicId,
    required this.chapterId,
    required this.sectionId,
  });

  final String topicId;
  final String chapterId;
  final String sectionId;

  @override
  ConsumerState<TeacherLessonScreen> createState() => _TeacherLessonScreenState();
}

class _TeacherLessonScreenState extends ConsumerState<TeacherLessonScreen> {
  final _notesController = TextEditingController();
  bool _shareWithStudents = false;
  bool _hydratedNotes = false;

  LessonRouteArgs get _routeArgs => (
        topicId: widget.topicId,
        chapterId: widget.chapterId,
        sectionId: widget.sectionId,
      );

  @override
  void dispose() {
    _notesController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final lessonState = ref.watch(teacherLessonControllerProvider(_routeArgs));
    final controller = ref.read(teacherLessonControllerProvider(_routeArgs).notifier);

    final topic = lessonState.topic;
    if (topic != null && !_hydratedNotes) {
      _notesController.text = topic.summaryNotes ?? '';
      _shareWithStudents = topic.summaryShared;
      _hydratedNotes = true;
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.lessonPageTitle)),
      body: RefreshIndicator(
        onRefresh: controller.load,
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
                    if (lessonState.isLoading && topic == null)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else ...[
                      if (lessonState.errorMessage != null) ...[
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.error,
                          title: l10n.lessonPageTitle,
                          message: lessonState.errorMessage!,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      if (lessonState.feedbackMessage != null) ...[
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.success,
                          title: l10n.notesSavedSuccess,
                          message: l10n.notesSavedSuccess,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              lessonState.chapterTitle,
                              style: theme.textTheme.labelMedium?.copyWith(
                                color: VidyaColors.primary,
                              ),
                            ),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(
                              topic?.title ?? l10n.lessonPageTitle,
                              style: theme.textTheme.titleLarge,
                            ),
                            if (widget.sectionId.isNotEmpty) ...[
                              const SizedBox(height: VidyaSpacing.sm),
                              OutlinedButton.icon(
                                onPressed: () => context.push(
                                  '/teacher/sections/${widget.sectionId}/question-papers',
                                ),
                                icon: const Icon(Icons.quiz_outlined, size: 18),
                                label: Text(l10n.dailyLessonQuizAction),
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
                            Text(l10n.lessonNotesTitle, style: theme.textTheme.titleMedium),
                            const SizedBox(height: VidyaSpacing.sm),
                            TextField(
                              controller: _notesController,
                              maxLines: 5,
                              decoration: InputDecoration(
                                hintText: l10n.lessonNotesHint,
                                border: const OutlineInputBorder(),
                              ),
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    l10n.shareNotesWithStudentsLabel,
                                    style: theme.textTheme.bodyMedium,
                                  ),
                                ),
                                Switch(
                                  value: _shareWithStudents,
                                  onChanged: (value) =>
                                      setState(() => _shareWithStudents = value),
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            Row(
                              children: [
                                Expanded(
                                  child: OutlinedButton.icon(
                                    onPressed: lessonState.isDraftingAi
                                        ? null
                                        : () => controller.generateAiDraft(
                                              rawOutline: _notesController.text,
                                            ),
                                    icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                                    label: Text(
                                      lessonState.isDraftingAi
                                          ? l10n.draftingSummaryLabel
                                          : l10n.draftAiSummaryButton,
                                    ),
                                  ),
                                ),
                                const SizedBox(width: VidyaSpacing.sm),
                                Expanded(
                                  child: FilledButton(
                                    onPressed: lessonState.isSavingNotes
                                        ? null
                                        : () => controller.saveNotes(
                                              summaryNotes: _notesController.text,
                                              summaryShared: _shareWithStudents,
                                            ),
                                    child: Text(l10n.saveNotesButton),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      if (lessonState.aiDraft != null) ...[
                        const SizedBox(height: VidyaSpacing.md),
                        VidyaCard(
                          borderColor: VidyaColors.warning.withValues(alpha: 0.45),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              VidyaBoundaryBadge.aiDraft(label: l10n.aiDraftReviewBadge),
                              const SizedBox(height: VidyaSpacing.sm),
                              Text(l10n.aiSummaryDraftTitle, style: theme.textTheme.titleMedium),
                              const SizedBox(height: VidyaSpacing.xs),
                              Text(
                                l10n.aiSummaryDraftDisclaimer,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.warning,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              Text(
                                lessonState.aiDraft!.simpleSummary,
                                style: theme.textTheme.bodyMedium,
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              for (final concept in lessonState.aiDraft!.keyConcepts)
                                Text('• $concept', style: theme.textTheme.bodySmall),
                              const SizedBox(height: VidyaSpacing.md),
                              FilledButton.tonal(
                                onPressed: () {
                                  final draft = lessonState.aiDraft!;
                                  final buffer = StringBuffer(draft.simpleSummary);
                                  if (draft.keyConcepts.isNotEmpty) {
                                    buffer.write('\n\nKey points:\n');
                                    for (final c in draft.keyConcepts) {
                                      buffer.write('- $c\n');
                                    }
                                  }
                                  buffer.write('\nExample: ${draft.realWorldExample}');
                                  setState(() {
                                    _notesController.text = buffer.toString().trim();
                                  });
                                },
                                child: Text(l10n.applySummaryToNotesButton),
                              ),
                            ],
                          ),
                        ),
                      ],
                      const SizedBox(height: VidyaSpacing.md),
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(
                              l10n.learningResourcesSectionTitle,
                              style: theme.textTheme.titleMedium,
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            if (lessonState.resources.isEmpty)
                              Text(
                                l10n.noResourcesForChapter,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              )
                            else
                              for (final res in lessonState.resources) ...[
                                Container(
                                  margin: const EdgeInsets.only(bottom: VidyaSpacing.sm),
                                  padding: const EdgeInsets.all(VidyaSpacing.sm),
                                  decoration: BoxDecoration(
                                    color: VidyaColors.surfaceSubtle,
                                    borderRadius: BorderRadius.circular(VidyaRadii.sm),
                                    border: Border.all(color: VidyaColors.border),
                                  ),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.stretch,
                                    children: [
                                      Text(res.title, style: theme.textTheme.titleSmall),
                                      const SizedBox(height: VidyaSpacing.xs),
                                      Text(
                                        [
                                          res.resourceType,
                                          if (res.providerLabel != null) res.providerLabel!,
                                          switch (res.approvalStatus) {
                                            ResourceApprovalState.approved =>
                                              l10n.resourceApprovedStatus,
                                            ResourceApprovalState.skipped =>
                                              l10n.resourceSkippedStatus,
                                            ResourceApprovalState.suggested =>
                                              l10n.resourceSuggestedStatus,
                                          },
                                        ].join(' · '),
                                        style: theme.textTheme.bodySmall?.copyWith(
                                          color: VidyaColors.textSecondary,
                                        ),
                                      ),
                                      const SizedBox(height: VidyaSpacing.sm),
                                      Row(
                                        children: [
                                          if (res.approvalStatus != ResourceApprovalState.approved)
                                            Expanded(
                                              child: FilledButton(
                                                onPressed: () => controller.setResourceApproval(
                                                  resourceId: res.id,
                                                  status: ResourceApprovalState.approved,
                                                ),
                                                child: Text(l10n.approveResourceButton),
                                              ),
                                            ),
                                          if (res.approvalStatus != ResourceApprovalState.approved &&
                                              res.approvalStatus != ResourceApprovalState.skipped)
                                            const SizedBox(width: VidyaSpacing.sm),
                                          if (res.approvalStatus != ResourceApprovalState.skipped)
                                            Expanded(
                                              child: OutlinedButton(
                                                onPressed: () => controller.setResourceApproval(
                                                  resourceId: res.id,
                                                  status: ResourceApprovalState.skipped,
                                                ),
                                                child: Text(l10n.skipResourceButton),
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
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (lessonState.checkSummary != null)
                        VidyaCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Text(l10n.studentPulseTitle, style: theme.textTheme.titleMedium),
                              const SizedBox(height: VidyaSpacing.sm),
                              Wrap(
                                spacing: VidyaSpacing.lg,
                                runSpacing: VidyaSpacing.sm,
                                children: [
                                  _PulseStat(
                                    label: l10n.understandingUnderstood,
                                    count: lessonState.checkSummary!.understoodCount,
                                  ),
                                  _PulseStat(
                                    label: l10n.understandingPartly,
                                    count: lessonState.checkSummary!.partlyCount,
                                  ),
                                  _PulseStat(
                                    label: l10n.understandingNeedsHelp,
                                    count: lessonState.checkSummary!.needsHelpCount,
                                  ),
                                ],
                              ),
                              if (lessonState.checkSummary!.trickyNotes.isNotEmpty) ...[
                                const SizedBox(height: VidyaSpacing.md),
                                for (final note in lessonState.checkSummary!.trickyNotes)
                                  Padding(
                                    padding: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                                    child: Text('“$note”', style: theme.textTheme.bodySmall),
                                  ),
                              ],
                            ],
                          ),
                        ),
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

class _PulseStat extends StatelessWidget {
  const _PulseStat({required this.label, required this.count});

  final String label;
  final int count;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('$count', style: VidyaTypography.tabular(theme.textTheme.titleLarge)),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
        ),
      ],
    );
  }
}
