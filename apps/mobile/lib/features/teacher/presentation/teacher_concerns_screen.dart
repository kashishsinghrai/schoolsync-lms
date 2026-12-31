// Teacher screen displaying assigned Parent Concerns (with replies) and teacher-scoped Trust SLAs.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../parent/domain/trust_ops_models.dart';
import '../../parent/presentation/parent_trust_dashboard_screen.dart';
import '../application/teacher_trust_ops_controller.dart';

class TeacherConcernsScreen extends ConsumerWidget {
  const TeacherConcernsScreen({super.key});

  Future<void> _openRespondDialog(
    BuildContext context,
    WidgetRef ref,
    String concernId,
  ) async {
    final controller = ref.read(teacherTrustOpsControllerProvider.notifier);
    final detail = await controller.openDetail(concernId);
    if (!context.mounted) {
      return;
    }
    if (detail == null) {
      return;
    }
    await showDialog<void>(
      context: context,
      builder: (_) => _TeacherRespondDialog(detail: detail),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final state = ref.watch(teacherTrustOpsControllerProvider);
    final controller = ref.read(teacherTrustOpsControllerProvider.notifier);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.assignedConcernsTitle)),
      body: RefreshIndicator(
        onRefresh: controller.load,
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
                        title: l10n.assignedConcernsTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && state.concerns == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else ...[
                      Text('Assigned Concerns', style: theme.textTheme.titleLarge),
                      const SizedBox(height: VidyaSpacing.sm),
                      if (state.concerns == null || state.concerns!.items.isEmpty)
                        VidyaCard(
                          child: Text(
                            'No parent concerns are currently assigned to you.',
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final ticket in state.concerns!.items) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Text(ticket.subject, style: theme.textTheme.titleMedium),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  '${ticket.ticketCode} · ${ticket.studentName} · ${localizedConcernStatus(ticket.status)}',
                                  style: VidyaTypography.tabular(theme.textTheme.bodySmall)
                                      .copyWith(color: VidyaColors.textSecondary),
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  'Due: ${DateFormat('d MMM, h:mm a', localeTag).format(ticket.slaDueAt.toLocal())}',
                                  style: theme.textTheme.bodySmall,
                                ),
                                const SizedBox(height: VidyaSpacing.sm),
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: OutlinedButton(
                                    onPressed: () =>
                                        _openRespondDialog(context, ref, ticket.id),
                                    child: Text(l10n.respondConcernButton),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                        ],
                      const SizedBox(height: VidyaSpacing.sm),
                      Text(l10n.trustDashboardTitle, style: theme.textTheme.titleLarge),
                      const SizedBox(height: VidyaSpacing.sm),
                      if (state.scorecard == null || state.scorecard!.metrics.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noTrustSlasYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final metric in state.scorecard!.metrics) ...[
                          TrustSlaMetricCard(metric: metric),
                          const SizedBox(height: VidyaSpacing.md),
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

class _TeacherRespondDialog extends ConsumerStatefulWidget {
  const _TeacherRespondDialog({required this.detail});

  final ConcernDetailResponse detail;

  @override
  ConsumerState<_TeacherRespondDialog> createState() =>
      _TeacherRespondDialogState();
}

class _TeacherRespondDialogState extends ConsumerState<_TeacherRespondDialog> {
  final _noteCtrl = TextEditingController();
  final _resolutionCtrl = TextEditingController();
  late ConcernStatus _status = widget.detail.status;
  String? _localError;

  @override
  void dispose() {
    _noteCtrl.dispose();
    _resolutionCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final note = _noteCtrl.text.trim();
    final resolution = _resolutionCtrl.text.trim();
    if (_status == ConcernStatus.resolved && resolution.length < 3) {
      setState(() {
        _localError = 'Please add a resolution summary before marking resolved.';
      });
      return;
    }
    if (note.isEmpty && _status == widget.detail.status) {
      setState(() {
        _localError = 'Enter a reply note or change the ticket status.';
      });
      return;
    }

    final ok = await ref
        .read(teacherTrustOpsControllerProvider.notifier)
        .respondToConcern(
          current: widget.detail,
          status: _status,
          noteText: note.isEmpty ? null : note,
          resolutionSummary: resolution.isEmpty ? null : resolution,
        );
    if (!mounted) {
      return;
    }
    if (ok) {
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(teacherTrustOpsControllerProvider);

    return AlertDialog(
      title: Text(widget.detail.ticketCode),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(widget.detail.messageText),
            const SizedBox(height: VidyaSpacing.md),
            if (_localError != null) ...[
              Text(
                _localError!,
                style: Theme.of(context)
                    .textTheme
                    .bodySmall
                    ?.copyWith(color: VidyaColors.error),
              ),
              const SizedBox(height: VidyaSpacing.sm),
            ],
            Wrap(
              spacing: VidyaSpacing.xs,
              runSpacing: VidyaSpacing.xs,
              children: [
                for (final st in ConcernStatus.values)
                  ChoiceChip(
                    label: Text(localizedConcernStatus(st)),
                    selected: _status == st,
                    onSelected: state.isSaving
                        ? null
                        : (_) => setState(() => _status = st),
                  ),
              ],
            ),
            const SizedBox(height: VidyaSpacing.sm),
            TextField(
              controller: _noteCtrl,
              enabled: !state.isSaving,
              minLines: 2,
              maxLines: 4,
              decoration: const InputDecoration(labelText: 'Reply note'),
            ),
            if (_status == ConcernStatus.resolved) ...[
              const SizedBox(height: VidyaSpacing.sm),
              TextField(
                controller: _resolutionCtrl,
                enabled: !state.isSaving,
                decoration: InputDecoration(labelText: l10n.resolutionSummaryLabel),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: state.isSaving ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
          onPressed: state.isSaving ? null : _submit,
          child: const Text('Save'),
        ),
      ],
    );
  }
}
