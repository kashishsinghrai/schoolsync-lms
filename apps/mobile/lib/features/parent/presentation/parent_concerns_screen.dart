// Parent Raise & Track Concern view with category chips, image upload, and timeline translation hook.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/dynamic_translator.dart';
import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/attachments/attachment_models.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/parent_portal_controller.dart';
import '../application/parent_trust_ops_controller.dart';
import '../domain/trust_ops_models.dart';
import 'parent_child_switcher.dart';

class ParentConcernsScreen extends ConsumerWidget {
  const ParentConcernsScreen({super.key});

  Future<void> _openCreateModal(
    BuildContext context,
    WidgetRef ref,
    String studentId,
  ) async {
    await showDialog<void>(
      context: context,
      builder: (_) => _RaiseConcernDialog(studentId: studentId),
    );
  }

  Future<void> _openDetailModal(
    BuildContext context,
    WidgetRef ref,
    String studentId,
    String concernId,
  ) async {
    final controller = ref.read(parentConcernsControllerProvider(studentId).notifier);
    final detail = await controller.openDetail(concernId);
    if (!context.mounted) {
      return;
    }
    if (detail == null) {
      final err = ref.read(parentConcernsControllerProvider(studentId)).errorMessage;
      if (err != null) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
      }
      return;
    }

