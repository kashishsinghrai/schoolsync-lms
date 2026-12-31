// Consent-gated Student Results screen and distraction-free Study Mode with focus timer & hints.

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_assessments_controller.dart';
import '../domain/student_assessments_models.dart';

class StudentResultsScreen extends ConsumerWidget {
  const StudentResultsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentResultsControllerProvider);
    final controller = ref.read(studentResultsControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _ConsentGateScaffold(
        title: l10n.resultsTitle,
        body: l10n.parentalConsentGateResourcesBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    final overview = state.overview;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.resultsTitle)),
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
                        title: l10n.resultsTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && overview == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (overview == null || overview.terms.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noResultsPublishedYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else ...[
                      for (final term in overview.terms) ...[
                        TermResultsCard(term: term),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                      if (overview.nextFocusResources.isNotEmpty) ...[
                        Text(l10n.nextFocusSectionTitle, style: theme.textTheme.titleLarge),
                        const SizedBox(height: VidyaSpacing.sm),
                        for (final res in overview.nextFocusResources) ...[
                          VidyaCard(
                            child: ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: const Icon(Icons.menu_book_outlined, color: VidyaColors.primary),
                              title: Text(res.title),
                              subtitle: Text('${res.subjectName} · ${res.chapterTitle}'),
                              trailing: TextButton(
                                onPressed: () => context.push('/student/resources'),
                                child: Text(l10n.openLearningResourcesButton),
                              ),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                        ],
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

class TermResultsCard extends StatelessWidget {
  const TermResultsCard({super.key, required this.term});

  final TermResultsGroup term;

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
              Expanded(child: Text(term.termLabel, style: theme.textTheme.titleLarge)),
              if (term.overallPercentage != null)
                Text(
                  '${term.overallPercentage}%',
                  style: VidyaTypography.tabular(theme.textTheme.headlineMedium),
                ),
            ],
          ),
          Text(
            '${l10n.overallPercentageLabel}: ${term.totalObtained} / ${term.totalMax}',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
          ),
          const SizedBox(height: VidyaSpacing.md),
          for (final item in term.items) ...[
            Container(
              padding: const EdgeInsets.all(VidyaSpacing.sm),
              margin: const EdgeInsets.only(bottom: VidyaSpacing.xs),
              decoration: BoxDecoration(
                color: VidyaColors.surfaceSubtle,
                borderRadius: BorderRadius.circular(VidyaRadii.sm),
                border: Border.all(color: VidyaColors.border),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${item.subjectName} · ${item.assessmentName}',
                          style: theme.textTheme.titleSmall,
                        ),
                        Text(
                          item.isAbsent
                              ? l10n.markAbsentShort
                              : '${item.marksObtained ?? 0} / ${item.maxMarks}'
                                  '${item.percentage != null ? ' (${item.percentage}%)' : ''}',
                          style: VidyaTypography.tabular(theme.textTheme.bodySmall),
                        ),
                      ],
                    ),
                  ),
                  _BandChip(band: item.performanceBand),
                ],
              ),
            ),
          ],
          if (term.note != null) ...[
            const SizedBox(height: VidyaSpacing.sm),
            VidyaAlertBanner(
              variant: VidyaAlertVariant.info,
              title: term.note!.strengthLabel ?? l10n.howYouCanHelpAtHomeTitle,
              message: term.note!.helpAtHomeTip,
            ),
          ],
        ],
      ),
    );
  }
}

class _BandChip extends StatelessWidget {
  const _BandChip({required this.band});

  final ResultPerformanceBand band;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final (label, bg) = switch (band) {
      ResultPerformanceBand.strong => (l10n.strongBandLabel, VidyaColors.successSoft),
      ResultPerformanceBand.onTrack => (l10n.onTrackBandLabel, VidyaColors.primarySoft),
      ResultPerformanceBand.needsPractice => (l10n.needsHelpBand, VidyaColors.warningSoft),
      ResultPerformanceBand.absent => (l10n.markAbsentShort, VidyaColors.surfaceSubtle),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
      ),
      child: Text(label, style: Theme.of(context).textTheme.labelSmall),
    );
  }
}

class StudentStudyModeScreen extends ConsumerStatefulWidget {
  const StudentStudyModeScreen({
    super.key,
    this.initialFocusSeconds = 25 * 60,
  });

  final int initialFocusSeconds;

  @override
  ConsumerState<StudentStudyModeScreen> createState() => _StudentStudyModeScreenState();
}

