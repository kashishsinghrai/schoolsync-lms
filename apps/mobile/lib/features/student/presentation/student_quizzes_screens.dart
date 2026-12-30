// Consent-gated Student Daily Quiz list and interactive step-by-step quiz runner screens.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_assessments_controller.dart';
import '../domain/student_assessments_models.dart';

class StudentQuizzesScreen extends ConsumerWidget {
  const StudentQuizzesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentQuizzesListControllerProvider);
    final controller = ref.read(studentQuizzesListControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return _QuizConsentGateScaffold(
        title: l10n.dailyQuizTitle,
        body: l10n.parentalConsentGateQuizBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text(l10n.dailyQuizTitle)),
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
                        title: l10n.dailyQuizTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && state.quizzes.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (state.quizzes.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noQuizzesPublishedYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else
                      for (final quiz in state.quizzes) ...[
                        VidyaCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(quiz.title, style: theme.textTheme.titleMedium),
                                  ),
                                  Chip(
                                    label: Text(
                                      quiz.isSubmitted
                                          ? '${quiz.autoScore ?? 0}/${quiz.maxScore ?? quiz.totalMarks}'
                                          : '${quiz.questionCount} Q',
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.xs),
                              Text(
                                '${quiz.subjectName} · ${quiz.quizDate} · ${quiz.totalMarks} marks',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              FilledButton.tonalIcon(
                                onPressed: () => context.push('/student/quizzes/${quiz.id}'),
                                icon: Icon(
                                  quiz.isSubmitted
                                      ? Icons.analytics_outlined
                                      : Icons.play_arrow_outlined,
                                  size: 18,
                                ),
                                label: Text(
                                  quiz.isSubmitted
                                      ? l10n.viewQuizScoreButton
                                      : l10n.startQuizButton,
                                ),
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

class StudentDailyQuizScreen extends ConsumerStatefulWidget {
  const StudentDailyQuizScreen({super.key, required this.quizId});

  final String quizId;

  @override
  ConsumerState<StudentDailyQuizScreen> createState() => _StudentDailyQuizScreenState();
}

class _StudentDailyQuizScreenState extends ConsumerState<StudentDailyQuizScreen> {
  int _currentIndex = 0;
  final Map<String, TextEditingController> _textControllers = {};

  @override
  void dispose() {
    for (final c in _textControllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentQuizPlayControllerProvider(widget.quizId));
    final controller =
        ref.read(studentQuizPlayControllerProvider(widget.quizId).notifier);

    if (state.isConsentBlocked) {
      return _QuizConsentGateScaffold(
        title: l10n.dailyQuizTitle,
        body: l10n.parentalConsentGateQuizBody,
        onSignOut: () => ref.read(authControllerProvider.notifier).signOut(),
      );
    }

    final detail = state.detail;

    return Scaffold(
      appBar: AppBar(title: Text(detail?.title ?? l10n.dailyQuizTitle)),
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
                        title: l10n.dailyQuizTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && detail == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (detail != null && detail.attempt != null)
                      _QuizResultsReview(
                        detail: detail,
                        attempt: detail.attempt!,
                      )
                    else if (detail != null && detail.questions.isNotEmpty) ...[
                      _ActiveQuizStepper(
                        detail: detail,
                        currentIndex: _currentIndex.clamp(0, detail.questions.length - 1),
                        selectedAnswers: state.answers,
                        textControllers: _textControllers,
                        isSubmitting: state.isSubmitting,
                        onSelectAnswer: controller.setAnswer,
                        onStepChanged: (idx) => setState(() => _currentIndex = idx),
                        onSubmit: controller.submit,
                        theme: theme,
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

class _ActiveQuizStepper extends StatelessWidget {
  const _ActiveQuizStepper({
    required this.detail,
    required this.currentIndex,
    required this.selectedAnswers,
    required this.textControllers,
    required this.isSubmitting,
    required this.onSelectAnswer,
    required this.onStepChanged,
    required this.onSubmit,
    required this.theme,
  });

  final StudentQuizDetail detail;
  final int currentIndex;
  final Map<String, String> selectedAnswers;
  final Map<String, TextEditingController> textControllers;
  final bool isSubmitting;
  final void Function(String questionId, String value) onSelectAnswer;
  final ValueChanged<int> onStepChanged;
  final Future<bool> Function() onSubmit;
  final ThemeData theme;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final total = detail.questions.length;
    final q = detail.questions[currentIndex];
    final currentAnswer = selectedAnswers[q.questionId] ?? '';

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                l10n.questionProgressLabel(currentIndex + 1, total),
                style: theme.textTheme.labelMedium?.copyWith(color: VidyaColors.primary),
              ),
              Text(
                '${q.marks} marks · ${q.difficulty}',
                style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          LinearProgressIndicator(value: (currentIndex + 1) / total),
          const SizedBox(height: VidyaSpacing.md),
          Text(q.promptText, style: theme.textTheme.titleMedium),
          const SizedBox(height: VidyaSpacing.md),
          if (q.options.isNotEmpty)
            for (final opt in q.options) ...[
              InkWell(
                borderRadius: BorderRadius.circular(VidyaRadii.sm),
                onTap: () => onSelectAnswer(q.questionId, opt.key),
                child: Container(
                  padding: const EdgeInsets.all(VidyaSpacing.sm),
                  margin: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                  decoration: BoxDecoration(
                    color: currentAnswer == opt.key
                        ? VidyaColors.primarySoft
                        : VidyaColors.surfaceSubtle,
                    borderRadius: BorderRadius.circular(VidyaRadii.sm),
                    border: Border.all(
                      color: currentAnswer == opt.key
                          ? VidyaColors.primary
                          : VidyaColors.border,
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        currentAnswer == opt.key
                            ? Icons.radio_button_checked
                            : Icons.radio_button_unchecked,
                        color: currentAnswer == opt.key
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
          else ...[
            Builder(
              builder: (_) {
                final textCtrl = textControllers.putIfAbsent(
                  q.questionId,
                  () => TextEditingController(text: currentAnswer),
                );
                return TextField(
                  controller: textCtrl,
                  onChanged: (val) => onSelectAnswer(q.questionId, val),
                  decoration: InputDecoration(
                    labelText: l10n.yourAnswerLabel,
                    hintText: l10n.yourAnswerHint,
                  ),
                );
              },
            ),
          ],
          const SizedBox(height: VidyaSpacing.md),
          Row(
            children: [
              if (currentIndex > 0)
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => onStepChanged(currentIndex - 1),
                    child: Text(l10n.previousQuestionButton),
                  ),
                ),
              if (currentIndex > 0) const SizedBox(width: VidyaSpacing.sm),
              if (currentIndex < total - 1)
                Expanded(
                  child: FilledButton(
                    style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                    onPressed: () => onStepChanged(currentIndex + 1),
                    child: Text(l10n.nextQuestionButton),
                  ),
                )
              else
                Expanded(
                  child: FilledButton(
                    style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                    onPressed: isSubmitting ? null : () => onSubmit(),
                    child: Text(l10n.submitQuizButton),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _QuizResultsReview extends StatelessWidget {
  const _QuizResultsReview({
    required this.detail,
    required this.attempt,
  });

  final StudentQuizDetail detail;
  final QuizAttemptResult attempt;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        VidyaAlertBanner(
          variant: VidyaAlertVariant.success,
          title: detail.title,
          message: l10n.quizScoreHeadline(
            attempt.autoScore.toString(),
            attempt.maxScore.toString(),
            attempt.percentage,
          ),
        ),
        const SizedBox(height: VidyaSpacing.md),
        for (final res in attempt.results) ...[
          VidyaCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text('Q${res.sequenceNo}', style: theme.textTheme.titleSmall),
                    const Spacer(),
                    Chip(label: Text('${res.awardedMarks} / ${res.maxMarks}')),
                  ],
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  '${l10n.yourAnswerLabel}: ${res.submittedAnswer ?? '-'}',
                  style: theme.textTheme.bodySmall,
                ),
                if (res.correctKey != null)
                  Text(
                    '${l10n.correctAnswerLabel}: ${res.correctKey}',
                    style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.primary),
                  ),
                if (res.explanationText != null && res.explanationText!.isNotEmpty) ...[
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    '${l10n.answerExplanationLabel}: ${res.explanationText}',
                    style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: VidyaSpacing.sm),
        ],
      ],
    );
  }
}

class _QuizConsentGateScaffold extends StatelessWidget {
  const _QuizConsentGateScaffold({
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
