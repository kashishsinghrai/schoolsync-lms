// Teacher Homework & Submissions screens for creating tasks, grading work, and sending reminders.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/attachments/attachment_models.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_homework_doubts_controller.dart';
import '../domain/homework_doubts_models.dart';

class TeacherSectionHomeworkScreen extends ConsumerWidget {
  const TeacherSectionHomeworkScreen({super.key, required this.sectionId});

  final String sectionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final state = ref.watch(teacherSectionHomeworkControllerProvider(sectionId));
    final controller =
        ref.read(teacherSectionHomeworkControllerProvider(sectionId).notifier);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.homeworkAndSubmissionsTitle)),
      floatingActionButton: state.subjects.isEmpty
          ? null
          : FloatingActionButton.extended(
              onPressed: () => _openCreateHomeworkDialog(context, ref, state),
              icon: const Icon(Icons.add),
              label: Text(l10n.createHomeworkButton),
            ),
      body: RefreshIndicator(
        onRefresh: () => controller.load(),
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
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.homeworkAndSubmissionsTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && state.items.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (state.items.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noHomeworkForSection,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final hw in state.items) ...[
                        _TeacherHomeworkCard(
                          homework: hw,
                          localeTag: localeTag,
                          onOpenSubmissions: () =>
                              context.push('/teacher/homework/${hw.id}/submissions'),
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

  Future<void> _openCreateHomeworkDialog(
    BuildContext context,
    WidgetRef ref,
    TeacherSectionHomeworkState state,
  ) async {
    final l10n = AppLocalizations.of(context);
    final subjects = state.subjects;
    if (subjects.isEmpty) {
      return;
    }

    var selectedSubjectId = subjects.first.subjectId;
    final titleCtrl = TextEditingController();
    final instructionsCtrl = TextEditingController();
    final maxMarksCtrl = TextEditingController();
    var dueInDays = 2;
    PickedAttachmentBytes? pickedFile;
    final picker = ref.read(attachmentPickerProvider);

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) => AlertDialog(
          title: Text(l10n.createHomeworkButton),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: selectedSubjectId,
                  decoration: InputDecoration(labelText: l10n.selectSubjectLabel),
                  items: [
                    for (final s in subjects)
                      DropdownMenuItem(
                        value: s.subjectId,
                        child: Text(s.subjectName),
                      ),
                  ],
                  onChanged: (val) {
                    if (val != null) {
                      setModalState(() => selectedSubjectId = val);
                    }
                  },
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: titleCtrl,
                  decoration: InputDecoration(labelText: l10n.homeworkTitleLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: instructionsCtrl,
                  maxLines: 3,
                  decoration: InputDecoration(labelText: l10n.homeworkInstructionsLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: maxMarksCtrl,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(labelText: l10n.maxMarksLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                DropdownButtonFormField<int>(
                  initialValue: dueInDays,
                  decoration: const InputDecoration(labelText: 'Due window'),
                  items: const [
                    DropdownMenuItem(value: 1, child: Text('Due in 1 day')),
                    DropdownMenuItem(value: 2, child: Text('Due in 2 days')),
                    DropdownMenuItem(value: 5, child: Text('Due in 5 days')),
                    DropdownMenuItem(value: 7, child: Text('Due in 7 days')),
                  ],
                  onChanged: (val) {
                    if (val != null) {
                      setModalState(() => dueInDays = val);
                    }
                  },
                ),
                if (picker != null) ...[
                  const SizedBox(height: VidyaSpacing.sm),
                  OutlinedButton.icon(
                    onPressed: () async {
                      final selected = await picker();
                      if (selected != null) {
                        setModalState(() => pickedFile = selected);
                      }
                    },
                    icon: const Icon(Icons.attach_file, size: 18),
                    label: Text(pickedFile?.filename ?? l10n.attachFileButton),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: Text(l10n.cancelButton),
            ),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
              onPressed: () async {
                final title = titleCtrl.text.trim();
                final instructions = instructionsCtrl.text.trim();
                if (title.length < 3 || instructions.length < 3) {
                  return;
                }
                final parsedMarks = int.tryParse(maxMarksCtrl.text.trim());
                final attachmentKeys = <String>[];
                if (pickedFile != null) {
                  final uploaded = await ref
                      .read(attachmentRepositoryProvider)
                      .uploadAttachment(pickedFile!);
                  attachmentKeys.add(uploaded.storageKey);
                }
                final ok = await ref
                    .read(teacherSectionHomeworkControllerProvider(sectionId).notifier)
                    .createHomework(
                      subjectId: selectedSubjectId,
                      title: title,
                      instructions: instructions,
                      dueAt: DateTime.now().toUtc().add(Duration(days: dueInDays)),
                      maxMarks: parsedMarks,
                      attachmentKeys: attachmentKeys,
                    );
                if (ok && dialogContext.mounted) {
                  Navigator.of(dialogContext).pop();
                }
              },
              child: Text(l10n.createHomeworkButton),
            ),
          ],
        ),
      ),
    );
  }
}

class _TeacherHomeworkCard extends StatelessWidget {
  const _TeacherHomeworkCard({
    required this.homework,
    required this.localeTag,
    required this.onOpenSubmissions,
  });

  final TeacherHomeworkItem homework;
  final String localeTag;
  final VoidCallback onOpenSubmissions;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final dueLabel = DateFormat('d MMM y', localeTag).format(homework.dueAt.toLocal());

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(homework.title, style: theme.textTheme.titleMedium),
              ),
              _HomeworkStatusBadge(status: homework.status),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            '${homework.subjectName} · $dueLabel'
            '${homework.maxMarks != null ? ' · ${homework.maxMarks} marks' : ''}',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          Text(homework.instructions, style: theme.textTheme.bodyMedium),
          const SizedBox(height: VidyaSpacing.md),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '${homework.submittedCount}/${homework.totalEnrolled} · ${l10n.gradedStatusLabel}: ${homework.gradedCount}',
                style: VidyaTypography.tabular(theme.textTheme.bodySmall),
              ),
              FilledButton.tonalIcon(
                style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                onPressed: onOpenSubmissions,
                icon: const Icon(Icons.assignment_turned_in_outlined, size: 18),
                label: Text(l10n.submissionsLabel),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _HomeworkStatusBadge extends StatelessWidget {
  const _HomeworkStatusBadge({required this.status});

  final HomeworkLifecycleStatus status;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final (label, color) = switch (status) {
      HomeworkLifecycleStatus.published => (l10n.homeworkStatusPublished, VidyaColors.success),
      HomeworkLifecycleStatus.draft => (l10n.homeworkStatusDraft, VidyaColors.textSecondary),
      HomeworkLifecycleStatus.closed => (l10n.homeworkStatusClosed, VidyaColors.primary),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelSmall?.copyWith(color: color),
      ),
    );
  }
}

