// Consent-gated Student Submit Homework and human-first Ask-a-Doubt screens.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/attachments/attachment_models.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../../teacher/domain/homework_doubts_models.dart';
import '../application/student_homework_doubts_controller.dart';
import '../domain/student_homework_doubts_models.dart';

class StudentHomeworkScreen extends ConsumerWidget {
  const StudentHomeworkScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final state = ref.watch(studentHomeworkControllerProvider);
    final controller = ref.read(studentHomeworkControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _StudentConsentBlockedScaffold(
        title: l10n.myHomeworkTitle,
        body: l10n.parentalConsentGateHomeworkBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.myHomeworkTitle)),
      body: RefreshIndicator(
        onRefresh: () => controller.load(),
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
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.myHomeworkTitle,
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
                          l10n.noHomeworkAssignedYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final hw in state.items) ...[
                        _StudentHomeworkCard(
                          task: hw,
                          localeTag: localeTag,
                          isSubmitting: state.isSubmitting,
                          onSubmitTap: () => _openSubmitModal(context, ref, hw),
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

  Future<void> _openSubmitModal(
    BuildContext context,
    WidgetRef ref,
    StudentHomeworkTask task,
  ) async {
    final l10n = AppLocalizations.of(context);
    final answerCtrl = TextEditingController(text: task.mySubmission?.submissionText ?? '');
    PickedAttachmentBytes? pickedFile;
    final picker = ref.read(attachmentPickerProvider);

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) => AlertDialog(
          title: Text('${l10n.submitHomeworkTitle}: ${task.title}'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: answerCtrl,
                  maxLines: 4,
                  decoration: InputDecoration(
                    labelText: l10n.yourAnswerLabel,
                    hintText: l10n.yourAnswerHint,
                  ),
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
                final ok = await ref
                    .read(studentHomeworkControllerProvider.notifier)
                    .submit(
                      homeworkId: task.homeworkId,
                      submissionText: answerCtrl.text,
                      files: pickedFile != null ? [pickedFile!] : const [],
                    );
                if (ok && dialogContext.mounted) {
                  Navigator.of(dialogContext).pop();
                }
              },
              child: Text(l10n.submitWorkButton),
            ),
          ],
        ),
      ),
    );
  }
}

class _StudentHomeworkCard extends StatelessWidget {
  const _StudentHomeworkCard({
    required this.task,
    required this.localeTag,
    required this.isSubmitting,
    required this.onSubmitTap,
  });

  final StudentHomeworkTask task;
  final String localeTag;
  final bool isSubmitting;
  final VoidCallback onSubmitTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final dueLabel = DateFormat('d MMM y', localeTag).format(task.dueAt.toLocal());
    final sub = task.mySubmission;
    final statusLabel = sub == null
        ? (task.isOverdue ? l10n.overdueBadge : l10n.pendingStatusLabel)
        : switch (sub.status) {
            HomeworkSubmissionState.submitted => l10n.submittedStatusLabel,
            HomeworkSubmissionState.late => l10n.lateStatusLabel,
            HomeworkSubmissionState.graded => l10n.gradedStatusLabel,
            HomeworkSubmissionState.needsRedo => l10n.needsRedoStatusLabel,
            HomeworkSubmissionState.pending => l10n.pendingStatusLabel,
          };

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(child: Text(task.title, style: theme.textTheme.titleMedium)),
              Text(statusLabel, style: theme.textTheme.labelMedium),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            '${task.subjectName} · $dueLabel',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          Text(task.instructions, style: theme.textTheme.bodyMedium),
          if (sub != null && sub.score != null) ...[
            const SizedBox(height: VidyaSpacing.sm),
            Text(
              '${l10n.scoreLabel}: ${sub.score}'
              '${task.maxMarks != null ? ' / ${task.maxMarks}' : ''}',
              style: VidyaTypography.tabular(theme.textTheme.titleSmall),
            ),
          ],
          if (sub?.teacherFeedback != null && sub!.teacherFeedback!.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(sub.teacherFeedback!, style: theme.textTheme.bodySmall),
          ],
          const SizedBox(height: VidyaSpacing.md),
          if (sub?.status != HomeworkSubmissionState.graded &&
              task.status != HomeworkLifecycleStatus.closed)
            FilledButton.tonalIcon(
              onPressed: isSubmitting ? null : onSubmitTap,
              icon: const Icon(Icons.upload_file_outlined, size: 18),
              label: Text(l10n.submitWorkButton),
            ),
        ],
      ),
    );
  }
}

