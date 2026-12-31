// Teacher Student Doubts queue featuring teacher-only AI draft slot and human-verified replies.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_homework_doubts_controller.dart';
import '../domain/homework_doubts_models.dart';

class TeacherDoubtsScreen extends ConsumerWidget {
  const TeacherDoubtsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final state = ref.watch(teacherDoubtsControllerProvider);
    final controller = ref.read(teacherDoubtsControllerProvider.notifier);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.studentDoubtsTitle)),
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
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          FilterChip(
                            label: Text(l10n.allSubjectsOption),
                            selected: state.statusFilter == null,
                            onSelected: (_) => controller.load(clearFilter: true),
                          ),
                          const SizedBox(width: VidyaSpacing.xs),
                          FilterChip(
                            label: Text(l10n.doubtStatusOpen),
                            selected: state.statusFilter == DoubtThreadStatus.open,
                            onSelected: (_) =>
                                controller.load(statusFilter: DoubtThreadStatus.open),
                          ),
                          const SizedBox(width: VidyaSpacing.xs),
                          FilterChip(
                            label: Text(l10n.doubtStatusAnswered),
                            selected: state.statusFilter == DoubtThreadStatus.answered,
                            onSelected: (_) =>
                                controller.load(statusFilter: DoubtThreadStatus.answered),
                          ),
                          const SizedBox(width: VidyaSpacing.xs),
                          FilterChip(
                            label: Text(l10n.doubtStatusResolved),
                            selected: state.statusFilter == DoubtThreadStatus.resolved,
                            onSelected: (_) =>
                                controller.load(statusFilter: DoubtThreadStatus.resolved),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.studentDoubtsTitle,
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
                          l10n.noDoubtsInQueue,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final thread in state.threads) ...[
                        _TeacherDoubtCard(
                          thread: thread,
                          localeTag: localeTag,
                          isDrafting: state.draftingThreadId == thread.id,
                          isSubmitting: state.isSubmitting,
                          onOpenReplySheet: () => _openDoubtReplyDialog(
                            context,
                            ref,
                            thread: thread,
                          ),
                          onResolve: () => controller.resolve(thread.id),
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

  Future<void> _openDoubtReplyDialog(
    BuildContext context,
    WidgetRef ref, {
    required TeacherDoubtItem thread,
  }) async {
    final replyCtrl = TextEditingController();
    var usedAiDraft = false;
    var existingDraftText = thread.aiDraftSuggestion;

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) {
          final l10n = AppLocalizations.of(context);
          final theme = Theme.of(context);
          final state = ref.watch(teacherDoubtsControllerProvider);
          final isDrafting = state.draftingThreadId == thread.id;

          return AlertDialog(
            title: Text(thread.title),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    '${thread.studentName} · ${thread.className} ${thread.sectionName} · ${thread.subjectName}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.sm),
                  for (final msg in thread.messages) ...[
                    Container(
                      margin: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                      padding: const EdgeInsets.all(VidyaSpacing.sm),
                      decoration: BoxDecoration(
                        color: msg.senderRole == 'TEACHER'
                            ? VidyaColors.primarySoft
                            : VidyaColors.surfaceSubtle,
                        borderRadius: BorderRadius.circular(VidyaRadii.sm),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            msg.senderName,
                            style: theme.textTheme.labelSmall,
                          ),
                          const SizedBox(height: 2),
                          Text(msg.body, style: theme.textTheme.bodySmall),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: VidyaSpacing.sm),
                  OutlinedButton.icon(
                    onPressed: isDrafting
                        ? null
                        : () async {
                            final draft = await ref
                                .read(teacherDoubtsControllerProvider.notifier)
                                .generateAiDraft(thread.id);
                            if (draft != null && dialogContext.mounted) {
                              setModalState(() {
                                existingDraftText = draft.combinedDraftText;
                              });
                            }
                          },
                    icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                    label: Text(
                      isDrafting ? l10n.draftingReplyLabel : l10n.draftAiReplyButton,
                    ),
                  ),
                  if (existingDraftText != null && existingDraftText!.isNotEmpty) ...[
                    const SizedBox(height: VidyaSpacing.sm),
                    Container(
                      padding: const EdgeInsets.all(VidyaSpacing.sm),
                      decoration: BoxDecoration(
                        color: VidyaColors.warningSoft,
                        borderRadius: BorderRadius.circular(VidyaRadii.sm),
                        border: Border.all(color: VidyaColors.warning),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          VidyaBoundaryBadge.aiDraft(label: l10n.aiDraftReviewBadge),
                          const SizedBox(height: 6),
                          Text(l10n.aiReplyDraftTitle, style: theme.textTheme.titleSmall),
                          const SizedBox(height: 4),
                          Text(
                            l10n.aiReplyDraftDisclaimer,
                            style: theme.textTheme.bodySmall,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(existingDraftText!, style: theme.textTheme.bodySmall),
                          const SizedBox(height: VidyaSpacing.xs),
                          TextButton(
                            onPressed: () {
                              setModalState(() {
                                replyCtrl.text = existingDraftText!;
                                usedAiDraft = true;
                              });
                            },
                            child: Text(l10n.useDraftReplyButton),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: VidyaSpacing.sm),
                  TextField(
                    controller: replyCtrl,
                    maxLines: 4,
                    decoration: InputDecoration(labelText: l10n.teacherReplyHint),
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
                  final text = replyCtrl.text.trim();
                  if (text.isEmpty) {
                    return;
                  }
                  final ok = await ref
                      .read(teacherDoubtsControllerProvider.notifier)
                      .sendReply(
                        threadId: thread.id,
                        body: text,
                        aiAssistedDraft: usedAiDraft,
                      );
                  if (ok && dialogContext.mounted) {
                    Navigator.of(dialogContext).pop();
                  }
                },
                child: Text(l10n.sendVerifiedReplyButton),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _TeacherDoubtCard extends StatelessWidget {
  const _TeacherDoubtCard({
    required this.thread,
    required this.localeTag,
    required this.isDrafting,
    required this.isSubmitting,
    required this.onOpenReplySheet,
    required this.onResolve,
  });

  final TeacherDoubtItem thread;
  final String localeTag;
  final bool isDrafting;
  final bool isSubmitting;
  final VoidCallback onOpenReplySheet;
  final VoidCallback onResolve;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final statusLabel = switch (thread.status) {
      DoubtThreadStatus.open => l10n.doubtStatusOpen,
      DoubtThreadStatus.answered => l10n.doubtStatusAnswered,
      DoubtThreadStatus.resolved => l10n.doubtStatusResolved,
    };
    final askedDate = DateFormat('d MMM', localeTag).format(thread.createdAt.toLocal());

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(child: Text(thread.title, style: theme.textTheme.titleMedium)),
              Text(statusLabel, style: theme.textTheme.labelMedium),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            '${thread.studentName} · ${thread.className} ${thread.sectionName} · ${thread.subjectName} · $askedDate',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
          ),
          if (thread.messages.isNotEmpty) ...[
            const SizedBox(height: VidyaSpacing.sm),
            Text(
              thread.messages.last.body,
              maxLines: 3,
              overflow: TextOverflow.ellipsis,
              style: theme.textTheme.bodyMedium,
            ),
          ],
          const SizedBox(height: VidyaSpacing.md),
          Wrap(
            spacing: VidyaSpacing.sm,
            runSpacing: VidyaSpacing.xs,
            children: [
              FilledButton.tonalIcon(
                style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                onPressed: isDrafting || isSubmitting ? null : onOpenReplySheet,
                icon: const Icon(Icons.reply_outlined, size: 18),
                label: Text(l10n.sendVerifiedReplyButton),
              ),
              if (thread.status != DoubtThreadStatus.resolved)
                OutlinedButton(
                  onPressed: isSubmitting ? null : onResolve,
                  child: Text(l10n.markResolvedButton),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
