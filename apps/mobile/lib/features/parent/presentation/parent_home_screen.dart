// Stitch-aligned Parent Home screen with child switcher, daily status summary, and consent alerts.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/localization/localized_labels.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/parent_portal_controller.dart';
import 'parent_child_switcher.dart';

/// Displays real linked child attendance snapshots and consent status without unbuilt placeholders.
class ParentHomeScreen extends ConsumerWidget {
  const ParentHomeScreen({super.key});

  String _firstName(String fullName, AppLocalizations l10n) {
    final trimmed = fullName.trim();
    if (trimmed.isEmpty) {
      return l10n.roleParent;
    }
    return trimmed.split(RegExp(r'\s+')).first;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeTag = intlLocaleTagForLanguage(l10n.localeName);
    final authState = ref.watch(authControllerProvider);
    final portalState = ref.watch(parentPortalControllerProvider);
    final theme = Theme.of(context);
    final user = authState.user;
    final school = authState.school;
    final activeChild = portalState.selectedChild;
    final consentSummary = portalState.effectiveConsentSummary;
    final report = portalState.attendanceReport;
    final latestEntry =
        portalState.attendanceItems.isNotEmpty ? portalState.attendanceItems.first : null;

    return RefreshIndicator(
      onRefresh: () => ref.read(parentPortalControllerProvider.notifier).loadInitial(),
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
                  Text(
                    l10n.helloGreeting(_firstName(user?.fullName ?? '', l10n)),
                    style: theme.textTheme.displaySmall,
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    school != null
                        ? l10n.familyPortalForSchool(school.name)
                        : l10n.familyPortalFallback,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  if (portalState.isLoadingChildren && portalState.children.isEmpty)
                    const Center(
                      child: Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: CircularProgressIndicator(),
                      ),
                    )
                  else if (portalState.childrenError != null && portalState.children.isEmpty)
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.error,
                          title: l10n.loadChildrenErrorTitle,
                          message: portalState.childrenError!,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        FilledButton(
                          onPressed: () => ref
                              .read(parentPortalControllerProvider.notifier)
                              .loadInitial(),
                          child: Text(l10n.retryButton),
                        ),
                      ],
                    )
                  else if (activeChild == null)
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(l10n.noLinkedChildrenTitle),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(l10n.noLinkedChildrenBody),
                        ],
                      ),
                    )
                  else ...[
                    ParentChildSwitcher(
                      children: portalState.children,
                      selectedChild: activeChild,
                      onSelectChild: (id) =>
                          ref.read(parentPortalControllerProvider.notifier).selectChild(id),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (consentSummary != null &&
                        (!consentSummary.dataProcessingGranted ||
                            !consentSummary.attendanceCardGranted)) ...[
                      VidyaAlertBanner(
                        variant: VidyaAlertVariant.warning,
                        title: !consentSummary.dataProcessingGranted
                            ? l10n.studentPortalPausedTitle
                            : l10n.cardScanPausedTitle,
                        message: !consentSummary.dataProcessingGranted
                            ? l10n.studentPortalPausedBody
                            : l10n.cardScanPausedBody,
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: OutlinedButton.icon(
                          onPressed: () => context.go('/parent/consents'),
                          icon: const Icon(Icons.verified_user_outlined, size: 18),
                          label: Text(l10n.reviewConsentsButton),
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  l10n.attendanceOverviewTitle,
                                  style: theme.textTheme.titleLarge,
                                ),
                              ),
                              TextButton(
                                onPressed: () => context.go('/parent/attendance'),
                                child: Text(l10n.fullHistoryButton),
                              ),
                            ],
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          if (portalState.isLoadingAttendance && report == null)
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: VidyaSpacing.md),
                              child: Center(child: CircularProgressIndicator()),
                            )
                          else if (portalState.attendanceError != null && report == null)
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.error,
                              title: l10n.attendanceUnavailableTitle,
                              message: portalState.attendanceError!,
                            )
                          else if (report != null) ...[
                            if (latestEntry != null)
                              Container(
                                width: double.infinity,
                                padding: const EdgeInsets.all(VidyaSpacing.sm),
                                decoration: BoxDecoration(
                                  color: VidyaColors.surfaceSubtle,
                                  borderRadius: BorderRadius.circular(VidyaRadii.sm),
                                  border: Border.all(color: VidyaColors.border),
                                ),
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      l10n.latestAttendanceLabel(
                                        formatHumanDate(
                                          latestEntry.attendanceDate,
                                          localeTag: localeTag,
                                        ),
                                      ),
                                      style: theme.textTheme.bodyMedium,
                                    ),
                                    Text(
                                      latestEntry.isNotMarked
                                          ? l10n.statusNotMarked
                                          : localizedAttendanceStatus(l10n, latestEntry.status!),
                                      style: theme.textTheme.labelLarge?.copyWith(
                                        color: latestEntry.isNotMarked
                                            ? VidyaColors.textSecondary
                                            : latestEntry.status == AttendanceStatus.present
                                                ? VidyaColors.success
                                                : VidyaColors.textPrimary,
                                      ),
                                    ),
                                  ],
                                ),
                              )
                            else
                              Text(
                                l10n.noDailyRecordsInWindow,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                            const SizedBox(height: VidyaSpacing.md),
                            Wrap(
                              spacing: VidyaSpacing.md,
                              runSpacing: VidyaSpacing.sm,
                              children: [
                                _MiniMetric(
                                  label: l10n.statusPresent,
                                  value: report.summary.presentCount,
                                ),
                                _MiniMetric(
                                  label: l10n.statusAbsent,
                                  value: report.summary.absentCount,
                                ),
                                _MiniMetric(
                                  label: l10n.statusLate,
                                  value: report.summary.lateCount,
                                ),
                                _MiniMetric(
                                  label: l10n.statusNotMarked,
                                  value: report.summary.notMarkedCount,
                                ),
                              ],
                            ),
                          ],
                        ],
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            l10n.studentRecordSafetyTitle,
                            style: theme.textTheme.titleMedium,
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          _RecordDetailRow(
                            label: l10n.admissionNumberLabel,
                            value: activeChild.admissionNumber,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          _RecordDetailRow(
                            label: l10n.studentCardCodeLabel,
                            value: activeChild.studentCardCode,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          _RecordDetailRow(
                            label: l10n.studentAccountLabel,
                            value: activeChild.activated
                                ? l10n.studentActivatedLabel
                                : l10n.studentWaitingActivationLabel,
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.go('/parent/consents'),
                              icon: const Icon(Icons.lock_reset_outlined, size: 18),
                              label: Text(l10n.manageConsentsResetButton),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          SizedBox(
                            width: double.infinity,
                            child: FilledButton.tonalIcon(
                              onPressed: () => context.push('/parent/academics'),
                              icon: const Icon(Icons.assignment_outlined, size: 18),
                              label: Text(l10n.homeworkAndQuizTitle),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.push('/parent/report-card'),
                              icon: const Icon(Icons.school_outlined, size: 18),
                              label: Text(l10n.reportCardTitle),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.push('/parent/fees'),
                              icon: const Icon(Icons.receipt_long_outlined, size: 18),
                              label: Text(l10n.feesAndReceiptsTitle),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.push('/parent/concerns'),
                              icon: const Icon(Icons.support_agent_outlined, size: 18),
                              label: Text(l10n.raiseConcernTitle),
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.sm),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.push('/parent/trust'),
                              icon: const Icon(Icons.verified_outlined, size: 18),
                              label: Text(l10n.trustDashboardTitle),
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

class _MiniMetric extends StatelessWidget {
  const _MiniMetric({required this.label, required this.value});

  final String label;
  final int value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '$value',
          style: VidyaTypography.tabular(theme.textTheme.headlineMedium),
        ),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
        ),
      ],
    );
  }
}

class _RecordDetailRow extends StatelessWidget {
  const _RecordDetailRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
        ),
        const SizedBox(width: VidyaSpacing.md),
        Flexible(
          child: Text(
            value,
            textAlign: TextAlign.right,
            style: VidyaTypography.tabular(theme.textTheme.bodyMedium),
          ),
        ),
      ],
    );
  }
}
