// Parent Fees & Receipts view showing child invoices, manual payment guidance, and official receipts.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/parent_portal_controller.dart';
import '../application/parent_trust_ops_controller.dart';
import '../domain/trust_ops_models.dart';
import 'parent_child_switcher.dart';

class ParentFeesScreen extends ConsumerWidget {
  const ParentFeesScreen({super.key});

  String _formatDate(DateTime date, String localeTag) {
    return DateFormat('d MMM y', localeTag).format(date.toLocal());
  }

  Future<void> _openReceiptModal(
    BuildContext context,
    WidgetRef ref,
    String studentId,
    String paymentId,
  ) async {
    final controller = ref.read(parentFeesControllerProvider(studentId).notifier);
    final receipt = await controller.fetchReceipt(paymentId);
    if (!context.mounted) {
      return;
    }
    if (receipt == null) {
      final err = ref.read(parentFeesControllerProvider(studentId)).errorMessage;
      if (err != null) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
      }
      return;
    }

    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    await showDialog<void>(
      context: context,
      builder: (dialogContext) {
        final theme = Theme.of(dialogContext);
        return AlertDialog(
          title: Text('${l10n.receiptNumberLabel}: ${receipt.receiptNumber}'),
          content: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                VidyaBoundaryBadge.deterministic(
                  label: l10n.deterministicLedgerBadge,
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  '${receipt.schoolName} (${receipt.schoolCode})',
                  style: theme.textTheme.titleSmall,
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  '${receipt.studentName}${receipt.className != null ? ' · ${receipt.className}' : ''}',
                  style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
                ),
                const Divider(height: VidyaSpacing.lg),
                _ReceiptRow(label: receipt.invoiceTitle, value: formatPaiseInr(receipt.amountPaise)),
                _ReceiptRow(
                  label: l10n.paymentModeLabel,
                  value: localizedPaymentMode(receipt.paymentMode),
                ),
                _ReceiptRow(
                  label: 'Paid on',
                  value: DateFormat('d MMM y, h:mm a', localeTag).format(receipt.paidAt.toLocal()),
                ),
                if (receipt.externalReference != null && receipt.externalReference!.isNotEmpty)
                  _ReceiptRow(label: 'Reference', value: receipt.externalReference!),
                _ReceiptRow(label: l10n.recordedByLabel, value: receipt.recordedByName),
                const Divider(height: VidyaSpacing.md),
                _ReceiptRow(
                  label: l10n.totalDueLabel,
                  value: formatPaiseInr(receipt.balancePaise),
                ),
              ],
            ),
          ),
          actions: [
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Close'),
            ),
          ],
        );
      },
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final theme = Theme.of(context);
    final portalState = ref.watch(parentPortalControllerProvider);
    final activeChild = portalState.selectedChild;

    if (activeChild == null) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.feesAndReceiptsTitle)),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Text(l10n.noLinkedChildrenTitle),
          ),
        ),
      );
    }

    final feesState = ref.watch(parentFeesControllerProvider(activeChild.studentId));
    final feesController = ref.read(parentFeesControllerProvider(activeChild.studentId).notifier);
    final summary = feesState.summary;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.feesAndReceiptsTitle)),
      body: RefreshIndicator(
        onRefresh: feesController.load,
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
                    if (feesState.isConsentBlocked)
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.warning,
                        title: l10n.feesAndReceiptsTitle,
                        message: l10n.parentalConsentGateFeesBody,
                      )
                    else if (feesState.errorMessage != null)
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.error,
                        title: l10n.feesAndReceiptsTitle,
                        message: feesState.errorMessage!,
                      )
                    else if (feesState.isLoading && summary == null)
                      const Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else if (summary != null) ...[
                      VidyaCard(
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(l10n.totalDueLabel, style: theme.textTheme.bodySmall),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  formatPaiseInr(summary.totalDuePaise),
                                  style: VidyaTypography.tabular(theme.textTheme.headlineMedium),
                                ),
                              ],
                            ),
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.end,
                              children: [
                                Text(l10n.totalPaidLabel, style: theme.textTheme.bodySmall),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  formatPaiseInr(summary.totalPaidPaise),
                                  style: VidyaTypography.tabular(theme.textTheme.titleMedium)
                                      .copyWith(color: VidyaColors.success),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.info,
                        title: l10n.manualPaymentNoticeTitle,
                        message: summary.paymentInstructions,
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                      if (summary.invoices.isEmpty)
                        VidyaCard(
                          child: Text(
                            l10n.noInvoicesYet,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                        )
                      else
                        for (final inv in summary.invoices) ...[
                          VidyaCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(inv.title, style: theme.textTheme.titleMedium),
                                    ),
                                    _InvoiceBadge(status: inv.status),
                                  ],
                                ),
                                const SizedBox(height: VidyaSpacing.xs),
                                Text(
                                  '${localizedFeeCategory(inv.category)} · Due ${_formatDate(inv.dueDate, localeTag)}',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: VidyaColors.textSecondary,
                                  ),
                                ),
                                const SizedBox(height: VidyaSpacing.sm),
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      'Total: ${formatPaiseInr(inv.amountPaise)}',
                                      style: VidyaTypography.tabular(theme.textTheme.bodyMedium),
                                    ),
                                    Text(
                                      'Balance: ${formatPaiseInr(inv.balancePaise)}',
                                      style: VidyaTypography.tabular(theme.textTheme.bodyMedium)
                                          .copyWith(fontWeight: FontWeight.w600),
                                    ),
                                  ],
                                ),
                                if (inv.payments.isNotEmpty) ...[
                                  const SizedBox(height: VidyaSpacing.sm),
                                  for (final pmt in inv.payments)
                                    Align(
                                      alignment: Alignment.centerRight,
                                      child: OutlinedButton.icon(
                                        onPressed: feesState.isLoadingReceipt
                                            ? null
                                            : () => _openReceiptModal(
                                                  context,
                                                  ref,
                                                  activeChild.studentId,
                                                  pmt.id,
                                                ),
                                        icon: const Icon(Icons.receipt_long_outlined, size: 18),
                                        label: Text('${l10n.viewReceiptButton} (${pmt.receiptNumber})'),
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

class _InvoiceBadge extends StatelessWidget {
  const _InvoiceBadge({required this.status});

  final InvoiceStatus status;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, label) = switch (status) {
      InvoiceStatus.paid => (
          VidyaColors.successSoft,
          VidyaColors.success,
          'Paid',
        ),
      InvoiceStatus.overdue => (
          VidyaColors.errorSoft,
          VidyaColors.error,
          'Overdue',
        ),
      InvoiceStatus.dueSoon => (
          VidyaColors.warningSoft,
          VidyaColors.warning,
          'Due soon',
        ),
      InvoiceStatus.partial => (
          VidyaColors.primarySoft,
          VidyaColors.primary,
          'Partial',
        ),
      InvoiceStatus.waived => (
          VidyaColors.surfaceSubtle,
          VidyaColors.textSecondary,
          'Waived',
        ),
      InvoiceStatus.pending => (
          VidyaColors.surfaceSubtle,
          VidyaColors.textSecondary,
          'Pending',
        ),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelSmall?.copyWith(color: fg),
      ),
    );
  }
}

class _ReceiptRow extends StatelessWidget {
  const _ReceiptRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              label,
              style: Theme.of(context)
                  .textTheme
                  .bodySmall
                  ?.copyWith(color: VidyaColors.textSecondary),
            ),
          ),
          Text(
            value,
            style: VidyaTypography.tabular(Theme.of(context).textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }
}
