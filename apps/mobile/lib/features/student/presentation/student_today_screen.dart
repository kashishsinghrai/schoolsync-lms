// Stitch-aligned Student Today screen featuring text-only Student Identity card and attendance snapshot.

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/student_portal_controller.dart';

/// Displays student identity (text-only `student_card_code`, no QR) and current attendance summary.
class StudentTodayScreen extends ConsumerWidget {
  const StudentTodayScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authControllerProvider);
    final portalState = ref.watch(studentPortalControllerProvider);
    final controller = ref.read(studentPortalControllerProvider.notifier);
    final theme = Theme.of(context);
    final user = authState.user;
    final school = authState.school;
    final profile = authState.studentProfile;
    final report = portalState.report;

    final admissionNumber = report?.admissionNumber ?? profile?.admissionNumber ?? 'Unavailable';
    final cardCode = report?.studentCardCode ?? profile?.studentCardCode ?? 'Unavailable';
    final gradeLevel = report?.gradeLevel ?? profile?.gradeLevel;
    final latestEntry = portalState.items.isNotEmpty ? portalState.items.first : null;

    if (portalState.isConsentBlocked) {
      return _ConsentGateNotice(onSignOut: () => ref.read(authControllerProvider.notifier).signOut());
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
                  Text(
                    'Welcome, ${report?.fullName ?? user?.fullName ?? 'Student'}',
                    style: theme.textTheme.displaySmall,
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    school != null
                        ? '${school.name} · Student portal'
                        : 'Student attendance portal',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                'Student Identity',
                                style: theme.textTheme.titleLarge,
                              ),
                            ),
                            if (gradeLevel != null)
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: VidyaSpacing.sm,
                                  vertical: VidyaSpacing.xs,
                                ),
                                decoration: BoxDecoration(
                                  color: VidyaColors.primarySoft,
                                  borderRadius: BorderRadius.circular(VidyaRadii.sm),
                                ),
                                child: Text(
                                  'Grade $gradeLevel',
                                  style: theme.textTheme.labelMedium?.copyWith(
                                    color: VidyaColors.primary,
                                  ),
                                ),
                              ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        _StudentIdField(
                          label: 'Student name',
                          value: report?.fullName ?? user?.fullName ?? 'Student',
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        _StudentIdField(
                          label: 'Admission number',
                          value: admissionNumber,
                          monospace: true,
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        _StudentIdField(
                          key: const ValueKey('student-card-code-text'),
                          label: 'Attendance card code',
                          value: cardCode,
                          monospace: true,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                'My attendance',
                                style: theme.textTheme.titleLarge,
                              ),
                            ),
                            TextButton(
                              onPressed: () => context.go('/student/attendance'),
                              child: const Text('Full history'),
                            ),
                          ],
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        if (portalState.isLoading && report == null)
                          const Padding(
                            padding: EdgeInsets.symmetric(vertical: VidyaSpacing.md),
                            child: Center(child: CircularProgressIndicator()),
                          )
                        else if (portalState.errorMessage != null && report == null)
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              VidyaAlertBanner(
                                variant: VidyaAlertVariant.error,
                                title: 'Could not load attendance',
                                message: portalState.errorMessage!,
                              ),
                              const SizedBox(height: VidyaSpacing.sm),
                              FilledButton(
                                onPressed: () => controller.loadAttendance(),
                                child: const Text('Retry'),
                              ),
                            ],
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
                                    'Latest: ${formatHumanDate(latestEntry.attendanceDate)}',
                                    style: theme.textTheme.bodyMedium,
                                  ),
                                  Text(
                                    latestEntry.isNotMarked
                                        ? 'Not marked'
                                        : latestEntry.status!.label,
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
                              'No attendance marks recorded yet this month.',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                          const SizedBox(height: VidyaSpacing.md),
                          Wrap(
                            spacing: VidyaSpacing.md,
                            runSpacing: VidyaSpacing.sm,
                            children: [
                              _MetricTile(
                                label: 'Present',
                                count: report.summary.presentCount,
                              ),
                              _MetricTile(
                                label: 'Absent',
                                count: report.summary.absentCount,
                              ),
                              _MetricTile(
                                label: 'Late',
                                count: report.summary.lateCount,
                              ),
                              _MetricTile(
                                label: 'Not marked',
                                count: report.summary.notMarkedCount,
                              ),
                            ],
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.go('/student/attendance'),
                              icon: const Icon(Icons.fact_check_outlined, size: 18),
                              label: const Text('View Attendance'),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StudentIdField extends StatelessWidget {
  const _StudentIdField({
    super.key,
    required this.label,
    required this.value,
    this.monospace = false,
  });

  final String label;
  final String value;
  final bool monospace;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(
        horizontal: VidyaSpacing.md,
        vertical: VidyaSpacing.sm,
      ),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: VidyaColors.border),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: theme.textTheme.bodySmall?.copyWith(
              color: VidyaColors.textSecondary,
            ),
          ),
          const SizedBox(width: VidyaSpacing.md),
          Flexible(
            child: SelectableText(
              value,
              textAlign: TextAlign.right,
              style: monospace
                  ? VidyaTypography.tabular(theme.textTheme.titleMedium)
                  : theme.textTheme.titleMedium,
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricTile extends StatelessWidget {
  const _MetricTile({required this.label, required this.count});

  final String label;
  final int count;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '$count',
          style: VidyaTypography.tabular(theme.textTheme.headlineMedium),
        ),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(
            color: VidyaColors.textSecondary,
          ),
        ),
      ],
    );
  }
}

class _ConsentGateNotice extends StatelessWidget {
  const _ConsentGateNotice({required this.onSignOut});

  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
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
                      'Student portal access is currently paused because parental data processing consent is missing or withdrawn. Ask your parent or school office to enable it.',
                ),
                const SizedBox(height: VidyaSpacing.md),
                FilledButton(
                  onPressed: onSignOut,
                  child: const Text('Return to sign in'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
