// Student Self Attendance History screen keeping NOT_MARKED separate from ABSENT and honoring consent gates.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/personal_attendance_view.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_portal_controller.dart';

/// Displays paginated self-attendance history for the authenticated consented student.
class StudentAttendanceScreen extends ConsumerWidget {
  const StudentAttendanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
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
                  const VidyaAlertBanner(
                    variant: VidyaAlertVariant.warning,
                    title: 'Parental consent required',
                    message:
                        'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing attendance.',
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  FilledButton(
                    onPressed: () => ref.read(authControllerProvider.notifier).signOut(),
                    child: const Text('Return to sign in'),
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
                  Text('My Attendance', style: theme.textTheme.displaySmall),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    'Daily attendance record (up to 93 days per range)',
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
                      title: 'Could not update attendance',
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
                      const VidyaCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('No attendance days in this range'),
                            SizedBox(height: VidyaSpacing.xs),
                            Text(
                              'Unmarked school days are listed as Not marked rather than Absent.',
                            ),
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
                            : const Text('Load older days'),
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