class TeacherHomeworkSubmissionsScreen extends ConsumerWidget {
  const TeacherHomeworkSubmissionsScreen({super.key, required this.homeworkId});

  final String homeworkId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(teacherHomeworkSubmissionsControllerProvider(homeworkId));
    final controller =
        ref.read(teacherHomeworkSubmissionsControllerProvider(homeworkId).notifier);
    final page = state.page;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.submissionsLabel)),
      body: RefreshIndicator(
        onRefresh: () => controller.load(),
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
                    if (state.bannerMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.success,
                        title: l10n.submissionsLabel,
                        message: state.bannerMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.submissionsLabel,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (page != null) ...[
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(page.homework.title, style: theme.textTheme.titleLarge),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(
                              '${page.homework.className} ${page.homework.sectionName} · ${page.homework.subjectName}',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      for (final student in page.items) ...[
                        _RosterSubmissionCard(
                          homework: page.homework,
                          student: student,
                          isBusy: state.isSaving,
                          onRemind: () => controller.sendReminder(
                            student.studentId,
                            l10n.reminderSentSuccess,
                          ),
                          onGrade: () => _openGradeDialog(
                            context,
                            ref,
                            homework: page.homework,
                            student: student,
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                      ],
                    ] else if (state.isLoading)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _openGradeDialog(
    BuildContext context,
    WidgetRef ref, {
    required TeacherHomeworkItem homework,
    required TeacherHomeworkRosterStudent student,
  }) async {
    if (student.submissionId == null) {
      return;
    }
    final l10n = AppLocalizations.of(context);
    var status = 'GRADED';
    final scoreCtrl = TextEditingController(
      text: student.score != null ? '${student.score}' : '',
    );
    final feedbackCtrl = TextEditingController(text: student.teacherFeedback ?? '');

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) => AlertDialog(
          title: Text('${l10n.gradeSubmissionButton}: ${student.studentName}'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: status,
                  items: [
                    DropdownMenuItem(value: 'GRADED', child: Text(l10n.gradedStatusLabel)),
                    DropdownMenuItem(
                      value: 'NEEDS_REDO',
                      child: Text(l10n.needsRedoStatusLabel),
                    ),
                  ],
                  onChanged: (val) {
                    if (val != null) {
                      setModalState(() => status = val);
                    }
                  },
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: scoreCtrl,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: homework.maxMarks != null
                        ? '${l10n.scoreLabel} (0 - ${homework.maxMarks})'
                        : l10n.scoreLabel,
                  ),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: feedbackCtrl,
                  maxLines: 3,
                  decoration: InputDecoration(labelText: l10n.feedbackLabel),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: Text(l10n.cancelButton),
            ),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
              onPressed: () async {
                final scoreText = scoreCtrl.text.trim();
                final parsedScore = scoreText.isEmpty ? null : int.tryParse(scoreText);
                final ok = await ref
                    .read(teacherHomeworkSubmissionsControllerProvider(homeworkId).notifier)
                    .grade(
                      submissionId: student.submissionId!,
                      status: status,
                      score: parsedScore,
                      feedback: feedbackCtrl.text,
                    );
                if (ok && dialogContext.mounted) {
                  Navigator.of(dialogContext).pop();
                }
              },
              child: Text(l10n.saveGradeButton),
            ),
          ],
        ),
      ),
    );
  }
}

