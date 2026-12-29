// Parent Consents & Assisted Password Reset screen with FLAG_SECURE one-time code modal.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/security/screen_security.dart';
import '../../../core/theme/vidya_tokens.dart';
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
    ParentPortalController controller,
    ConsentType type,
    ConsentStatus targetStatus,
  ) async {
    if (type == ConsentType.dataProcessing && targetStatus == ConsentStatus.revoked) {
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Withdraw data processing consent?'),
          content: const Text(
            'This will sign your child out of the student app immediately and pause ID card attendance scans. Only a linked parent can grant consent again.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('Keep consent'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              style: FilledButton.styleFrom(backgroundColor: VidyaColors.error),
              child: const Text('Withdraw'),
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
    final state = ref.watch(parentPortalControllerProvider);
    final controller = ref.read(parentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final child = state.selectedChild;
    final summary = state.effectiveConsentSummary;
    final history = state.consentHistory;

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
                  Text('Consents & Access', style: theme.textTheme.displaySmall),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    'Manage permissions and one-time student password resets',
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
                  if (state.consentBannerMessage != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.success,
                      title: 'Consent updated',
                      message: state.consentBannerMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.consentsError != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: 'Consent update failed',
                      message: state.consentsError!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (child == null)
                    const VidyaCard(
                      child: Text(
                        'No actively linked children are available for consent management.',
                      ),
                    )
                  else ...[
                    if (summary != null &&
                        (summary.anyParentRevokedDataProcessing ||
                            summary.anyParentRevokedAttendanceCard)) ...[
                      const VidyaAlertBanner(
                        variant: VidyaAlertVariant.info,
                        title: 'Parental revocation stays protected',
                        message:
                            'If any active parent personally withdraws consent, access stays paused until that parent grants it again. Paper forms at the school office cannot override a personal withdrawal.',
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    if (summary != null) ...[
                      _ConsentDecisionCard(
                        title: 'Portal and Record Processing',
                        subtitle:
                            'Required for student portal activation and ongoing student sign-in.',
                        isGranted: summary.dataProcessingGranted,
                        isRevokedByAnyParent: summary.anyParentRevokedDataProcessing,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          controller,
                          ConsentType.dataProcessing,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
                          controller,
                          ConsentType.dataProcessing,
                          ConsentStatus.revoked,
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      _ConsentDecisionCard(
                        title: 'ID Card Attendance Scan',
                        subtitle:
                            'Allows teachers to scan your child card code at school gates. Requires portal processing consent as well.',
                        isGranted: summary.attendanceCardGranted,
                        isRevokedByAnyParent: summary.anyParentRevokedAttendanceCard,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          controller,
                          ConsentType.attendanceCard,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
                          controller,
                          ConsentType.attendanceCard,
                          ConsentStatus.revoked,
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      _ConsentDecisionCard(
                        title: 'School Communications',
                        subtitle:
                            'Optional notices and attendance messages from the school.',
                        isGranted: summary.communicationsGranted,
                        isRevokedByAnyParent: !summary.communicationsGranted,
                        isBusy: state.isSubmittingConsent,
                        onGrant: () => _handleDecision(
                          context,
                          controller,
                          ConsentType.communications,
                          ConsentStatus.granted,
                        ),
                        onRevoke: () => _handleDecision(
                          context,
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
                            'Reset Student Password',
                            style: theme.textTheme.titleMedium,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(
                            child.activated
                                ? 'Create a one-time 8-character code valid for 2 hours. Generating a code immediately signs the student out of existing devices.'
                                : 'Your child must complete student account activation before a password reset code can be issued.',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                          if (state.resetError != null) ...[
                            const SizedBox(height: VidyaSpacing.sm),
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.error,
                              title: 'Could not issue reset code',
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
                                  ? const Text('Creating code...')
                                  : const Text('Generate one-time reset code'),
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
                          Text('Your consent log', style: theme.textTheme.titleMedium),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(
                            'Append-only record of consent actions recorded under your parent account.',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          if (state.isLoadingConsents && history == null)
                            const Center(child: CircularProgressIndicator())
                          else if (history == null || history.records.isEmpty)
                            Text(
                              'No consent changes have been recorded from your account yet.',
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
    final theme = Theme.of(context);
    final badgeBg = isGranted ? VidyaColors.successSoft : VidyaColors.warningSoft;
    final badgeFg = isGranted ? VidyaColors.success : VidyaColors.warning;
    final badgeLabel = isGranted
        ? 'Granted'
        : (isRevokedByAnyParent ? 'Withdrawn' : 'Pending');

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
                  child: const Text('Withdraw'),
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              Expanded(
                child: FilledButton(
                  onPressed: isBusy ? null : onGrant,
                  child: const Text('Grant consent'),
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
                  record.consentType.label,
                  style: theme.textTheme.labelLarge,
                ),
              ),
              Text(
                record.status.label,
                style: theme.textTheme.labelMedium?.copyWith(
                  color: granted ? VidyaColors.success : VidyaColors.error,
                ),
              ),
            ],
          ),
          const SizedBox(height: 2),
          Text(
            '${record.capturedVia.label} · ${formatShortDateTime(record.createdAt)} · ${record.consentVersion}',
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
    final theme = Theme.of(context);
    return SensitiveScreenGuard(
      child: AlertDialog(
        title: const Text('One-time student reset code'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Share this code directly with $childName so they can choose a new password from Redeem Reset Code. It disappears once you close this box.',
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
              'Expires ${formatShortDateTime(result.expiresAt)} · Active student sessions closed (${result.revokedSessions}).',
              style: theme.textTheme.bodySmall?.copyWith(
                color: VidyaColors.textSecondary,
              ),
            ),
          ],
        ),
        actions: [
          FilledButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Done, clear code'),
          ),
        ],
      ),
    );
  }
}
