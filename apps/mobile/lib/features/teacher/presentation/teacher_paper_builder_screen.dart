// Teacher Question Paper Builder with chapter weights, human verification gate, shuffle, and submit.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_assessments_controller.dart';
import '../domain/teacher_assessments_models.dart';

class TeacherPaperBuilderScreen extends ConsumerStatefulWidget {
  const TeacherPaperBuilderScreen({super.key, required this.sectionId});

  final String sectionId;

  @override
  ConsumerState<TeacherPaperBuilderScreen> createState() =>
      _TeacherPaperBuilderScreenState();
}

class _TeacherPaperBuilderScreenState extends ConsumerState<TeacherPaperBuilderScreen> {
  final _titleController = TextEditingController();
  final _easyController = TextEditingController(text: '4');
  final _mediumController = TextEditingController(text: '4');
  final _hardController = TextEditingController(text: '2');
  String? _selectedSubjectId;
  final Set<String> _selectedChapterIds = <String>{};

  @override
  void dispose() {
    _titleController.dispose();
    _easyController.dispose();
    _mediumController.dispose();
    _hardController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(teacherPaperBuilderControllerProvider(widget.sectionId));
    final controller =
        ref.read(teacherPaperBuilderControllerProvider(widget.sectionId).notifier);
    final activePaper = state.activePaper;
    final selectedSubjectId = _selectedSubjectId ?? state.subjects.firstOrNull?.subjectId;
    final subjectChapters = selectedSubjectId == null
        ? state.chapters
        : state.chapters.where((c) => c.subjectId == selectedSubjectId).toList(growable: false);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.questionPaperBuilderTitle)),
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
                        title: l10n.questionPaperBuilderTitle,
                        message: state.statusMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.questionPaperBuilderTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.subjects.isNotEmpty)
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            VidyaBoundaryBadge.aiDraft(label: l10n.aiDraftReviewBadge),
                            const SizedBox(height: VidyaSpacing.sm),
                            Text(
                              l10n.generatePaperDraftButton,
                              style: theme.textTheme.titleMedium,
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            DropdownButtonFormField<String>(
                              initialValue: selectedSubjectId,
                              decoration: InputDecoration(labelText: l10n.selectSubjectLabel),
                              items: [
                                for (final subj in state.subjects)
                                  DropdownMenuItem<String>(
                                    value: subj.subjectId,
                                    child: Text(subj.subjectName),
                                  ),
                              ],
                              onChanged: (val) {
                                setState(() {
                                  _selectedSubjectId = val;
                                  _selectedChapterIds.clear();
                                });
                              },
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            TextField(
                              controller: _titleController,
                              decoration: InputDecoration(
                                labelText: l10n.questionPaperBuilderTitle,
                                hintText: 'Term 1 Practice Blueprint',
                              ),
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            if (subjectChapters.isNotEmpty) ...[
                              Wrap(
                                spacing: VidyaSpacing.xs,
                                runSpacing: VidyaSpacing.xs,
                                children: [
                                  for (final chap in subjectChapters)
                                    FilterChip(
                                      label: Text(chap.title),
                                      selected: _selectedChapterIds.contains(chap.id),
                                      onSelected: (selected) {
                                        setState(() {
                                          if (selected) {
                                            _selectedChapterIds.add(chap.id);
                                          } else {
                                            _selectedChapterIds.remove(chap.id);
                                          }
                                        });
                                      },
                                    ),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                            ],
                            Row(
                              children: [
                                Expanded(
                                  child: TextField(
                                    controller: _easyController,
                                    keyboardType: TextInputType.number,
                                    decoration: InputDecoration(labelText: l10n.easyMarksLabel),
                                  ),
                                ),
                                const SizedBox(width: VidyaSpacing.sm),
                                Expanded(
                                  child: TextField(
                                    controller: _mediumController,
                                    keyboardType: TextInputType.number,
                                    decoration: InputDecoration(labelText: l10n.mediumMarksLabel),
                                  ),
                                ),
                                const SizedBox(width: VidyaSpacing.sm),
                                Expanded(
                                  child: TextField(
                                    controller: _hardController,
                                    keyboardType: TextInputType.number,
                                    decoration: InputDecoration(labelText: l10n.hardMarksLabel),
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                            FilledButton.icon(
                              onPressed: state.isSubmitting || selectedSubjectId == null
                                  ? null
                                  : () async {
                                      final title = _titleController.text.trim();
                                      if (title.length < 2) {
                                        return;
                                      }
                                      final ok = await controller.draftAiPaper(
                                        subjectId: selectedSubjectId,
                                        title: title,
                                        chapterIds: _selectedChapterIds.toList(),
                                        easyMarks: int.tryParse(_easyController.text) ?? 4,
                                        mediumMarks: int.tryParse(_mediumController.text) ?? 4,
                                        hardMarks: int.tryParse(_hardController.text) ?? 2,
                                      );
                                      if (ok) {
                                        _titleController.clear();
                                      }
                                    },
                              icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                              label: Text(l10n.generatePaperDraftButton),
                            ),
                          ],
                        ),
                      ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.isLoading && state.papers.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (activePaper == null)
                      VidyaCard(
                        child: Text(
                          l10n.noQuestionPapersYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else ...[
                      if (state.papers.length > 1) ...[
                        SingleChildScrollView(
                          scrollDirection: Axis.horizontal,
                          child: Row(
                            children: [
                              for (final p in state.papers) ...[
                                ChoiceChip(
                                  label: Text(p.title),
                                  selected: p.id == activePaper.id,
                                  onSelected: (_) => controller.selectPaper(p.id),
                                ),
                                const SizedBox(width: VidyaSpacing.xs),
                              ],
                            ],
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                      ],
                      _ActivePaperCard(
                        paper: activePaper,
                        isBusy: state.isSubmitting,
                        onVerifyQuestion: (qid) => controller.verifyQuestion(qid),
                        onShuffle: () => controller.shuffleReversePaper(activePaper),
                        onSubmit: () => controller.submitPaper(
                          activePaper.id,
                          successMessage: l10n.paperSubmittedSuccess,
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

class _ActivePaperCard extends StatelessWidget {
  const _ActivePaperCard({
    required this.paper,
    required this.isBusy,
    required this.onVerifyQuestion,
    required this.onShuffle,
    required this.onSubmit,
  });

  final TeacherQuestionPaper paper;
  final bool isBusy;
  final Future<bool> Function(String questionId) onVerifyQuestion;
  final Future<bool> Function() onShuffle;
  final Future<bool> Function() onSubmit;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final isDraft = paper.status == PaperApprovalState.draft;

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
                    Text(paper.title, style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      '${paper.subjectName} · ${paper.totalMarks} marks '
                      '(E ${paper.easyMarks} · M ${paper.mediumMarks} · H ${paper.hardMarks})',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              Chip(label: Text(paper.status.apiValue.replaceAll('_', ' '))),
            ],
          ),
          if (paper.reviewNote != null && paper.reviewNote!.isNotEmpty) ...[
            const SizedBox(height: VidyaSpacing.sm),
            VidyaAlertBanner(
              variant: VidyaAlertVariant.info,
              title: l10n.questionPaperBuilderTitle,
              message: paper.reviewNote!,
            ),
          ],
          const SizedBox(height: VidyaSpacing.md),
          for (final item in paper.items) ...[
            Container(
              padding: const EdgeInsets.all(VidyaSpacing.sm),
              margin: const EdgeInsets.only(bottom: VidyaSpacing.sm),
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
                      Text(
                        'Q${item.sequenceNo} · ${item.difficulty.apiValue} · ${item.marks}m',
                        style: theme.textTheme.labelMedium,
                      ),
                      const Spacer(),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                        decoration: BoxDecoration(
                          color: item.humanVerified
                              ? VidyaColors.successSoft
                              : VidyaColors.warningSoft,
                          borderRadius: BorderRadius.circular(VidyaRadii.pill),
                        ),
                        child: Text(
                          item.humanVerified ? l10n.verifiedBadge : l10n.needsReviewBadge,
                          style: theme.textTheme.labelSmall,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(item.promptText, style: theme.textTheme.bodyMedium),
                  if (!item.humanVerified) ...[
                    const SizedBox(height: VidyaSpacing.xs),
                    Align(
                      alignment: Alignment.centerRight,
                      child: OutlinedButton.icon(
                        onPressed: isBusy ? null : () => onVerifyQuestion(item.questionId),
                        icon: const Icon(Icons.verified_outlined, size: 16),
                        label: Text(l10n.verifyQuestionButton),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ],
          if (isDraft) ...[
            const SizedBox(height: VidyaSpacing.sm),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: isBusy || paper.items.length < 2 ? null : onShuffle,
                    icon: const Icon(Icons.shuffle, size: 18),
                    label: Text(l10n.shuffleQuestionsButton),
                  ),
                ),
                const SizedBox(width: VidyaSpacing.sm),
                Expanded(
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                    onPressed: isBusy || paper.unverifiedCount > 0 ? null : onSubmit,
                    icon: const Icon(Icons.send_outlined, size: 18),
                    label: Text(l10n.submitForApprovalButton),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}