class _RosterSubmissionCard extends StatelessWidget {
  const _RosterSubmissionCard({
    required this.homework,
    required this.student,
    required this.isBusy,
    required this.onRemind,
    required this.onGrade,
  });

  final TeacherHomeworkItem homework;
  final TeacherHomeworkRosterStudent student;
  final bool isBusy;
  final VoidCallback onRemind;
  final VoidCallback onGrade;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final statusLabel = switch (student.status) {
      HomeworkSubmissionState.pending => l10n.pendingStatusLabel,
      HomeworkSubmissionState.submitted => l10n.submittedStatusLabel,
      HomeworkSubmissionState.late => l10n.lateStatusLabel,
      HomeworkSubmissionState.graded => l10n.gradedStatusLabel,
      HomeworkSubmissionState.needsRedo => l10n.needsRedoStatusLabel,
    };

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
                    Text(student.studentName, style: theme.textTheme.titleSmall),
                    Text(
                      student.rollNumber != null
                          ? 'Roll #${student.rollNumber} · ${student.admissionNumber}'
                          : student.admissionNumber,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              Text(statusLabel, style: theme.textTheme.labelMedium),
            ],
          ),
          if (student.submissionText != null && student.submissionText!.isNotEmpty) ...[
            const SizedBox(height: VidyaSpacing.xs),
            Text(student.submissionText!, style: theme.textTheme.bodyMedium),
          ],
          if (student.score != null) ...[
            const SizedBox(height: VidyaSpacing.xs),
            Text(
              '${l10n.scoreLabel}: ${student.score}'
              '${homework.maxMarks != null ? ' / ${homework.maxMarks}' : ''}',
              style: VidyaTypography.tabular(theme.textTheme.bodySmall),
            ),
          ],
          const SizedBox(height: VidyaSpacing.sm),
          Wrap(
            spacing: VidyaSpacing.sm,
            runSpacing: VidyaSpacing.xs,
            children: [
              if (student.submissionId != null)
                FilledButton.tonalIcon(
                  style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                  onPressed: isBusy ? null : onGrade,
                  icon: const Icon(Icons.rate_review_outlined, size: 18),
                  label: Text(l10n.gradeSubmissionButton),
                ),
              if (student.status != HomeworkSubmissionState.graded)
                OutlinedButton.icon(
                  onPressed: isBusy ? null : onRemind,
                  icon: const Icon(Icons.notifications_none, size: 18),
                  label: Text(l10n.sendReminderButton),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