    await showDialog<void>(
      context: context,
      builder: (_) => _ConcernTimelineDialog(detail: detail),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final portalState = ref.watch(parentPortalControllerProvider);
    final activeChild = portalState.selectedChild;

    if (activeChild == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.raiseConcernTitle)),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Text(l10n.noLinkedChildrenTitle),
          ),
        ),
      );
    }

    final concernsState =
        ref.watch(parentConcernsControllerProvider(activeChild.studentId));
    final concernsController =
        ref.read(parentConcernsControllerProvider(activeChild.studentId).notifier);
    final list = concernsState.list;

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.raiseConcernTitle),
        actions: concernsState.isConsentBlocked
            ? null
            : [
                TextButton.icon(
                  onPressed: () => _openCreateModal(context, ref, activeChild.studentId),
                  icon: const Icon(Icons.add_circle_outline, size: 18),
                  label: Text(l10n.raiseConcernButton),
                ),
              ],
      ),
      body: RefreshIndicator(
        onRefresh: concernsController.load,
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
                        onSelectChild: (id) =>
                            ref.read(parentPortalControllerProvider.notifier).selectChild(id),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (concernsState.isConsentBlocked)
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.warning,
                        title: l10n.raiseConcernTitle,
                        message: l10n.parentalConsentGateConcernsBody,
                      )
                    else ...[
                      if (concernsState.errorMessage != null) ...[
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.error,
                          title: l10n.raiseConcernTitle,
                          message: concernsState.errorMessage!,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      FilledButton.icon(
                        onPressed: () => _openCreateModal(context, ref, activeChild.studentId),
                        icon: const Icon(Icons.edit_note_outlined, size: 20),
                        label: Text(l10n.raiseConcernButton),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      Wrap(
                        spacing: VidyaSpacing.xs,
                        runSpacing: VidyaSpacing.xs,
                        children: [
                          ChoiceChip(
                            label: const Text('All'),
                            selected: concernsState.filterStatus == null,
                            onSelected: (_) => concernsController.setStatusFilter(null),
                          ),
                          for (final st in ConcernStatus.values)
                            ChoiceChip(
                              label: Text(localizedConcernStatus(st)),
                              selected: concernsState.filterStatus == st,
                              onSelected: (_) => concernsController.setStatusFilter(st),
                            ),
                        ],
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (concernsState.isLoading && list == null)
                        const Padding(
                          padding: EdgeInsets.all(VidyaSpacing.xl),
                          child: Center(child: CircularProgressIndicator()),
                        )
                      else if (list == null || list.items.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noConcernsYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final ticket in list.items) ...[
                          VidyaCard(
                            child: InkWell(
                              onTap: () => _openDetailModal(
                                context,
                                ref,
                                activeChild.studentId,
                                ticket.id,
                              ),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          ticket.subject,
                                          style: theme.textTheme.titleMedium,
                                        ),
                                      ),
                                      _ConcernStatusChip(status: ticket.status),
                                    ],
                                  ),
                                  const SizedBox(height: VidyaSpacing.xs),
                                  Text(
                                    '${ticket.ticketCode} · ${localizedConcernCategory(ticket.category)}',
                                    style: VidyaTypography.tabular(theme.textTheme.bodySmall)
                                        .copyWith(color: VidyaColors.textSecondary),
                                  ),
                                  const SizedBox(height: VidyaSpacing.xs),
                                  Wrap(
                                    spacing: VidyaSpacing.sm,
                                    runSpacing: VidyaSpacing.xs,
                                    crossAxisAlignment: WrapCrossAlignment.center,
                                    children: [
                                      Text(
                                        'Due: ${DateFormat('d MMM, h:mm a', localeTag).format(ticket.slaDueAt.toLocal())}',
                                        style: theme.textTheme.bodySmall,
                                      ),
                                      if (ticket.slaBreached)
                                        Container(
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 8,
                                            vertical: 2,
                                          ),
                                          decoration: BoxDecoration(
                                            color: VidyaColors.errorSoft,
                                            borderRadius: BorderRadius.circular(VidyaRadii.pill),
                                          ),
                                          child: Text(
                                            l10n.slaDelayedBadge,
                                            style: theme.textTheme.labelSmall?.copyWith(
                                              color: VidyaColors.error,
                                            ),
                                          ),
                                        ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          ),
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

class _RaiseConcernDialog extends ConsumerStatefulWidget {
  const _RaiseConcernDialog({required this.studentId});

  final String studentId;

  @override
  ConsumerState<_RaiseConcernDialog> createState() => _RaiseConcernDialogState();
}

class _RaiseConcernDialogState extends ConsumerState<_RaiseConcernDialog> {
  final _subjectCtrl = TextEditingController();
  final _messageCtrl = TextEditingController();
  ConcernCategory _category = ConcernCategory.bus;
  PickedAttachmentBytes? _pickedImage;
  String? _localError;

  @override
  void dispose() {
    _subjectCtrl.dispose();
    _messageCtrl.dispose();
    super.dispose();
  }

  Future<void> _pickImage() async {
    final picker = ref.read(attachmentPickerProvider);
    if (picker == null) {
      setState(() {
        _localError = 'File picker is not connected on this device preview.';
      });
      return;
    }
    final picked = await picker();
    if (!mounted) {
      return;
    }
    if (picked != null &&
        picked.mimeType != 'image/png' &&
        picked.mimeType != 'image/jpeg') {
      setState(() {
        _localError = 'Only PNG or JPEG images can be attached to concerns.';
      });
      return;
    }
    setState(() {
      _localError = null;
      _pickedImage = picked;
    });
  }

  Future<void> _submit() async {
    final subject = _subjectCtrl.text.trim();
    final message = _messageCtrl.text.trim();
    if (subject.length < 3 || message.length < 5) {
      setState(() {
        _localError = 'Please enter a subject (3+ chars) and concern details (5+ chars).';
      });
      return;
    }
    final ok = await ref
        .read(parentConcernsControllerProvider(widget.studentId).notifier)
        .submitConcern(
          category: _category,
          subject: subject,
          messageText: message,
          attachment: _pickedImage,
        );
    if (!mounted) {
      return;
    }
    if (ok) {
      final l10n = AppLocalizations.of(context);
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.concernSubmittedSuccess)),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(parentConcernsControllerProvider(widget.studentId));
    return AlertDialog(
      title: Text(l10n.raiseConcernButton),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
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
            if (state.errorMessage != null) ...[
              Text(
                state.errorMessage!,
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
                for (final cat in ConcernCategory.values)
                  ChoiceChip(
                    label: Text(localizedConcernCategory(cat)),
                    selected: _category == cat,
                    onSelected: state.isSubmitting
                        ? null
                        : (_) => setState(() => _category = cat),
                  ),
              ],
            ),
            const SizedBox(height: VidyaSpacing.md),
            TextField(
              controller: _subjectCtrl,
              enabled: !state.isSubmitting,
              decoration: InputDecoration(labelText: l10n.concernSubjectLabel),
            ),
            const SizedBox(height: VidyaSpacing.sm),
            TextField(
              controller: _messageCtrl,
              enabled: !state.isSubmitting,
              minLines: 3,
              maxLines: 5,
              decoration: InputDecoration(labelText: l10n.concernMessageLabel),
            ),
            const SizedBox(height: VidyaSpacing.sm),
            OutlinedButton.icon(
              onPressed: state.isSubmitting ? null : _pickImage,
              icon: const Icon(Icons.photo_camera_outlined, size: 18),
              label: Text(
                _pickedImage != null
                    ? _pickedImage!.filename
                    : l10n.attachPhotoImageButton,
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: state.isSubmitting ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
          onPressed: state.isSubmitting ? null : _submit,
          child: state.isSubmitting
              ? const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : Text(l10n.raiseConcernButton),
        ),
      ],
    );
  }
}

class _ConcernTimelineDialog extends ConsumerStatefulWidget {
  const _ConcernTimelineDialog({required this.detail});

  final ConcernDetailResponse detail;

  @override
  ConsumerState<_ConcernTimelineDialog> createState() =>
      _ConcernTimelineDialogState();
}

class _ConcernTimelineDialogState extends ConsumerState<_ConcernTimelineDialog> {
  final Map<String, String> _translatedNotes = {};
  final Set<String> _showingTranslated = {};

  Future<void> _toggleTranslate(String entryId, String originalText) async {
    if (_showingTranslated.contains(entryId)) {
      setState(() => _showingTranslated.remove(entryId));
      return;
    }
    final translator = ref.read(dynamicTranslatorProvider);
    final lang = AppLocalizations.of(context).localeName;
    final translated = await translator.translate(
      originalText,
      targetLanguageCode: lang,
    );
    if (!mounted) {
      return;
    }
    setState(() {
      _translatedNotes[entryId] = translated;
      _showingTranslated.add(entryId);
    });
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final detail = widget.detail;
    final theme = Theme.of(context);

    return AlertDialog(
      title: Text('${detail.ticketCode} · ${detail.subject}'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _ConcernStatusChip(status: detail.status),
            const SizedBox(height: VidyaSpacing.sm),
            Text(detail.messageText, style: theme.textTheme.bodyMedium),
            if (detail.resolutionSummary != null &&
                detail.resolutionSummary!.isNotEmpty) ...[
              const SizedBox(height: VidyaSpacing.md),
              VidyaAlertBanner(
                variant: VidyaAlertVariant.success,
                title: l10n.resolutionSummaryLabel,
                message: detail.resolutionSummary!,
              ),
            ],
            const Divider(height: VidyaSpacing.lg),
            if (detail.updates.isEmpty)
              Text(
                'No staff updates yet.',
                style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
              )
            else
              for (final entry in detail.updates) ...[
                Padding(
                  padding: const EdgeInsets.only(bottom: VidyaSpacing.sm),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${entry.actorName} · ${DateFormat('d MMM, h:mm a', localeTag).format(entry.createdAt.toLocal())}',
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: VidyaColors.textSecondary,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        _showingTranslated.contains(entry.id)
                            ? (_translatedNotes[entry.id] ?? entry.noteText)
                            : entry.noteText,
                        style: theme.textTheme.bodyMedium,
                      ),
                      TextButton(
                        onPressed: () => _toggleTranslate(entry.id, entry.noteText),
                        child: Text(
                          _showingTranslated.contains(entry.id)
                              ? l10n.showOriginalNoteButton
                              : l10n.translateNoteButton,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
          ],
        ),
      ),
      actions: [
        FilledButton(
          style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Close'),
        ),
      ],
    );
  }
}

class _ConcernStatusChip extends StatelessWidget {
  const _ConcernStatusChip({required this.status});

  final ConcernStatus status;

  @override
  Widget build(BuildContext context) {
    final (bg, fg) = switch (status) {
      ConcernStatus.open => (VidyaColors.warningSoft, VidyaColors.warning),
      ConcernStatus.inProgress => (VidyaColors.primarySoft, VidyaColors.primary),
      ConcernStatus.resolved => (VidyaColors.successSoft, VidyaColors.success),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
      ),
      child: Text(
        localizedConcernStatus(status),
        style: Theme.of(context).textTheme.labelSmall?.copyWith(color: fg),
      ),
    );
  }
}
