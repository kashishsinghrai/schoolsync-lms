// Consent-gated Student Learning Resources screen showing strictly teacher-approved links & notes.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_academics_controller.dart';

class StudentResourcesScreen extends ConsumerWidget {
  const StudentResourcesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(studentResourcesControllerProvider);
    final controller = ref.read(studentResourcesControllerProvider.notifier);

    if (state.isConsentBlocked) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.learningResourcesTitle)),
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
                      message: l10n.parentalConsentGateResourcesBody,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    FilledButton(
                      onPressed: () => ref.read(authControllerProvider.notifier).signOut(),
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

    final feed = state.feed;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.learningResourcesTitle)),
      body: RefreshIndicator(
        onRefresh: controller.loadFeed,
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
                    Text(
                      l10n.learningResourcesSubtitle,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.learningResourcesTitle,
                        message: state.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (state.isLoading && feed == null)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (feed != null) ...[
                      if (feed.sharedLessons.isNotEmpty) ...[
                        Text(
                          l10n.sharedLessonSummariesTitle,
                          style: theme.textTheme.titleMedium,
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        for (final lesson in feed.sharedLessons) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Text(
                                  '${lesson.subjectName} · ${lesson.chapterTitle}',
                                  style: theme.textTheme.labelMedium?.copyWith(
                                    color: VidyaColors.primary,
                                  ),
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(lesson.title, style: theme.textTheme.titleMedium),
                                if (lesson.summaryNotes != null) ...[
                                  const SizedBox(height: VidyaSpacing.sm),
                                  Text(lesson.summaryNotes!, style: theme.textTheme.bodyMedium),
                                ],
                                const SizedBox(height: VidyaSpacing.sm),
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: OutlinedButton(
                                    onPressed: () {
                                      final titleParam = Uri.encodeComponent(lesson.title);
                                      context.push(
                                        '/student/lesson-check/${lesson.topicId}?title=$titleParam',
                                      );
                                    },
                                    child: Text(l10n.checkUnderstandingButton),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                        ],
                      ],
                      if (feed.items.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noApprovedResourcesYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final res in feed.items) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(
                                        '${res.subjectName} · ${res.chapterTitle}',
                                        style: theme.textTheme.labelMedium?.copyWith(
                                          color: VidyaColors.primary,
                                        ),
                                      ),
                                    ),
                                    Container(
                                      padding: const EdgeInsets.symmetric(
                                        horizontal: 10,
                                        vertical: 4,
                                      ),
                                      decoration: BoxDecoration(
                                        color: VidyaColors.successSoft,
                                        borderRadius: BorderRadius.circular(VidyaRadii.pill),
                                      ),
                                      child: Text(
                                        l10n.teacherApprovedBadge,
                                        style: theme.textTheme.labelSmall?.copyWith(
                                          color: VidyaColors.success,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(res.title, style: theme.textTheme.titleMedium),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  [
                                    res.resourceType,
                                    if (res.providerLabel != null) res.providerLabel!,
                                  ].join(' · '),
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: VidyaColors.textSecondary,
                                  ),
                                ),
                                if (res.contentMarkdown != null) ...[
                                  const SizedBox(height: VidyaSpacing.sm),
                                  Text(res.contentMarkdown!, style: theme.textTheme.bodyMedium),
                                ],
                                if (res.contentUrl != null) ...[
                                  const SizedBox(height: VidyaSpacing.sm),
                                  SelectableText(
                                    res.contentUrl!,
                                    style: theme.textTheme.bodySmall?.copyWith(
                                      color: VidyaColors.primary,
                                    ),
                                  ),
                                ],
                              ],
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
