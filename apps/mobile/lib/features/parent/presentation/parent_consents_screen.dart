// Parent Consents & Assisted Password Reset screen with FLAG_SECURE one-time code modal.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/security/screen_security.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/parent_portal_controller.dart';
import '../domain/parent_models.dart';
import 'parent_child_switcher.dart';

/// Allows linked parents to grant/revoke child consents (`MOBILE_APP`), inspect their
/// append-only consent ledger, and generate an ephemeral one-time child password reset slip.
class ParentConsentsScreen extends ConsumerWidget {
  const ParentConsentsScreen({super.key});

  Future<void> _handleDecision(
    BuildContext context,
    AppLocalizations l10n,
    ParentPortalController controller,
    ConsentType type,
    ConsentStatus targetStatus,
  ) async {
    if (type == ConsentType.dataProcessing && targetStatus == ConsentStatus.revoked) {
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: Text(l10n.withdrawDpDialogTitle),
          content: Text(l10n.withdrawDpDialogBody),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: Text(l10n.keepConsentButton),
            ),
            FilledButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              style: FilledButton.styleFrom(backgroundColor: VidyaColors.error),
              child: Text(l10n.withdrawButton),
            ),
          ],
        ),
      );
      if (confirmed != true) {
        return;
      }
    }

    await controller.submitConsentDecision(consentType: type, status: targetStatus);
  }

  Future<void> _handleAssistedReset(
    BuildContext context,
    ParentPortalController controller,
    ParentChild child,
  ) async {
    final result = await controller.issueChildResetCode();
    if (result == null || !context.mounted) {
      return;
    }

    // Wrap the ephemeral reset slip dialog with FLAG_SECURE and prevent accidental dismissal.
    await showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _AssistedResetCodeDialog(
        childName: child.fullName,
        result: result,
      ),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(parentPortalControllerProvider);
    final controller = ref.read(parentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final child = state.selectedChild;
    final summary = state.effectiveConsentSummary;
    final history = state.consentHistory;

    final String? localizedBannerText = state.lastUpdatedConsentType != null &&
            state.lastUpdatedConsentStatus != null
        ? '${localizedConsentType(l10n, state.lastUpdatedConsentType!)}: ${localizedConsentStatus(l10n, state.lastUpdatedConsentStatus!)}'
        : state.consentBannerMessage;

    return RefreshIndicator(
      onRefresh: () => controller.loadInitial(),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(l10n.consentsAccessTitle, style: theme.textTheme.displaySmall),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    l10n.consentsAccessSubtitle,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  if (child != null) ...[
                    ParentChildSwitcher(
                      children: state.children,
                      selectedChild: child,
                      onSelectChild: controller.selectChild,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (localizedBannerText != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.success,
                      title: l10n.consentUpdatedTitle,
                      message: localizedBannerText,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.consentsError != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: l10n.consentUpdateFailedTitle,
                      message: state.consentsError!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (child == null)
                    VidyaCard(
                      child: Text(l10n.noLinkedChildConsentsHint),
                    )
                  else ...[
                    if (summary != null &&
                        (summary.anyParentRevokedDataProcessing ||
                            summary.anyParentRevokedAttendanceCard)) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.info,
                        title: l10n.parentalRevocationBannerTitle,
                        message: l10n.parentalRevocationBannerBody,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (summary != null) ...[
                      _ConsentDecisionCard(
                        title: l10n.consentTypeDataProcessing,
                        subtitle: l10n.consentTypeDataProcessingDesc,
                        isGranted: summary.dataProcessingGranted,
                        isRevokedByAnyParent: summary.anyParentRevokedDataProcessing,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.dataProcessing,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.dataProcessing,
                          ConsentStatus.revoked,
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      _ConsentDecisionCard(
                        title: l10n.consentTypeAttendanceCard,
                        subtitle: l10n.consentTypeAttendanceCardDesc,
                        isGranted: summary.attendanceCardGranted,
                        isRevokedByAnyParent: summary.anyParentRevokedAttendanceCard,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.attendanceCard,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.attendanceCard,
                          ConsentStatus.revoked,
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      _ConsentDecisionCard(
                        title: l10n.consentTypeCommunications,
                        subtitle: l10n.consentTypeCommunicationsDesc,
                        isGranted: summary.communicationsGranted,
                        isRevokedByAnyParent: !summary.communicationsGranted,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.communications,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
                          l10n,
                          controller,
                          ConsentType.communications,
                          ConsentStatus.revoked,
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            l10n.resetStudentPasswordTitle,
                            style: theme.textTheme.titleMedium,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(
                            child.activated
                                ? l10n.resetStudentPasswordReadyDesc
                                : l10n.resetStudentPasswordPendingDesc,
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                          if (state.resetError != null) ...[
                            const SizedBox(height: VidyaSpacing.sm),
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.error,
                              title: l10n.resetCodeErrorTitle,
                              message: state.resetError!,
                            ),
                          ],
                          const SizedBox(height: VidyaSpacing.md),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              key: const ValueKey('parent-issue-reset-button'),
                              onPressed: (!child.activated || state.isIssuingReset)
                                  ? null
                                  : () => _handleAssistedReset(context, controller, child),
                              icon: const Icon(Icons.lock_reset_outlined, size: 18),
                              label: state.isIssuingReset
                                  ? Text(l10n.creatingCodeLabel)
                                  : Text(l10n.generateResetCodeButton),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          VidyaBoundaryBadge.deterministic(
                            label: l10n.deterministicLedgerBadge,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(l10n.yourConsentLogTitle, style: theme.textTheme.titleMedium),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(
                            l10n.yourConsentLogSubtitle,
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          if (state.isLoadingConsents && history == null)
                            const Center(child: CircularProgressIndicator())
                          else if (history == null || history.records.isEmpty)
                            Text(
                              l10n.noConsentLogYet,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            )
                          else
                            for (final record in history.records) ...[
                              _ConsentLedgerRow(record: record),
                              const SizedBox(height: VidyaSpacing.sm),
                            ],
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

class _ConsentDecisionCard extends StatelessWidget {
  const _ConsentDecisionCard({
    required this.title,
    required this.subtitle,
    required this.isGranted,
    required this.isRevokedByAnyParent,
    required this.isBusy,
    required this.onGrant,
    required this.onRevoke,
  });

  final String title;
  final String subtitle;
  final bool isGranted;
  final bool isRevokedByAnyParent;
  final bool isBusy;
  final VoidCallback onGrant;
  final VoidCallback onRevoke;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final badgeBg = isGranted ? VidyaColors.successSoft : VidyaColors.warningSoft;
    final badgeFg = isGranted ? VidyaColors.success : VidyaColors.warning;
    final badgeLabel = isGranted
        ? l10n.consentStatusGranted
        : (isRevokedByAnyParent
            ? l10n.consentStatusWithdrawn
            : l10n.consentStatusPending);

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(title, style: theme.textTheme.titleMedium)),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: VidyaSpacing.sm,
                  vertical: VidyaSpacing.xs,
                ),
                decoration: BoxDecoration(
                  color: badgeBg,
                  borderRadius: BorderRadius.circular(VidyaRadii.sm),
                  border: Border.all(color: badgeFg.withValues(alpha: 0.35)),
                ),
                child: Text(
                  badgeLabel,
                  style: theme.textTheme.labelMedium?.copyWith(color: badgeFg),
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            subtitle,
            style: theme.textTheme.bodySmall?.copyWith(
              color: VidyaColors.textSecondary,
            ),
          ),
          const SizedBox(height: VidyaSpacing.md),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: isBusy ? null : onRevoke,
                  child: Text(l10n.withdrawButton),
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              Expanded(
                child: FilledButton(
                  onPressed: isBusy ? null : onGrant,
                  child: Text(l10n.grantConsentButton),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _ConsentLedgerRow extends StatelessWidget {
  const _ConsentLedgerRow({required this.record});

  final ConsentRecord record;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final granted = record.status == ConsentStatus.granted;
    return Container(
      width: double.infinity,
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
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Text(
                  localizedConsentType(l10n, record.consentType),
                  style: theme.textTheme.labelLarge,
                ),
              ),
              Text(
                localizedConsentStatus(l10n, record.status),
                style: theme.textTheme.labelMedium?.copyWith(
                  color: granted ? VidyaColors.success : VidyaColors.error,
                ),
              ),
            ],
          ),
          const SizedBox(height: 2),
          Text(
            '${localizedCaptureChannel(l10n, record.capturedVia)} · ${formatShortDateTime(record.createdAt, localeTag: localeTag)} · ${record.consentVersion}',
            style: theme.textTheme.bodySmall?.copyWith(
              color: VidyaColors.textSecondary,
            ),
          ),
          if (record.notes != null && record.notes!.trim().isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(
              record.notes!,
              style: theme.textTheme.bodySmall,
            ),
          ],
        ],
      ),
    );
  }
}

/// Ephemeral one-time reset code modal wrapped in Android `FLAG_SECURE`.
class _AssistedResetCodeDialog extends StatelessWidget {
  const _AssistedResetCodeDialog({
    required this.childName,
    required this.result,
  });

  final String childName;
  final AssistedResetIssueResult result;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    return SensitiveScreenGuard(
      child: AlertDialog(
        title: Text(l10n.oneTimeResetCodeTitle),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n.oneTimeResetCodeBody(childName),
              style: theme.textTheme.bodySmall?.copyWith(
                color: VidyaColors.textSecondary,
              ),
            ),
            const SizedBox(height: VidyaSpacing.md),
            Container(
              padding: const EdgeInsets.symmetric(
                horizontal: VidyaSpacing.md,
                vertical: VidyaSpacing.md,
              ),
              decoration: BoxDecoration(
                color: VidyaColors.surfaceSubtle,
                borderRadius: BorderRadius.circular(VidyaRadii.md),
                border: Border.all(color: VidyaColors.primary),
              ),
              child: SelectableText(
                result.resetCode,
                key: const ValueKey('ephemeral-assisted-reset-code'),
                textAlign: TextAlign.center,
                style: VidyaTypography.tabular(
                  theme.textTheme.headlineMedium?.copyWith(
                    letterSpacing: 3,
                    color: VidyaColors.primary,
                  ),
                ),
              ),
            ),
            const SizedBox(height: VidyaSpacing.sm),
            Text(
              l10n.resetSlipExpiryInfo(
                formatShortDateTime(result.expiresAt, localeTag: localeTag),
                result.revokedSessions,
              ),
              style: theme.textTheme.bodySmall?.copyWith(
                color: VidyaColors.textSecondary,
              ),
            ),
          ],
        ),
        actions: [
          FilledButton(
            onPressed: () => Navigator.of(context).pop(),
            child: Text(l10n.doneClearCodeButton),
          ),
        ],
      ),
    );
  }
}
