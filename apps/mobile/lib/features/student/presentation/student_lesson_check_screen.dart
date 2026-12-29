// Student Lesson Check comprehension pulse screen matching Stitch Student — Lesson Check.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/student_academics_controller.dart';
import '../domain/student_academics_models.dart';

class StudentLessonCheckScreen extends ConsumerStatefulWidget {
  const StudentLessonCheckScreen({
    super.key,
    required this.topicId,
    this.topicTitle,
  });

  final String topicId;
  final String? topicTitle;

  @override
  ConsumerState<StudentLessonCheckScreen> createState() =>
      _StudentLessonCheckScreenState();
}

class _StudentLessonCheckScreenState
    extends ConsumerState<StudentLessonCheckScreen> {
  UnderstandingLevel _selected = UnderstandingLevel.understood;
  final _noteController = TextEditingController();

  @override
  void dispose() {
    _noteController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final ok = await ref
        .read(studentResourcesControllerProvider.notifier)
        .submitLessonCheck(
          topicId: widget.topicId,
          understandingLevel: _selected,
          trickyNote: _noteController.text,
        );
    if (ok && mounted) {
      final l10n = AppLocalizations.of(context);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.lessonCheckSavedSuccess)),
      );
      context.pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentResourcesControllerProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.lessonCheckTitle)),
      body: ListView(
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 480),
              child: VidyaCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (widget.topicTitle != null && widget.topicTitle!.trim().isNotEmpty) ...[
                      Text(widget.topicTitle!, style: theme.textTheme.titleLarge),
                      const SizedBox(height: VidyaSpacing.xs),
                    ],
                    Text(l10n.lessonCheckPrompt, style: theme.textTheme.titleMedium),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.lessonCheckTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    for (final option in <(UnderstandingLevel, String)>[
                      (UnderstandingLevel.understood, l10n.understandingUnderstood),
                      (UnderstandingLevel.partly, l10n.understandingPartly),
                      (UnderstandingLevel.needsHelp, l10n.understandingNeedsHelp),
                    ])
                      Padding(
                        padding: const EdgeInsets.only(bottom: VidyaSpacing.sm),
                        child: _ChoiceOptionCard(
                          label: option.$2,
                          selected: _selected == option.$1,
                          onTap: () => setState(() => _selected = option.$1),
                        ),
                      ),
                    const SizedBox(height: VidyaSpacing.sm),
                    TextField(
                      controller: _noteController,
                      maxLength: 500,
                      maxLines: 3,
                      decoration: InputDecoration(
                        labelText: l10n.trickyNoteLabel,
                        hintText: l10n.trickyNoteHint,
                        border: const OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    FilledButton(
                      onPressed: state.isSubmittingCheck ? null : _submit,
                      child: Text(l10n.submitLessonCheckButton),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ChoiceOptionCard extends StatelessWidget {
  const _ChoiceOptionCard({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(VidyaRadii.sm),
      child: Container(
        padding: const EdgeInsets.all(VidyaSpacing.md),
        decoration: BoxDecoration(
          color: selected ? VidyaColors.primarySoft : VidyaColors.surfaceSubtle,
          borderRadius: BorderRadius.circular(VidyaRadii.sm),
          border: Border.all(
            color: selected ? VidyaColors.primary : VidyaColors.border,
          ),
        ),
        child: Row(
          children: [
            Icon(
              selected ? Icons.radio_button_checked : Icons.radio_button_off,
              color: selected ? VidyaColors.primary : VidyaColors.textSecondary,
              size: 20,
            ),
            const SizedBox(width: VidyaSpacing.sm),
            Expanded(
              child: Text(label, style: theme.textTheme.bodyMedium),
            ),
          ],
        ),
      ),
    );
  }
}
