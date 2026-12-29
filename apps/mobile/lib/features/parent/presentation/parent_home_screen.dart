// Stitch-aligned Parent Home screen with child switcher, daily status summary, and consent alerts.

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/parent_portal_controller.dart';
import 'parent_child_switcher.dart';

/// Displays real linked child attendance snapshots and consent status without unbuilt placeholders.
class ParentHomeScreen extends ConsumerWidget {
  const ParentHomeScreen({super.key});

  String _firstName(String fullName) {
    final trimmed = fullName.trim();
    if (trimmed.isEmpty) {
      return 'Parent';
    }
    return trimmed.split(RegExp(r'\s+')).first;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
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
                    'Hello, ${_firstName(user?.fullName ?? '')}',
                    style: theme.textTheme.displaySmall,
                  ),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    school != null
                        ? '${school.name} · Family portal'
                        : 'Family attendance and consent portal',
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
                          title: 'Could not load linked children',
                          message: portalState.childrenError!,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        FilledButton(
                          onPressed: () => ref
                              .read(parentPortalControllerProvider.notifier)
                              .loadInitial(),
                          child: const Text('Retry'),
                        ),
                      ],
                    )
                  else if (activeChild == null)
                    const VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('No linked children yet'),
                          SizedBox(height: VidyaSpacing.xs),
                          Text(
                            'Ask your school office to link your child to this parent account.',
                          ),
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
                            ? 'Student portal access is paused'
                            : 'ID card scan consent is paused',
                        message: !consentSummary.dataProcessingGranted
                            ? 'Data processing consent is missing or withdrawn. Attendance history stays visible here, while student activation and ID card scans are paused.'
                            : 'ID card attendance scan consent is paused. Classroom roster marking remains available.',
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: OutlinedButton.icon(
                          onPressed: () => context.go('/parent/consents'),
                          icon: const Icon(Icons.verified_user_outlined, size: 18),
                          label: const Text('Review consents'),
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
                                  'Attendance overview',
                                  style: theme.textTheme.titleLarge,
                                ),
                              ),
                              TextButton(
                                onPressed: () => context.go('/parent/attendance'),
                                child: const Text('Full history'),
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
                              title: 'Attendance unavailable',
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
                                'No daily records found in the current window.',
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
                                  label: 'Present',
                                  value: report.summary.presentCount,
                                ),
                                _MiniMetric(
                                  label: 'Absent',
                                  value: report.summary.absentCount,
                                ),
                                _MiniMetric(
                                  label: 'Late',
                                  value: report.summary.lateCount,
                                ),
                                _MiniMetric(
                                  label: 'Not marked',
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
                          Text('Student record & safety', style: theme.textTheme.titleMedium),
                          const SizedBox(height: VidyaSpacing.sm),
                          _RecordDetailRow(
                            label: 'Admission number',
                            value: activeChild.admissionNumber,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          _RecordDetailRow(
                            label: 'Attendance card code',
                            value: activeChild.studentCardCode,
                          ),
                          const SizedBox(height: VidyaSpacing.xs),
                          _RecordDetailRow(
                            label: 'Student account',
                            value: activeChild.activated
                                ? 'Activated'
                                : 'Waiting for student activation',
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () => context.go('/parent/consents'),
                              icon: const Icon(Icons.lock_reset_outlined, size: 18),
                              label: const Text('Manage consents & password reset'),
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
