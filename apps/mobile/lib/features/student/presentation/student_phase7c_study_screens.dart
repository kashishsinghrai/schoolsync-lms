// Owns the student UI for verified Concept Mind Maps and timed Prediction Practice Model Papers.
//
// Both workflows require active parental DATA_PROCESSING consent enforced by the backend:
// when the API returns 403 CONSENT_REQUIRED, controllers flip into consentBlocked and render
// the shared consent gate instead of academic data. Practice model paper screens omit answer keys
// and explanations until after the student explicitly submits responses.

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/phase7c_study_controller.dart';
import '../domain/phase7c_study_models.dart';

/// Lists teacher-verified chapter mind maps for the signed-in student's section.
class StudentMindMapsScreen extends ConsumerStatefulWidget {
  const StudentMindMapsScreen({super.key});

  @override
  ConsumerState<StudentMindMapsScreen> createState() => _StudentMindMapsScreenState();
}

class _StudentMindMapsScreenState extends ConsumerState<StudentMindMapsScreen> {
  // Stores the focused node per map card so scrolling between maps preserves selection.
  final Map<String, String> _selectedNodeIds = {};

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentMindMapsControllerProvider);
    final controller = ref.read(studentMindMapsControllerProvider.notifier);

    if (state.isConsentBlocked) {
      // Server consent gate overrides local view immediately when parental consent is withdrawn.
      return _Phase7CConsentGateScaffold(
        title: l10n.conceptMindMapsTitle,
        body: l10n.parentalConsentGateResourcesBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.conceptMindMapsTitle)),
      body: RefreshIndicator(
        onRefresh: controller.load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 640),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.conceptMindMapsTitle,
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
                          l10n.noMindMapsYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else ...[
                      VidyaCard(
                        recessed: true,
                        child: Row(
                          children: [
                            const Icon(
                              Icons.account_tree_outlined,
                              size: 20,
                              color: VidyaColors.primary,
                            ),
                            const SizedBox(width: VidyaSpacing.sm),
                            Expanded(
                              child: Text(
                                l10n.tapConceptNodeHint,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      for (final mapItem in state.items) ...[
                        _MindMapViewerCard(
                          mapItem: mapItem,
                          selectedNodeId: _selectedNodeIds[mapItem.id] ??
                              mapItem.nodes.firstOrNull?.id,
                          onSelectNode: (nodeId) {
                            setState(() => _selectedNodeIds[mapItem.id] = nodeId);
                          },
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

/// Renders one verified mind map with pan/zoom hierarchy levels and a node detail inspector.
class _MindMapViewerCard extends StatelessWidget {
  const _MindMapViewerCard({
    required this.mapItem,
    required this.selectedNodeId,
    required this.onSelectNode,
  });

  final StudentMindMapItem mapItem;
  final String? selectedNodeId;
  final ValueChanged<String> onSelectNode;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final levels = <int>{for (final node in mapItem.nodes) node.level}.toList()..sort();
    final selectedNode = mapItem.nodes.cast<MindMapNode?>().firstWhere(
          (n) => n?.id == selectedNodeId,
          orElse: () => mapItem.nodes.firstOrNull,
        );
    final relatedEdges = selectedNode == null
        ? const <MindMapEdge>[]
        : mapItem.edges
            .where((e) => e.sourceId == selectedNode.id || e.targetId == selectedNode.id)
            .toList(growable: false);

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
                    Text(mapItem.title, style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      '${mapItem.subjectName} · ${mapItem.chapterTitle}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              VidyaBoundaryBadge.deterministic(label: l10n.verifiedForStudyBadge),
            ],
          ),
          const SizedBox(height: VidyaSpacing.md),
          // Pan/zoom viewport lets larger multi-branch chapters stay navigable on narrow screens.
          Container(
            decoration: BoxDecoration(
              color: VidyaColors.background,
              borderRadius: BorderRadius.circular(VidyaRadii.md),
              border: Border.all(color: VidyaColors.border),
            ),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(VidyaRadii.md),
              child: InteractiveViewer(
                minScale: 0.85,
                maxScale: 1.8,
                boundaryMargin: const EdgeInsets.all(VidyaSpacing.md),
                child: Padding(
                  padding: const EdgeInsets.all(VidyaSpacing.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (final level in levels) ...[
                        Wrap(
                          spacing: VidyaSpacing.sm,
                          runSpacing: VidyaSpacing.sm,
                          children: [
                            for (final node
                                in mapItem.nodes.where((n) => n.level == level))
                              _MindMapNodePill(
                                node: node,
                                isRoot: level == 0,
                                isSelected: node.id == selectedNode?.id,
                                onTap: () => onSelectNode(node.id),
                              ),
                          ],
                        ),
                        if (level != levels.last)
                          const Padding(
                            padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xs),
                            child: Row(
                              children: [
                                SizedBox(width: VidyaSpacing.sm),
                                Icon(
                                  Icons.south_outlined,
                                  size: 16,
                                  color: VidyaColors.textSecondary,
                                ),
                              ],
                            ),
                          ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
          if (selectedNode != null) ...[
            const SizedBox(height: VidyaSpacing.md),
            VidyaCard(
              recessed: true,
              borderColor: VidyaColors.primary.withValues(alpha: 0.35),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    selectedNode.label,
                    style: theme.textTheme.titleSmall?.copyWith(
                      color: VidyaColors.primary,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(selectedNode.summary, style: theme.textTheme.bodyMedium),
                  if (relatedEdges.isNotEmpty) ...[
                    const SizedBox(height: VidyaSpacing.sm),
                    Wrap(
                      spacing: VidyaSpacing.xs,
                      runSpacing: VidyaSpacing.xs,
                      children: [
                        for (final edge in relatedEdges)
                          _EdgeLinkChip(mapItem: mapItem, edge: edge, focusId: selectedNode.id),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Tappable node chip styled to separate the root concept from branch concepts.
class _MindMapNodePill extends StatelessWidget {
  const _MindMapNodePill({
    required this.node,
    required this.isRoot,
    required this.isSelected,
    required this.onTap,
  });

  final MindMapNode node;
  final bool isRoot;
  final bool isSelected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final Color bg = isSelected
        ? VidyaColors.primary
        : isRoot
            ? VidyaColors.goldSoft
            : VidyaColors.surface;
    final Color fg = isSelected ? VidyaColors.onPrimary : VidyaColors.textPrimary;
    final Color borderColor = isSelected
        ? VidyaColors.primary
        : isRoot
            ? VidyaColors.goldBorder
            : VidyaColors.borderStrong;

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(VidyaRadii.md),
      child: Container(
        constraints: const BoxConstraints(minHeight: 40),
        padding: const EdgeInsets.symmetric(
          horizontal: VidyaSpacing.md,
          vertical: VidyaSpacing.sm,
        ),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(VidyaRadii.md),
          border: Border.all(color: borderColor, width: isSelected ? 1.5 : 1),
          boxShadow: isSelected ? VidyaShadows.cardElevation : null,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              isRoot ? Icons.hub_outlined : Icons.circle_outlined,
              size: 16,
              color: isSelected
                  ? VidyaColors.onPrimary
                  : isRoot
                      ? VidyaColors.gold
                      : VidyaColors.primary,
            ),
            const SizedBox(width: VidyaSpacing.xs),
            Flexible(
              child: Text(
                node.label,
                style: Theme.of(context).textTheme.labelLarge?.copyWith(color: fg),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Shows how the selected concept node connects to an adjacent node.
class _EdgeLinkChip extends StatelessWidget {
  const _EdgeLinkChip({
    required this.mapItem,
    required this.edge,
    required this.focusId,
  });

  final StudentMindMapItem mapItem;
  final MindMapEdge edge;
  final String focusId;

  @override
  Widget build(BuildContext context) {
    final otherId = edge.sourceId == focusId ? edge.targetId : edge.sourceId;
    final otherNode = mapItem.nodes.cast<MindMapNode?>().firstWhere(
          (n) => n?.id == otherId,
          orElse: () => null,
        );
    final targetLabel = otherNode?.label ?? otherId;
    return Chip(
      visualDensity: VisualDensity.compact,
      label: Text('${edge.relationLabel} -> $targetLabel'),
    );
  }
}

/// Lists verified prediction practice model papers with duration, marks, and chapter weightage.
class StudentModelPapersScreen extends ConsumerWidget {
  const StudentModelPapersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentModelPapersListControllerProvider);
    final controller = ref.read(studentModelPapersListControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _Phase7CConsentGateScaffold(
        title: l10n.practiceModelPapersTitle,
        body: l10n.parentalConsentGateQuizBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.practiceModelPapersTitle)),
      body: RefreshIndicator(
        onRefresh: controller.load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 600),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.practiceModelPapersTitle,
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
                          l10n.noModelPapersYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final paper in state.items) ...[
                        VidyaCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Expanded(
                                    child: Text(
                                      paper.title,
                                      style: theme.textTheme.titleMedium,
                                    ),
                                  ),
                                  const SizedBox(width: VidyaSpacing.sm),
                                  VidyaBoundaryBadge.deterministic(
                                    label: paper.practiceLabel,
                                  ),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.xs),
                              Text(
                                '${paper.subjectName} · ${paper.boardName} · '
                                '${paper.durationMinutes} min · ${paper.totalMarks} marks · '
                                '${paper.questionCount} Q',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              if (paper.weightage.isNotEmpty) ...[
                                const SizedBox(height: VidyaSpacing.sm),
                                Wrap(
                                  spacing: VidyaSpacing.xs,
                                  runSpacing: VidyaSpacing.xs,
                                  children: [
                                    for (final w in paper.weightage)
                                      Chip(
                                        visualDensity: VisualDensity.compact,
                                        label: Text(
                                          '${w.chapterTitle} (${w.weightagePercent}%)',
                                        ),
                                      ),
                                  ],
                                ),
                              ],
                              const SizedBox(height: VidyaSpacing.md),
                              FilledButton.tonalIcon(
                                onPressed: () =>
                                    context.push('/student/model-papers/${paper.id}'),
                                icon: const Icon(Icons.timer_outlined, size: 18),
                                label: Text(l10n.startPracticeButton),
                              ),
                            ],
                          ),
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

/// Runs a timed Prediction Practice Model Paper session and reveals explanations after submit.
class StudentModelPaperPracticeScreen extends ConsumerStatefulWidget {
  const StudentModelPaperPracticeScreen({super.key, required this.paperId});

  final String paperId;

  @override
  ConsumerState<StudentModelPaperPracticeScreen> createState() =>
      _StudentModelPaperPracticeScreenState();
}

class _StudentModelPaperPracticeScreenState
    extends ConsumerState<StudentModelPaperPracticeScreen> {
  // Retains short-answer controllers by question number across parent widget rebuilds.
  final Map<int, TextEditingController> _shortAnswerControllers = {};
  Timer? _countdownTimer;
  String? _timerInitializedForPaperId;
  int _remainingSeconds = 0;

  @override
  void dispose() {
    _countdownTimer?.cancel();
    for (final ctrl in _shortAnswerControllers.values) {
      ctrl.dispose();
    }
    super.dispose();
  }

  /// Starts the practice countdown once per loaded paper without auto-discarding answers at 00:00.
  void _ensureCountdownStarted(StudentModelPaperDetail detail) {
    if (_timerInitializedForPaperId == detail.id) {
      return;
    }
    _timerInitializedForPaperId = detail.id;
    _remainingSeconds = detail.durationMinutes * 60;
    _countdownTimer?.cancel();
    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_remainingSeconds <= 1) {
        timer.cancel();
        setState(() => _remainingSeconds = 0);
      } else {
        setState(() => _remainingSeconds -= 1);
      }
    });
  }

  /// Formats remaining seconds as MM:SS or HH:MM:SS using tabular numbers in the timer badge.
  String _formatClock(int totalSeconds) {
    final hours = totalSeconds ~/ 3600;
    final mins = ((totalSeconds % 3600) ~/ 60).toString().padLeft(2, '0');
    final secs = (totalSeconds % 60).toString().padLeft(2, '0');
    if (hours > 0) {
      return '${hours.toString().padLeft(2, '0')}:$mins:$secs';
    }
    return '$mins:$secs';
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentModelPaperPracticeControllerProvider(widget.paperId));
    final controller =
        ref.read(studentModelPaperPracticeControllerProvider(widget.paperId).notifier);

    if (state.isConsentBlocked) {
      return _Phase7CConsentGateScaffold(
        title: l10n.practiceModelPapersTitle,
        body: l10n.parentalConsentGateQuizBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    final detail = state.detail;
    final submitResult = state.submitResult;
    if (detail != null && submitResult == null) {
      _ensureCountdownStarted(detail);
    } else if (submitResult != null) {
      _countdownTimer?.cancel();
    }

    return Scaffold(
      appBar: AppBar(title: Text(detail?.title ?? l10n.practiceModelPapersTitle)),
      body: RefreshIndicator(
        onRefresh: controller.load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 640),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.practiceModelPapersTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && detail == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (detail != null) ...[
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Wrap(
                              spacing: VidyaSpacing.sm,
                              runSpacing: VidyaSpacing.xs,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                VidyaBoundaryBadge.deterministic(
                                  label: detail.practiceLabel,
                                ),
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 4,
                                  ),
                                  decoration: BoxDecoration(
                                    color: VidyaColors.primarySoft,
                                    borderRadius: BorderRadius.circular(VidyaRadii.pill),
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      const Icon(
                                        Icons.timer_outlined,
                                        size: 14,
                                        color: VidyaColors.primary,
                                      ),
                                      const SizedBox(width: 6),
                                      Text(
                                        '${l10n.timeRemainingLabel}: '
                                        '${_formatClock(_remainingSeconds)}',
                                        style: VidyaTypography.tabular(
                                          theme.textTheme.labelMedium?.copyWith(
                                            color: VidyaColors.primary,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.sm),
                            Text(
                              '${detail.subjectName} · ${detail.boardName} · '
                              '${detail.durationMinutes} min · ${detail.totalMarks} marks',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                            if (submitResult == null) ...[
                              const SizedBox(height: VidyaSpacing.sm),
                              VidyaAlertBanner(
                                variant: VidyaAlertVariant.info,
                                title: detail.practiceLabel,
                                message: l10n.answerKeyAfterSubmitHint,
                              ),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (detail.weightage.isNotEmpty) ...[
                        VidyaCard(
                          recessed: true,
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                l10n.predictedWeightageTitle,
                                style: theme.textTheme.titleMedium,
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              for (final w in detail.weightage) ...[
                                Padding(
                                  padding: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                                  child: Text(
                                    '${w.chapterTitle} — ${w.weightagePercent}% '
                                    '(${w.predictedMarks} marks) · ${w.trendNote}',
                                    style: theme.textTheme.bodySmall,
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      if (submitResult != null)
                        _ModelPaperReviewSection(submitResult: submitResult)
                      else ...[
                        if (detail.instructions.isNotEmpty) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                for (final line in detail.instructions)
                                  Padding(
                                    padding: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                                    child: Text('• $line', style: theme.textTheme.bodySmall),
                                  ),
                              ],
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                        ],
                        for (final q in detail.questions) ...[
                          _ModelPaperQuestionCard(
                            question: q,
                            selectedAnswer: state.answers[q.questionNo] ?? '',
                            textController: _shortAnswerControllers.putIfAbsent(
                              q.questionNo,
                              () => TextEditingController(
                                text: state.answers[q.questionNo] ?? '',
                              ),
                            ),
                            onAnswerChanged: (val) =>
                                controller.setAnswer(q.questionNo, val),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                        ],
                        FilledButton.icon(
                          onPressed: state.isSubmitting ? null : () => controller.submit(),
                          icon: const Icon(Icons.task_alt_outlined, size: 18),
                          label: Text(l10n.submitPracticeButton),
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
}

/// Renders a single practice question card (MCQ choices or free-text field) before submission.
class _ModelPaperQuestionCard extends StatelessWidget {
  const _ModelPaperQuestionCard({
    required this.question,
    required this.selectedAnswer,
    required this.textController,
    required this.onAnswerChanged,
  });

  final ModelPaperQuestionView question;
  final String selectedAnswer;
  final TextEditingController textController;
  final ValueChanged<String> onAnswerChanged;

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
                child: Text(
                  'Q${question.questionNo} · ${question.chapterTitle}',
                  style: theme.textTheme.labelMedium?.copyWith(
                    color: VidyaColors.primary,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Text(
                '${question.marks} marks · ${question.difficulty}',
                style: VidyaTypography.tabular(
                  theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(question.prompt, style: theme.textTheme.titleMedium),
          const SizedBox(height: VidyaSpacing.sm),
          if (question.options.isNotEmpty)
            for (final opt in question.options) ...[
              InkWell(
                onTap: () => onAnswerChanged(opt.key),
                borderRadius: BorderRadius.circular(VidyaRadii.md),
                child: Container(
                  margin: const EdgeInsets.only(bottom: VidyaSpacing.sm),
                  padding: const EdgeInsets.all(VidyaSpacing.sm),
                  decoration: BoxDecoration(
                    color: selectedAnswer == opt.key
                        ? VidyaColors.primarySoft
                        : VidyaColors.surfaceSubtle,
                    borderRadius: BorderRadius.circular(VidyaRadii.md),
                    border: Border.all(
                      color: selectedAnswer == opt.key
                          ? VidyaColors.primary
                          : VidyaColors.border,
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        selectedAnswer == opt.key
                            ? Icons.radio_button_checked
                            : Icons.radio_button_unchecked,
                        color: selectedAnswer == opt.key
                            ? VidyaColors.primary
                            : VidyaColors.textSecondary,
                        size: 20,
                      ),
                      const SizedBox(width: VidyaSpacing.sm),
                      Expanded(child: Text('${opt.key}. ${opt.text}')),
                    ],
                  ),
                ),
              ),
            ]
          else
            TextField(
              controller: textController,
              onChanged: onAnswerChanged,
              maxLines: 2,
              decoration: InputDecoration(
                labelText: l10n.yourAnswerLabel,
                hintText: l10n.yourAnswerHint,
              ),
            ),
        ],
      ),
    );
  }
}

/// Displays post-submit practice score, correct keys, and teacher-reviewed explanations.
class _ModelPaperReviewSection extends StatelessWidget {
  const _ModelPaperReviewSection({required this.submitResult});

  final StudentModelPaperSubmitResult submitResult;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        VidyaCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              VidyaBoundaryBadge.deterministic(label: submitResult.practiceLabel),
              const SizedBox(height: VidyaSpacing.sm),
              Text(
                l10n.practiceScoreHeadline(
                  submitResult.earnedMarks,
                  submitResult.totalMarks,
                  submitResult.percentage,
                ),
                style: VidyaTypography.tabular(theme.textTheme.headlineSmall),
              ),
            ],
          ),
        ),
        const SizedBox(height: VidyaSpacing.md),
        for (final item in submitResult.results) ...[
          VidyaCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      item.isCorrect ? Icons.check_circle_outline : Icons.info_outline,
                      color: item.isCorrect ? VidyaColors.success : VidyaColors.warning,
                      size: 20,
                    ),
                    const SizedBox(width: VidyaSpacing.xs),
                    Expanded(
                      child: Text(
                        'Q${item.questionNo} (${item.marksAwarded}/${item.maxMarks})',
                        style: theme.textTheme.titleSmall,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(item.prompt, style: theme.textTheme.bodyMedium),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  '${l10n.correctAnswerLabel}: ${item.correctKey}',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: VidyaColors.success,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  '${l10n.answerExplanationLabel}: ${item.explanation}',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: VidyaColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: VidyaSpacing.sm),
        ],
      ],
    );
  }
}

/// Replaces study content when parental DATA_PROCESSING consent is missing or revoked.
class _Phase7CConsentGateScaffold extends StatelessWidget {
  const _Phase7CConsentGateScaffold({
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
