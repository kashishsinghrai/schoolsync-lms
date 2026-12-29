// Student Self Attendance History screen keeping NOT_MARKED separate from ABSENT and honoring consent gates.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/personal_attendance_view.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_portal_controller.dart';

/// Displays paginated self-attendance history for the authenticated consented student.
class StudentAttendanceScreen extends ConsumerWidget {
  const StudentAttendanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(studentPortalControllerProvider);
    final controller = ref.read(studentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final report = state.report;

    if (state.isConsentBlocked) {
      return Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: VidyaCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  VidyaAlertBanner(
                    variant: VidyaAlertVariant.warning,
                    title: l10n.parentalConsentGateTitle,
                    message: l10n.parentalConsentGateAttendanceBody,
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
      );
    }

    return RefreshIndicator(
      onRefresh: () => controller.loadAttendance(),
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
                  Text(l10n.myAttendanceScreenTitle, style: theme.textTheme.displaySmall),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    l10n.myAttendanceScreenSubtitle,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  PersonalAttendanceDateFilterBar(
                    activeFromDate: state.filterFromDate ?? report?.fromDate,
                    activeToDate: state.filterToDate ?? report?.toDate,
                    isCustomRange:
                        state.filterFromDate != null || state.filterToDate != null,
                    isBusy: state.isLoading,
                    onApplyRange: (from, to) =>
                        controller.applyDateRange(fromDate: from, toDate: to),
                    onResetRange: controller.resetDateRange,
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  if (state.errorMessage != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: l10n.couldNotLoadAttendanceTitle,
                      message: state.errorMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.isLoading && report == null)
                    const Center(
                      child: Padding(
                        padding: EdgeInsets.all(VidyaSpacing.xl),
                        child: CircularProgressIndicator(),
                      ),
                    )
                  else if (report != null) ...[
                    PersonalAttendanceSummaryCard(
                      summary: report.summary,
                      fromDate: report.fromDate,
                      toDate: report.toDate,
                      schoolTimezone: report.schoolTimezone,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    if (state.items.isEmpty)
                      VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(l10n.noAttendanceDaysTitle),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(l10n.unmarkedDaysNote),
                          ],
                        ),
                      )
                    else
                      for (final entry in state.items) ...[
                        PersonalAttendanceEntryCard(entry: entry),
                        const SizedBox(height: VidyaSpacing.sm),
                      ],
                    if (state.hasMore) ...[
                      const SizedBox(height: VidyaSpacing.sm),
                      OutlinedButton(
                        onPressed: state.isLoadingMore ? null : controller.loadMore,
                        child: state.isLoadingMore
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
