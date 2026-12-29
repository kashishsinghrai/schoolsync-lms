// Shared redacted attendance summary, bounded date-range filter bar, and daily entry cards.

import 'package:material_ui/material_ui.dart';

import '../../core/theme/vidya_tokens.dart';
import '../models/personal_attendance.dart';
import 'vidya_components.dart';

/// Displays attendance counts for a bounded range, keeping `NOT_MARKED` separate from `ABSENT`.
class PersonalAttendanceSummaryCard extends StatelessWidget {
  const PersonalAttendanceSummaryCard({
    super.key,
    required this.summary,
    required this.fromDate,
    required this.toDate,
    required this.schoolTimezone,
  });

  final PersonalAttendanceSummary summary;
  final String fromDate;
  final String toDate;
  final String schoolTimezone;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Attendance summary', style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      '${formatHumanDate(fromDate)} – ${formatHumanDate(toDate)} · $schoolTimezone',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: VidyaSpacing.sm,
                  vertical: VidyaSpacing.xs,
                ),
                decoration: BoxDecoration(
                  color: VidyaColors.surfaceSubtle,
                  borderRadius: BorderRadius.circular(VidyaRadii.sm),
                  border: Border.all(color: VidyaColors.border),
                ),
                child: Text(
                  '${summary.totalDays} days',
                  style: VidyaTypography.tabular(theme.textTheme.labelMedium),
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.md),
          Wrap(
            spacing: VidyaSpacing.sm,
            runSpacing: VidyaSpacing.sm,
            children: [
              _SummaryStatChip(
                label: 'Present',
                count: summary.presentCount,
                background: VidyaColors.successSoft,
                foreground: VidyaColors.success,
              ),
              _SummaryStatChip(
                label: 'Absent',
                count: summary.absentCount,
                background: VidyaColors.errorSoft,
                foreground: VidyaColors.error,
              ),
              _SummaryStatChip(
                label: 'Late',
                count: summary.lateCount,
                background: VidyaColors.warningSoft,
                foreground: VidyaColors.warning,
              ),
              if (summary.halfDayCount > 0)
                _SummaryStatChip(
                  label: 'Half day',
                  count: summary.halfDayCount,
                  background: VidyaColors.primarySoft,
                  foreground: VidyaColors.primary,
                ),
              if (summary.excusedCount > 0)
                _SummaryStatChip(
                  label: 'Excused',
                  count: summary.excusedCount,
                  background: VidyaColors.surfaceSubtle,
                  foreground: VidyaColors.textPrimary,
                ),
              _SummaryStatChip(
                label: 'Not marked',
                count: summary.notMarkedCount,
                background: VidyaColors.surfaceSubtle,
                foreground: VidyaColors.textSecondary,
              ),
              if (summary.consentPendingCount > 0)
                _SummaryStatChip(
                  label: 'Consent pending',
                  count: summary.consentPendingCount,
                  background: VidyaColors.warningSoft,
                  foreground: VidyaColors.warning,
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _SummaryStatChip extends StatelessWidget {
  const _SummaryStatChip({
    required this.label,
    required this.count,
    required this.background,
    required this.foreground,
  });

  final String label;
  final int count;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: VidyaSpacing.sm,
        vertical: VidyaSpacing.xs,
      ),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: foreground.withValues(alpha: 0.25)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            '$count',
            style: VidyaTypography.tabular(
              theme.textTheme.labelLarge?.copyWith(color: foreground),
            ),
          ),
          const SizedBox(width: 6),
          Text(
            label,
            style: theme.textTheme.labelMedium?.copyWith(color: foreground),
          ),
        ],
      ),
    );
  }
}

/// Bounded date-window filter bar supporting quick windows and a 93-day capped picker.
class PersonalAttendanceDateFilterBar extends StatelessWidget {
  const PersonalAttendanceDateFilterBar({
    super.key,
    required this.activeFromDate,
    required this.activeToDate,
    required this.isCustomRange,
    required this.isBusy,
    required this.onApplyRange,
    required this.onResetRange,
  });

  final String? activeFromDate;
  final String? activeToDate;
  final bool isCustomRange;
  final bool isBusy;
  final void Function(DateTime fromDate, DateTime toDate) onApplyRange;
  final VoidCallback onResetRange;

  DateTime _effectiveEndDate() {
    final local = DateTime.now();
    final localDate = DateTime(local.year, local.month, local.day);
    if (activeToDate == null) {
      return localDate;
    }
    final parsed = parseIsoDate(activeToDate!);
    return parsed.isAfter(localDate) ? parsed : localDate;
  }

  Future<void> _pickRange(BuildContext context) async {
    final lastDate = _effectiveEndDate();
    final earliestHistory = lastDate.subtract(const Duration(days: 365 * 2));
    final initialStart = activeFromDate != null
        ? parseIsoDate(activeFromDate!)
        : DateTime(lastDate.year, lastDate.month, 1);
    final initialEnd = activeToDate != null ? parseIsoDate(activeToDate!) : lastDate;

    final picked = await showDateRangePicker(
      context: context,
      firstDate: earliestHistory,
      lastDate: lastDate,
      initialDateRange: DateTimeRange(
        start: initialStart.isAfter(initialEnd) ? initialEnd : initialStart,
        end: initialEnd.isAfter(lastDate) ? lastDate : initialEnd,
      ),
      helpText: 'Select up to $maxAttendanceRangeDays days',
    );
    if (picked == null) {
      return;
    }
    onApplyRange(picked.start, picked.end);
  }

