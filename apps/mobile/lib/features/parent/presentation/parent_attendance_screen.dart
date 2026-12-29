// Parent Attendance History screen with 93-day bounded range, pagination, and zero staff PII.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/personal_attendance_view.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/parent_portal_controller.dart';
import 'parent_child_switcher.dart';

/// Displays paginated redacted attendance history for the selected linked child.
class ParentAttendanceScreen extends ConsumerWidget {
  const ParentAttendanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(parentPortalControllerProvider);
    final controller = ref.read(parentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final child = state.selectedChild;
    final report = state.attendanceReport;
    final consentSummary = state.effectiveConsentSummary;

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
                  Text(l10n.childAttendanceTitle, style: theme.textTheme.displaySmall),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    l10n.childAttendanceSubtitle,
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
                  if (consentSummary != null && !consentSummary.dataProcessingGranted) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.warning,
                      title: l10n.dpWithdrawnBannerTitle,
                      message: l10n.dpWithdrawnBannerBody,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (child != null) ...[
                    PersonalAttendanceDateFilterBar(
                      activeFromDate: state.filterFromDate ?? report?.fromDate,
                      activeToDate: state.filterToDate ?? report?.toDate,
                      isCustomRange:
                          state.filterFromDate != null || state.filterToDate != null,
                      isBusy: state.isLoadingAttendance,
                      onApplyRange: (from, to) =>
                          controller.applyAttendanceDateRange(fromDate: from, toDate: to),
                      onResetRange: controller.resetAttendanceDateRange,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.attendanceError != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: l10n.unableToUpdateAttendanceTitle,
                      message: state.attendanceError!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.isLoadingAttendance && report == null)
                    const Center(
                      child: Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: CircularProgressIndicator(),
                      ),
                    )
                  else if (child == null)
                    VidyaCard(
                      child: Text(l10n.noLinkedChildAttendanceHint),
                    )
                  else if (report != null) ...[
                    PersonalAttendanceSummaryCard(
                      summary: report.summary,
                      fromDate: report.fromDate,
                      toDate: report.toDate,
                      schoolTimezone: report.schoolTimezone,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.attendanceItems.isEmpty)
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(l10n.noAttendanceDaysTitle),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(l10n.noAttendanceDaysParentHint),
                          ],
                        ),
                      )
                    else
                      for (final entry in state.attendanceItems) ...[
                        PersonalAttendanceEntryCard(entry: entry),
                        const SizedBox(height: VidyaSpacing.sm),
                      ],
                    if (state.hasMoreAttendance) ...[
                      const SizedBox(height: VidyaSpacing.sm),
                      OutlinedButton(
                        onPressed:
                            state.isLoadingMoreAttendance ? null : controller.loadMoreAttendance,
                        child: state.isLoadingMoreAttendance
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : Text(l10n.loadOlderDaysButton),
                      ),
                    ],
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
