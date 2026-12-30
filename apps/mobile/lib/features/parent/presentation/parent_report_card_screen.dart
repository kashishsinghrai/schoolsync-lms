// Parent Report Card view displaying strictly published/locked term results and home guidance.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../student/presentation/student_results_study_screens.dart';
import '../application/parent_academics_controller.dart';
import '../application/parent_portal_controller.dart';
import 'parent_child_switcher.dart';

class ParentReportCardScreen extends ConsumerWidget {
  const ParentReportCardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final portalState = ref.watch(parentPortalControllerProvider);
    final activeChild = portalState.selectedChild;

    if (activeChild == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.reportCardTitle)),
        body: const Center(child: CircularProgressIndicator()),
      );
    }

    final reportState = ref.watch(parentReportCardControllerProvider(activeChild.studentId));
    final reportController =
        ref.read(parentReportCardControllerProvider(activeChild.studentId).notifier);
    final reportCard = reportState.reportCard;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.reportCardTitle)),
      body: RefreshIndicator(
        onRefresh: reportController.load,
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
                        onSelectChild: (childId) => ref
                            .read(parentPortalControllerProvider.notifier)
                            .selectChild(childId),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (reportState.errorMessage != null) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.reportCardTitle,
                        message: reportState.errorMessage!,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (reportState.isLoading && reportCard == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (reportCard == null || reportCard.terms.isEmpty)
                      VidyaCard(
                        child: Text(
                          l10n.noResultsPublishedYet,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                        ),
                      )
                    else ...[
                      for (final term in reportCard.terms) ...[
                        TermResultsCard(term: term),
                        const SizedBox(height: VidyaSpacing.md),
                      ],
                    ],
                    const SizedBox(height: VidyaSpacing.sm),
                    OutlinedButton.icon(
                      onPressed: () => context.push('/parent/academics'),
                      icon: const Icon(Icons.forum_outlined, size: 18),
                      label: Text(l10n.messageTeacherHintButton),
                    ),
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