class _StudentStudyModeScreenState extends ConsumerState<StudentStudyModeScreen> {
  final _taskController = TextEditingController();
  final _chapterController = TextEditingController();
  String? _selectedSubjectId;
  late int _remainingSeconds;
  bool _running = false;
  bool _hydrationBreakDue = false;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _remainingSeconds = widget.initialFocusSeconds;
  }

  @override
  void dispose() {
    _timer?.cancel();
    _taskController.dispose();
    _chapterController.dispose();
    super.dispose();
  }

  void _startTimer() {
    _timer?.cancel();
    setState(() {
      _running = true;
      _hydrationBreakDue = false;
    });
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_remainingSeconds <= 1) {
        timer.cancel();
        setState(() {
          _remainingSeconds = 0;
          _running = false;
          _hydrationBreakDue = true;
        });
      } else {
        setState(() => _remainingSeconds -= 1);
      }
    });
  }

  void _pauseTimer() {
    _timer?.cancel();
    setState(() => _running = false);
  }

  void _resetTimer() {
    _timer?.cancel();
    setState(() {
      _running = false;
      _hydrationBreakDue = false;
      _remainingSeconds = widget.initialFocusSeconds;
    });
  }

  String _formatClock(int totalSeconds) {
    final mins = (totalSeconds ~/ 60).toString().padLeft(2, '0');
    final secs = (totalSeconds % 60).toString().padLeft(2, '0');
    return '$mins:$secs';
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentStudyModeControllerProvider);
    final controller = ref.read(studentStudyModeControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _ConsentGateScaffold(
        title: l10n.studyModeTitle,
        body: l10n.parentalConsentGateStudyHintBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    final activeSubjectId = _selectedSubjectId ?? state.subjects.firstOrNull?.subjectId;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.studyModeTitle)),
      body: ListView(
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 540),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        Text(l10n.focusTimerTitle, style: theme.textTheme.titleMedium),
                        const SizedBox(height: VidyaSpacing.sm),
                        Text(
                          _formatClock(_remainingSeconds),
                          style: VidyaTypography.tabular(theme.textTheme.displayMedium),
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Expanded(
                              child: FilledButton.icon(
                                style: FilledButton.styleFrom(
                                  minimumSize: const Size(0, 44),
                                ),
                                onPressed: _running ? _pauseTimer : _startTimer,
                                icon: Icon(_running ? Icons.pause : Icons.play_arrow),
                                label: Text(
                                  _running ? l10n.pauseTimerButton : l10n.startFocusButton,
                                ),
                              ),
                            ),
                            const SizedBox(width: VidyaSpacing.sm),
                            Expanded(
                              child: OutlinedButton(
                                onPressed: _resetTimer,
                                child: Text(l10n.resetTimerButton),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  if (_hydrationBreakDue) ...[
                    const SizedBox(height: VidyaSpacing.md),
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.success,
                      title: l10n.studyModeTitle,
                      message: l10n.hydrationReminderNotice,
                    ),
                  ],
                  const SizedBox(height: VidyaSpacing.md),
                  if (state.hintsDisabledBySchool) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.info,
                      title: l10n.askSocraticHintButton,
                      message: l10n.studyHintPausedNotice,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.errorMessage != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: l10n.studyModeTitle,
                      message: state.errorMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (state.subjects.isNotEmpty) ...[
                          DropdownButtonFormField<String>(
                            initialValue: activeSubjectId,
                            decoration: InputDecoration(labelText: l10n.selectSubjectLabel),
                            items: [
                              for (final subj in state.subjects)
                                DropdownMenuItem(
                                  value: subj.subjectId,
                                  child: Text(subj.subjectName),
                                ),
                            ],
                            onChanged: (val) => setState(() => _selectedSubjectId = val),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                        ],
                        TextField(
                          controller: _taskController,
                          decoration: InputDecoration(
                            labelText: l10n.taskImWorkingOnLabel,
                            hintText: l10n.taskImWorkingOnHint,
                          ),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        TextField(
                          controller: _chapterController,
                          decoration: InputDecoration(labelText: l10n.syllabusPlanTitle),
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        FilledButton.tonalIcon(
                          onPressed: state.isRequestingHint || activeSubjectId == null
                              ? null
                              : () {
                                  final task = _taskController.text.trim();
                                  if (task.length < 2) {
                                    return;
                                  }
                                  controller.askHint(
                                    subjectId: activeSubjectId,
                                    taskTitle: task,
                                    chapterTitle: _chapterController.text.trim(),
                                  );
                                },
                          icon: const Icon(Icons.lightbulb_outline, size: 18),
                          label: Text(l10n.askSocraticHintButton),
                        ),
                      ],
                    ),
                  ),
                  if (state.hint != null) ...[
                    const SizedBox(height: VidyaSpacing.md),
                    VidyaCard(
                      borderColor: VidyaColors.warning.withValues(alpha: 0.45),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          VidyaBoundaryBadge.aiDraft(label: l10n.aiDraftReviewBadge),
                          const SizedBox(height: VidyaSpacing.sm),
                          Text(state.hint!.socraticHint, style: theme.textTheme.titleMedium),
                          const SizedBox(height: VidyaSpacing.sm),
                          for (final step in state.hint!.steps)
                            Padding(
                              padding: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                              child: Text('• $step', style: theme.textTheme.bodyMedium),
                            ),
                          const SizedBox(height: VidyaSpacing.sm),
                          Text(
                            state.hint!.disclaimer,
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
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
    );
  }
}

class _ConsentGateScaffold extends StatelessWidget {
  const _ConsentGateScaffold({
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
