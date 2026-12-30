// Teacher Enter Marks screen with assessment creation, optimistic concurrency, and publish controls.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_assessments_controller.dart';
import '../domain/teacher_assessments_models.dart';

class TeacherEnterMarksScreen extends ConsumerStatefulWidget {
  const TeacherEnterMarksScreen({super.key, required this.sectionId});

  final String sectionId;

  @override
  ConsumerState<TeacherEnterMarksScreen> createState() =>
      _TeacherEnterMarksScreenState();
}

class _TeacherEnterMarksScreenState extends ConsumerState<TeacherEnterMarksScreen> {
  final Map<String, TextEditingController> _markControllers = {};
  final Map<String, bool> _absentFlags = {};
  String? _hydratedKey;

  @override
  void dispose() {
    for (final c in _markControllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  void _syncRosterControllers(AssessmentMarksDetail detail) {
    final key = '${detail.assessment.id}:${detail.assessment.version}';
    if (_hydratedKey == key) {
      return;
    }
    _hydratedKey = key;
    for (final row in detail.roster) {
      final ctrl = _markControllers.putIfAbsent(row.studentId, TextEditingController.new);
      ctrl.text = row.marksObtained != null ? row.marksObtained.toString() : '';
      _absentFlags[row.studentId] = row.isAbsent;
    }
  }

  List<MarkEntrySubmission> _collectSubmissions(AssessmentMarksDetail detail) {
    final entries = <MarkEntrySubmission>[];
    for (final row in detail.roster) {
      final isAbsent = _absentFlags[row.studentId] ?? false;
      if (isAbsent) {
        entries.add(MarkEntrySubmission(studentId: row.studentId, isAbsent: true));
        continue;
      }
      final raw = _markControllers[row.studentId]?.text.trim() ?? '';
      if (raw.isEmpty) {
        continue;
      }
      final parsed = double.tryParse(raw);
      if (parsed != null && parsed >= 0 && parsed <= detail.assessment.maxMarks) {
        entries.add(
          MarkEntrySubmission(
            studentId: row.studentId,
            isAbsent: false,
            marksObtained: parsed,
          ),
        );
      }
    }
    return entries;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(teacherEnterMarksControllerProvider(widget.sectionId));
    final controller =
        ref.read(teacherEnterMarksControllerProvider(widget.sectionId).notifier);
    final detail = state.marksDetail;
    if (detail != null) {
      _syncRosterControllers(detail);
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.enterMarksTitle),
        actions: [
          if (state.subjects.isNotEmpty)
            TextButton.icon(
              onPressed: () => _openCreateDialog(context, controller, state),
              icon: const Icon(Icons.add, size: 18),
              label: Text(l10n.newAssessmentButton),
            ),
        ],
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
                    if (state.statusMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.success,
                        title: l10n.enterMarksTitle,
                        message: state.statusMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.conflictDetected) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.warning,
                        title: l10n.enterMarksTitle,
                        message: l10n.marksConflictBanner,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.errorMessage != null && !state.conflictDetected) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.enterMarksTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && state.assessments.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (state.assessments.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noAssessmentsYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else ...[
                      SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: Row(
                          children: [
                            for (final ass in state.assessments) ...[
                              ChoiceChip(
                                label: Text('${ass.name} · ${ass.subjectName}'),
                                selected: ass.id == detail?.assessment.id,
                                onSelected: (_) => controller.selectAssessment(ass.id),
                              ),
                              const SizedBox(width: VidyaSpacing.xs),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (detail != null) ...[
                        VidyaCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(
                                      detail.assessment.name,
                                      style: theme.textTheme.titleMedium,
                                    ),
                                  ),
                                  Chip(label: Text(detail.assessment.status.apiValue)),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.xs),
                              Text(
                                '${detail.assessment.termLabel} · Max ${detail.assessment.maxMarks} · '
                                'Pass ${detail.assessment.passMarks}',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              for (final row in detail.roster) ...[
                                _RosterMarkRow(
                                  row: row,
                                  maxMarks: detail.assessment.maxMarks,
                                  isDraft: detail.assessment.status == AssessmentPublishStatus.draft,
                                  controller: _markControllers.putIfAbsent(
                                    row.studentId,
                                    TextEditingController.new,
                                  ),
                                  isAbsent: _absentFlags[row.studentId] ?? row.isAbsent,
                                  onAbsentChanged: (val) {
                                    setState(() {
                                      _absentFlags[row.studentId] = val;
                                      if (val) {
                                        _markControllers[row.studentId]?.clear();
                                      }
                                    });
                                  },
                                ),
                                const SizedBox(height: VidyaSpacing.sm),
                              ],
                              if (detail.assessment.status == AssessmentPublishStatus.draft) ...[
                                const SizedBox(height: VidyaSpacing.sm),
                                Row(
                                  children: [
                                    Expanded(
                                      child: OutlinedButton(
                                        onPressed: state.isSaving
                                            ? null
                                            : () {
                                                final entries = _collectSubmissions(detail);
                                                if (entries.isNotEmpty) {
                                                  controller.saveMarks(
                                                    entries: entries,
                                                    successMessage: l10n.marksSavedSuccess,
                                                  );
                                                }
                                              },
                                        child: Text(l10n.saveDraftMarksButton),
                                      ),
                                    ),
                                    const SizedBox(width: VidyaSpacing.sm),
                                    Expanded(
                                      child: FilledButton(
                                        style: FilledButton.styleFrom(
                                          minimumSize: const Size(0, 44),
                                        ),
                                        onPressed: state.isSaving
                                            ? null
                                            : () => controller.publishMarks(
                                                  successMessage: l10n.marksPublishedSuccess,
                                                ),
                                        child: Text(l10n.publishMarksButton),
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ],
                          ),
                        ),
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

  Future<void> _openCreateDialog(
    BuildContext context,
    TeacherEnterMarksController controller,
    TeacherEnterMarksState state,
  ) async {
    final l10n = AppLocalizations.of(context);
    var subjectId = state.subjects.first.subjectId;
    final nameCtrl = TextEditingController();
    final termCtrl = TextEditingController(text: 'Term 1');
    final maxCtrl = TextEditingController(text: '25');
    final passCtrl = TextEditingController(text: '9');

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: Text(l10n.newAssessmentButton),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: subjectId,
                  decoration: InputDecoration(labelText: l10n.selectSubjectLabel),
                  items: [
                    for (final s in state.subjects)
                      DropdownMenuItem(value: s.subjectId, child: Text(s.subjectName)),
                  ],
                  onChanged: (v) {
                    if (v != null) {
                      setDialogState(() => subjectId = v);
                    }
                  },
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: nameCtrl,
                  decoration: InputDecoration(labelText: l10n.assessmentTitleLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: termCtrl,
                  decoration: InputDecoration(labelText: l10n.termLabelText),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: maxCtrl,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(labelText: l10n.maxMarksShortLabel),
                ),
                const SizedBox(height: VidyaSpacing.sm),
                TextField(
                  controller: passCtrl,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(labelText: l10n.passMarksLabel),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: Text(MaterialLocalizations.of(ctx).cancelButtonLabel),
            ),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
              onPressed: () async {
                final title = nameCtrl.text.trim();
                final maxM = double.tryParse(maxCtrl.text) ?? 25;
                final passM = double.tryParse(passCtrl.text) ?? 9;
                if (title.length < 2) {
                  return;
                }
                final today = DateTime.now().toIso8601String().substring(0, 10);
                final ok = await controller.createAssessment(
                  subjectId: subjectId,
                  termLabel: termCtrl.text.trim().isEmpty ? 'Term 1' : termCtrl.text.trim(),
                  name: title,
                  assessmentType: ExamAssessmentType.unitTest,
                  assessmentDate: today,
                  maxMarks: maxM,
                  passMarks: passM,
                );
                if (ok && dialogContext.mounted) {
                  Navigator.of(dialogContext).pop();
                }
              },
              child: Text(l10n.newAssessmentButton),
            ),
          ],
        ),
      ),
    );
  }
}

class _RosterMarkRow extends StatelessWidget {
  const _RosterMarkRow({
    required this.row,
    required this.maxMarks,
    required this.isDraft,
    required this.controller,
    required this.isAbsent,
    required this.onAbsentChanged,
  });

  final StudentMarkRosterEntry row;
  final double maxMarks;
  final bool isDraft;
  final TextEditingController controller;
  final bool isAbsent;
  final ValueChanged<bool> onAbsentChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final bandLabel = switch (row.resultBand) {
      StudentResultBand.pass => l10n.passBand,
      StudentResultBand.needsHelp => l10n.needsHelpBand,
      StudentResultBand.absent => l10n.markAbsentShort,
      StudentResultBand.notEntered => l10n.notEnteredBand,
    };

    return Container(
      padding: const EdgeInsets.all(VidyaSpacing.sm),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: VidyaColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  row.rollNumber != null ? 'Roll ${row.rollNumber} · ${row.fullName}' : row.fullName,
                  style: theme.textTheme.titleSmall,
                ),
              ),
              Text(bandLabel, style: theme.textTheme.labelSmall),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: controller,
                  enabled: isDraft && !isAbsent,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(
                    labelText: '${l10n.scoreLabel} / $maxMarks',
                    isDense: true,
                  ),
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              FilterChip(
                label: Text(l10n.markAbsentShort),
                selected: isAbsent,
                onSelected: isDraft ? onAbsentChanged : null,
              ),
            ],
          ),
        ],
      ),
    );
  }
}