class StudentDoubtsScreen extends ConsumerWidget {
  const StudentDoubtsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final state = ref.watch(studentDoubtsControllerProvider);
    final controller = ref.read(studentDoubtsControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _StudentConsentBlockedScaffold(
        title: l10n.askDoubtTitle,
        body: l10n.parentalConsentGateDoubtsBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.askDoubtTitle)),
      floatingActionButton: state.subjects.isEmpty
          ? null
          : FloatingActionButton.extended(
              onPressed: () => _openAskDoubtDialog(context, ref, state),
              icon: const Icon(Icons.add),
              label: Text(l10n.newQuestionButton),
            ),
      body: RefreshIndicator(
        onRefresh: () => controller.load(),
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
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.info,
                      title: l10n.myDoubtsTitle,
                      message: l10n.doubtAnswerPendingHint,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.askDoubtTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && state.threads.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (state.threads.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noDoubtsAskedYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final t in state.threads) ...[
                        VidyaCard(
                          child: InkWell(
                            onTap: () => context.push('/student/doubts/${t.id}'),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(t.title, style: theme.textTheme.titleMedium),
                                    ),
                                    Text(
                                      switch (t.status) {
                                        DoubtThreadStatus.open => l10n.doubtStatusOpen,
                                        DoubtThreadStatus.answered => l10n.doubtStatusAnswered,
                                        DoubtThreadStatus.resolved => l10n.doubtStatusResolved,
                                      },
                                      style: theme.textTheme.labelMedium,
                                    ),
                                  ],
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  '${t.subjectName} · ${DateFormat('d MMM', localeTag).format(t.createdAt.toLocal())}',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: VidyaColors.textSecondary,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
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

  Future<void> _openAskDoubtDialog(
    BuildContext context,
    WidgetRef ref,
    StudentDoubtsState state,
  ) async {
    final l10n = AppLocalizations.of(context);
    var selectedSubjectId = state.subjects.first.subjectId;
    final titleCtrl = TextEditingController();
    final bodyCtrl = TextEditingController();
    PickedAttachmentBytes? pickedFile;
    final picker = ref.read(attachmentPickerProvider);

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) => AlertDialog(
          title: Text(l10n.newQuestionButton),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: selectedSubjectId,
                  decoration: InputDecoration(labelText: l10n.selectSubjectLabel),
                  items: [
                    for (final s in state.subjects)
                      DropdownMenuItem(value: s.subjectId, child: Text(s.subjectName)),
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
                  decoration: InputDecoration(labelText: l10n.questionTitleLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: bodyCtrl,
                  maxLines: 3,
                  decoration: InputDecoration(labelText: l10n.questionDetailsLabel),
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
                final body = bodyCtrl.text.trim();
                if (title.length < 3 || body.length < 3) {
                  return;
                }
                final detail = await ref
                    .read(studentDoubtsControllerProvider.notifier)
                    .createDoubt(
                      subjectId: selectedSubjectId,
                      title: title,
                      body: body,
                      files: pickedFile != null ? [pickedFile!] : const [],
                    );
                if (detail != null && dialogContext.mounted) {
                  Navigator.of(dialogContext).pop();
                }
              },
              child: Text(l10n.sendQuestionButton),
            ),
          ],
        ),
      ),
    );
  }
}

class StudentDoubtDetailScreen extends ConsumerStatefulWidget {
  const StudentDoubtDetailScreen({super.key, required this.threadId});

  final String threadId;

  @override
  ConsumerState<StudentDoubtDetailScreen> createState() => _StudentDoubtDetailScreenState();
}

class _StudentDoubtDetailScreenState extends ConsumerState<StudentDoubtDetailScreen> {
  final _followUpCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (mounted) {
        ref.read(studentDoubtsControllerProvider.notifier).openThread(widget.threadId);
      }
    });
  }

  @override
  void dispose() {
    _followUpCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentDoubtsControllerProvider);
    final detail = state.selectedDetail;

    if (state.isConsentBlocked) {
      return _StudentConsentBlockedScaffold(
        title: l10n.myDoubtsTitle,
        body: l10n.parentalConsentGateDoubtsBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(detail?.thread.title ?? l10n.myDoubtsTitle)),
      body: detail == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(VidyaSpacing.lg),
              children: [
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 540),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        for (final msg in detail.messages) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(msg.senderName, style: theme.textTheme.labelMedium),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(msg.body, style: theme.textTheme.bodyMedium),
                              ],
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                        ],
                        if (detail.thread.status != DoubtThreadStatus.resolved) ...[
                          const SizedBox(height: VidyaSpacing.sm),
                          TextField(
                            controller: _followUpCtrl,
                            maxLines: 3,
                            decoration: InputDecoration(labelText: l10n.followUpHint),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          Row(
                            children: [
                              Expanded(
                                child: FilledButton(
                                  onPressed: state.isSubmitting
                                      ? null
                                      : () async {
                                          final text = _followUpCtrl.text.trim();
                                          if (text.isEmpty) {
                                            return;
                                          }
                                          final ok = await ref
                                              .read(studentDoubtsControllerProvider.notifier)
                                              .reply(
                                                threadId: widget.threadId,
                                                body: text,
                                              );
                                          if (ok) {
                                            _followUpCtrl.clear();
                                          }
                                        },
                                  child: Text(l10n.sendFollowUpButton),
                                ),
                              ),
                              const SizedBox(width: VidyaSpacing.sm),
                              OutlinedButton(
                                onPressed: state.isSubmitting
                                    ? null
                                    : () => ref
                                        .read(studentDoubtsControllerProvider.notifier)
                                        .resolve(widget.threadId),
                                child: Text(l10n.markResolvedButton),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

class _StudentConsentBlockedScaffold extends StatelessWidget {
  const _StudentConsentBlockedScaffold({
    required this.title,
    required this.body,
    required this.onSignOut,
  });

  final String title;
  final String body;
  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: VidyaCard(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  VidyaAlertBanner(
                    variant: VidyaAlertVariant.warning,
                    title: l10n.parentalConsentGateTitle,
                    message: body,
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
      ),
    );
  }
}