  @override
  Widget build(BuildContext context) {
    final anchor = _effectiveEndDate();
    final last7Start = anchor.subtract(const Duration(days: 6));
    final last30Start = anchor.subtract(const Duration(days: 29));
    final maxWindowStart =
        anchor.subtract(const Duration(days: maxAttendanceRangeDays - 1));

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          FilterChip(
            label: const Text('This month'),
            selected: !isCustomRange,
            onSelected: isBusy ? null : (_) => onResetRange(),
          ),
          const SizedBox(width: VidyaSpacing.sm),
          ActionChip(
            label: const Text('Last 7 days'),
            onPressed: isBusy ? null : () => onApplyRange(last7Start, anchor),
          ),
          const SizedBox(width: VidyaSpacing.sm),
          ActionChip(
            label: const Text('Last 30 days'),
            onPressed: isBusy ? null : () => onApplyRange(last30Start, anchor),
          ),
          const SizedBox(width: VidyaSpacing.sm),
          ActionChip(
            label: const Text('Last 90 days'),
            onPressed: isBusy ? null : () => onApplyRange(maxWindowStart, anchor),
          ),
          const SizedBox(width: VidyaSpacing.sm),
          OutlinedButton.icon(
            onPressed: isBusy ? null : () => _pickRange(context),
            icon: const Icon(Icons.date_range_outlined, size: 18),
            label: const Text('Custom'),
          ),
        ],
      ),
    );
  }
}

/// Renders one day's redacted attendance row without staff identifiers or correction reasons.
class PersonalAttendanceEntryCard extends StatelessWidget {
  const PersonalAttendanceEntryCard({
    super.key,
    required this.entry,
  });

  final PersonalAttendanceEntry entry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final (String statusText, Color bg, Color fg, IconData icon) =
        entry.isNotMarked
            ? (
                'Not marked',
                VidyaColors.surfaceSubtle,
                VidyaColors.textSecondary,
                Icons.remove_circle_outline,
              )
            : switch (entry.status!) {
                AttendanceStatus.present => (
                    'Present',
                    VidyaColors.successSoft,
                    VidyaColors.success,
                    Icons.check_circle_outline,
                  ),
                AttendanceStatus.absent => (
                    'Absent',
                    VidyaColors.errorSoft,
                    VidyaColors.error,
                    Icons.cancel_outlined,
                  ),
                AttendanceStatus.late => (
                    'Late',
                    VidyaColors.warningSoft,
                    VidyaColors.warning,
                    Icons.schedule,
                  ),
                AttendanceStatus.halfDay => (
                    'Half day',
                    VidyaColors.primarySoft,
                    VidyaColors.primary,
                    Icons.timelapse_outlined,
                  ),
                AttendanceStatus.excused => (
                    'Excused',
                    VidyaColors.surfaceSubtle,
                    VidyaColors.textPrimary,
                    Icons.verified_outlined,
                  ),
              };

    return VidyaCard(
      padding: const EdgeInsets.all(VidyaSpacing.md),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 38,
            height: 38,
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(VidyaRadii.sm),
            ),
            child: Icon(icon, color: fg, size: 20),
          ),
          const SizedBox(width: VidyaSpacing.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  formatHumanDate(entry.attendanceDate),
                  style: theme.textTheme.titleMedium,
                ),
                const SizedBox(height: 2),
                Text(
                  '${entry.className} · Section ${entry.sectionName} (${entry.academicYearName})',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: VidyaColors.textSecondary,
                  ),
                ),
                if (entry.captureMode != null ||
                    entry.consentState == AttendanceConsentState.consentPending ||
                    entry.wasCorrected) ...[
                  const SizedBox(height: VidyaSpacing.xs),
                  Wrap(
                    spacing: VidyaSpacing.sm,
                    runSpacing: VidyaSpacing.xs,
                    children: [
                      if (entry.captureMode != null)
                        _MetaTag(text: entry.captureMode!.label),
                      if (entry.consentState == AttendanceConsentState.consentPending)
                        const _MetaTag(
                          text: 'Consent pending',
                          highlightColor: VidyaColors.warning,
                        ),
                      if (entry.wasCorrected)
                        _MetaTag(
                          text: entry.correctedAt != null
                              ? 'Edited ${formatShortDateTime(entry.correctedAt!)}'
                              : 'Edited',
                        ),
                    ],
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(width: VidyaSpacing.sm),
          Container(
            padding: const EdgeInsets.symmetric(
              horizontal: VidyaSpacing.sm,
              vertical: VidyaSpacing.xs,
            ),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(VidyaRadii.sm),
              border: Border.all(color: fg.withValues(alpha: 0.35)),
            ),
            child: Text(
              statusText,
              style: theme.textTheme.labelMedium?.copyWith(color: fg),
            ),
          ),
        ],
      ),
    );
  }
}

class _MetaTag extends StatelessWidget {
  const _MetaTag({required this.text, this.highlightColor});

  final String text;
  final Color? highlightColor;

  @override
  Widget build(BuildContext context) {
    final fg = highlightColor ?? VidyaColors.textSecondary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: fg.withValues(alpha: 0.3)),
      ),
      child: Text(
        text,
        style: Theme.of(context).textTheme.labelSmall?.copyWith(color: fg),
      ),
    );
  }
}
