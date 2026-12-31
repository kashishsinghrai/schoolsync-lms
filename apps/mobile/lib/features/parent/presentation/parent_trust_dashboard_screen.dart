// Parent Bharosa Trust Dashboard displaying live service commitments sorted unmet-first.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/parent_portal_controller.dart';
import '../application/parent_trust_ops_controller.dart';
import '../domain/trust_ops_models.dart';
import 'parent_child_switcher.dart';

class ParentTrustDashboardScreen extends ConsumerWidget {
  const ParentTrustDashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final portalState = ref.watch(parentPortalControllerProvider);
    final activeChild = portalState.selectedChild;

    if (activeChild == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.trustDashboardTitle)),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Text(l10n.noLinkedChildrenTitle),
          ),
        ),
      );
    }

    final trustState =
        ref.watch(parentTrustDashboardControllerProvider(activeChild.studentId));
    final trustController =
        ref.read(parentTrustDashboardControllerProvider(activeChild.studentId).notifier);
    final scorecard = trustState.scorecard;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.trustDashboardTitle)),
      body: RefreshIndicator(
        onRefresh: trustController.load,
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
                    if (trustState.isConsentBlocked)
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.warning,
                        title: l10n.trustDashboardTitle,
                        message: l10n.parentalConsentGateFeesBody,
                      )
                    else if (trustState.errorMessage != null)
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.trustDashboardTitle,
                        message: trustState.errorMessage!,
                      )
                    else if (trustState.isLoading && scorecard == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (scorecard != null) ...[
                      VidyaCard(
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  VidyaBoundaryBadge.deterministic(
                                    label: l10n.deterministicLedgerBadge,
                                  ),
                                  const SizedBox(height: VidyaSpacing.xs),
                                  Text(l10n.promisesMetLabel, style: theme.textTheme.titleMedium),
                                  const SizedBox(height: VidyaSpacing.xs),
                                  Text(
                                    '${scorecard.fullName ?? activeChild.fullName} · ${scorecard.academicYearName}',
                                    style: theme.textTheme.bodySmall?.copyWith(
                                      color: VidyaColors.textSecondary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: VidyaSpacing.md,
                                vertical: VidyaSpacing.xs + 2,
                              ),
                              decoration: BoxDecoration(
                                color: scorecard.metCount == scorecard.evaluatedCount
                                    ? VidyaColors.successSoft
                                    : VidyaColors.warningSoft,
                                borderRadius: BorderRadius.circular(VidyaRadii.pill),
                              ),
                              child: Text(
                                scorecard.summaryLabel ??
                                    '${scorecard.metCount}/${scorecard.evaluatedCount} Met',
                                style: VidyaTypography.tabular(theme.textTheme.labelLarge)
                                    .copyWith(
                                  color: scorecard.metCount == scorecard.evaluatedCount
                                      ? VidyaColors.success
                                      : VidyaColors.warning,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (scorecard.metrics.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noTrustSlasYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final metric in scorecard.metrics) ...[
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

/// Shared metric compliance card used on Parent Trust Dashboard and Teacher Portal.
class TrustSlaMetricCard extends StatelessWidget {
  const TrustSlaMetricCard({super.key, required this.metric});

  final TrustSlaMetricEvaluation metric;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final (bg, fg, label) = switch (metric.statusTag) {
      TrustSlaStatusTag.met => (
          VidyaColors.successSoft,
          VidyaColors.success,
          l10n.statusMetBadge,
        ),
      TrustSlaStatusTag.delayed => (
          VidyaColors.errorSoft,
          VidyaColors.error,
          l10n.statusDelayedBadge,
        ),
      TrustSlaStatusTag.noData => (
          VidyaColors.surfaceSubtle,
          VidyaColors.textSecondary,
          l10n.statusNoDataBadge,
        ),
    };

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(metric.displayTitle, style: theme.textTheme.titleMedium),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: bg,
                  borderRadius: BorderRadius.circular(VidyaRadii.pill),
                ),
                child: Text(
                  label,
                  style: theme.textTheme.labelSmall?.copyWith(color: fg),
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            'Target: ${metric.targetLabel}',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
          ),
          const SizedBox(height: 2),
          Text(
            metric.actualLabel,
            style: VidyaTypography.tabular(theme.textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }
}
