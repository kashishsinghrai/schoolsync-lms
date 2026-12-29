// Full-screen Stitch-aligned Mark Attendance workflow with NOT_MARKED separation, Card Scan, Retry, and Conflict Diff UI.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/mark_attendance_controller.dart';
import '../domain/teacher_models.dart';
import 'card_scan_sheet.dart';
import 'correct_attendance_dialog.dart';

/// Focus-mode section attendance screen pushed outside bottom tabs so edits are never lost accidentally.
class MarkAttendanceScreen extends ConsumerStatefulWidget {
  const MarkAttendanceScreen({
    super.key,
    required this.sectionId,
    this.scannerBuilder,
  });

  final String sectionId;
  final CardScannerPreviewBuilder? scannerBuilder;

  @override
  ConsumerState<MarkAttendanceScreen> createState() => _MarkAttendanceScreenState();
}

class _MarkAttendanceScreenState extends ConsumerState<MarkAttendanceScreen> {
  final _searchCtrl = TextEditingController();
  String _searchQuery = '';

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  String _formatIsoDate(String iso) {
    final parsed = DateTime.tryParse(iso);
    if (parsed == null) {
      return iso;
    }
    return DateFormat('d MMM yyyy').format(parsed);
  }

  Future<bool> _confirmDiscardIfNeeded(MarkAttendanceState state) async {
    if (state.draftStatuses.isEmpty) {
      return true;
    }
    final discard = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Discard unsaved marks?'),
        content: const Text(
          'You have unmarked draft changes on this screen. Leaving now will discard them.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Keep Editing'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: FilledButton.styleFrom(backgroundColor: VidyaColors.error),
            child: const Text('Discard'),
          ),
        ],
      ),
    );
    return discard == true;
  }

  Future<void> _pickDate(MarkAttendanceState state) async {
    final sheet = state.sheet;
    if (sheet == null) {
      return;
    }
    final canProceed = await _confirmDiscardIfNeeded(state);
    if (!canProceed || !mounted) {
      return;
    }

    final initialDate = DateTime.tryParse(sheet.attendanceDate) ?? DateTime.now();
    // Cap date selection at server's school-local today to enforce no-future-attendance rules early.
    final lastDate =
        DateTime.tryParse(state.schoolTodayIso ?? sheet.attendanceDate) ?? initialDate;

    final picked = await showDatePicker(
      context: context,
      initialDate: initialDate.isAfter(lastDate) ? lastDate : initialDate,
      firstDate: DateTime(2020),
      lastDate: lastDate,
    );
    if (picked == null || !mounted) {
      return;
    }
    final iso = DateFormat('yyyy-MM-dd').format(picked);
    if (iso == sheet.attendanceDate) {
      return;
    }
    await ref
        .read(markAttendanceControllerProvider(widget.sectionId).notifier)
        .changeDate(iso);
  }

  Future<void> _openCardScan() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: VidyaColors.surface,
      builder: (_) => CardScanSheet(
        sectionId: widget.sectionId,
        scannerBuilder: widget.scannerBuilder,
      ),
    );
  }

  Future<void> _openCorrectDialog(
    AttendanceEntry entry, {
    AttendanceStatus? initialTargetStatus,
    int? versionOverride,
    String? recordIdOverride,
  }) async {
    final recordId = recordIdOverride ?? entry.recordId;
    if (recordId == null) {
      return;
    }
    final controller =
        ref.read(markAttendanceControllerProvider(widget.sectionId).notifier);
    await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => CorrectAttendanceDialog(
        studentName: entry.fullName,
        currentStatus: entry.status,
        initialTargetStatus: initialTargetStatus,
        initialRemarks: entry.remarks,
        onSubmit: ({required status, remarks, required correctionReason}) =>
            controller.correctRecord(
          recordId: recordId,
          status: status,
          remarks: remarks,
          correctionReason: correctionReason,
          expectedVersion: versionOverride ?? entry.version,
        ),
      ),
    );
  }

  Future<void> _openConflictCorrectionDialog(AttendanceConflictItem conflict) async {
    final sheet = ref.read(markAttendanceControllerProvider(widget.sectionId)).sheet;
    final entry = sheet?.entries.where((e) => e.studentId == conflict.studentId).firstOrNull;
    final studentName = entry?.fullName ?? 'Student';
    final controller =
        ref.read(markAttendanceControllerProvider(widget.sectionId).notifier);

    await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => CorrectAttendanceDialog(
        studentName: studentName,
        currentStatus: conflict.existingStatus,
        initialTargetStatus: conflict.requestedStatus,
        onSubmit: ({required status, remarks, required correctionReason}) =>
            controller.correctRecord(
          recordId: conflict.existingRecordId,
          status: status,
          remarks: remarks,
          correctionReason: correctionReason,
          expectedVersion: conflict.existingVersion,
        ),
      ),
    );
  }

  List<AttendanceEntry> _filterEntries(List<AttendanceEntry> entries) {
    final q = _searchQuery.trim().toLowerCase();
    if (q.isEmpty) {
      return entries;
    }
    return entries.where((entry) {
      final nameMatch = entry.fullName.toLowerCase().contains(q);
      final admMatch = entry.admissionNumber.toLowerCase().contains(q);
      final rollMatch = entry.rollNumber != null && '${entry.rollNumber}'.contains(q);
      return nameMatch || admMatch || rollMatch;
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(markAttendanceControllerProvider(widget.sectionId));
    final controller =
        ref.read(markAttendanceControllerProvider(widget.sectionId).notifier);
    final sheet = state.sheet;
    final theme = Theme.of(context);
    final summary = state.effectiveSummary;

    return PopScope(
      canPop: state.draftStatuses.isEmpty,
      onPopInvokedWithResult: (didPop, _) async {
        if (didPop) {
          return;
        }
        final navigator = Navigator.of(context);
        final allow = await _confirmDiscardIfNeeded(state);
        if (allow && mounted) {
          navigator.pop();
        }
      },
      child: Scaffold(
        appBar: AppBar(
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('Mark Attendance'),
              if (sheet != null)
                Text(
                  '${sheet.displayTitle} · ${sheet.total} Students',
                  style: theme.textTheme.labelSmall,
                ),
            ],
          ),
          actions: [
            if (sheet != null && !state.isReadOnly)
              Padding(
                padding: const EdgeInsets.only(right: VidyaSpacing.sm),
                child: TextButton.icon(
                  onPressed: _openCardScan,
                  icon: const Icon(Icons.qr_code_scanner, size: 18),
                  label: const Text('Scan Card'),
                ),
              ),
          ],
        ),
        body: Builder(
          builder: (context) {
            if (state.isLoading && sheet == null) {
              return const Center(child: CircularProgressIndicator());
            }
            if (sheet == null) {
              return Padding(
                padding: const EdgeInsets.all(VidyaSpacing.lg),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: 'Could not open section attendance',
                      message: state.bannerMessage ?? 'Try reloading this section.',
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    OutlinedButton(
                      onPressed: () => controller.loadAttendance(),
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              );
            }

            final filteredEntries = _filterEntries(sheet.entries);
            final unmarkedCount = state.unmarkedAfterDraftCount;

            return RefreshIndicator(
              onRefresh: () => controller.loadAttendance(
                dateIso: sheet.attendanceDate,
                preserveDraft: true,
              ),
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.all(VidyaSpacing.md),
                children: [
                  _DateAndSessionHeader(
                    formattedDate: _formatIsoDate(sheet.attendanceDate),
                    sessionStatus: sheet.sessionStatus,
                    pastTeacherCutoff: sheet.pastTeacherCutoff,
                    onPickDate: () => _pickDate(state),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  if (state.isReadOnly) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.info,
                      title: sheet.sessionStatus == AttendanceSessionStatus.locked
                          ? 'Session Locked'
                          : 'Edit Window Closed',
                      message: sheet.sessionStatus == AttendanceSessionStatus.locked
                          ? 'This session is locked by a school administrator and is view-only.'
                          : 'The teacher edit deadline for this date has passed. Ask a school administrator for edits.',
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.bannerMessage != null) ...[
                    VidyaAlertBanner(
                      variant: state.bannerVariant ?? VidyaAlertVariant.info,
                      title: state.bannerVariant == VidyaAlertVariant.success
                          ? 'Saved'
                          : state.bannerVariant == VidyaAlertVariant.warning
                              ? 'Attention'
                              : 'Update notice',
                      message: state.bannerMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (state.pendingConflicts.isNotEmpty) ...[
                    _ConflictDiffCard(
                      conflicts: state.pendingConflicts,
                      entries: sheet.entries,
                      isReadOnly: state.isReadOnly,
                      onKeepServer: controller.resolveConflictKeepServer,
                      onKeepAllServer: controller.resolveAllConflictsKeepServer,
                      onCorrect: _openConflictCorrectionDialog,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  _SummaryChipBar(summary: summary),
                  const SizedBox(height: VidyaSpacing.md),
                  TextField(
                    controller: _searchCtrl,
                    onChanged: (val) => setState(() => _searchQuery = val),
                    decoration: InputDecoration(
                      prefixIcon: const Icon(Icons.search),
                      hintText: 'Filter by student name, roll, or admission no.',
                      suffixIcon: _searchQuery.isNotEmpty
                          ? IconButton(
                              onPressed: () {
                                _searchCtrl.clear();
                                setState(() => _searchQuery = '');
                              },
                              icon: const Icon(Icons.clear),
                            )
                          : null,
                    ),
                  ),
                  if (!state.isReadOnly && unmarkedCount > 0) ...[
                    const SizedBox(height: VidyaSpacing.sm),
                    Align(
                      alignment: Alignment.centerRight,
                      child: OutlinedButton.icon(
                        onPressed: controller.markRemainingPresent,
                        icon: const Icon(Icons.done_all, size: 18),
                        label: Text('Mark Remaining $unmarkedCount Present'),
                      ),
                    ),
                  ],
                  const SizedBox(height: VidyaSpacing.md),
                  if (sheet.entries.isEmpty)
                    const VidyaCard(
                      child: Text('No students are enrolled in this section on this date.'),
                    )
                  else if (filteredEntries.isEmpty)
                    const VidyaCard(
                      child: Text('No matching students in this section.'),
                    )
                  else
                    for (final entry in filteredEntries) ...[
                      _StudentAttendanceRowCard(
                        entry: entry,
                        draftStatus: state.draftStatuses[entry.studentId],
                        isReadOnly: state.isReadOnly,
                        onDraftChanged: (status) =>
                            controller.setDraftStatus(entry.studentId, status),
                        onEditPressed: () => _openCorrectDialog(entry),
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                    ],
                  const SizedBox(height: VidyaSpacing.lg),
                ],
              ),
            );
          },
        ),
        bottomNavigationBar: sheet == null || state.isReadOnly
            ? null
            : _BottomSubmitBar(
                draftCount: state.draftStatuses.length,
                unmarkedCount: state.unmarkedAfterDraftCount,
                totalStudents: sheet.entries.length,
                isSubmitting: state.isSubmitting,
                canRetrySameRequest: state.canRetrySameRequest,
                onSaveDraft: () => controller.saveRoster(submit: false),
                onSubmitClass: () => controller.saveRoster(submit: true),
                onRetry: () => controller.saveRoster(
                  submit: state.pendingSubmitFlag ?? false,
                ),
              ),
      ),
    );
  }
}

class _DateAndSessionHeader extends StatelessWidget {
  const _DateAndSessionHeader({
    required this.formattedDate,
    required this.sessionStatus,
    required this.pastTeacherCutoff,
    required this.onPickDate,
  });

  final String formattedDate;
  final AttendanceSessionStatus sessionStatus;
  final bool pastTeacherCutoff;
  final VoidCallback onPickDate;

  @override
  Widget build(BuildContext context) {
    final (Color badgeColor, String badgeLabel) = switch (sessionStatus) {
      AttendanceSessionStatus.locked => (VidyaColors.error, 'Locked'),
      AttendanceSessionStatus.submitted => (VidyaColors.success, 'Submitted'),
      AttendanceSessionStatus.open =>
        pastTeacherCutoff ? (VidyaColors.warning, 'Closed') : (VidyaColors.primary, 'Open'),
    };

    return Row(
      children: [
        Expanded(
          child: OutlinedButton.icon(
            onPressed: onPickDate,
            icon: const Icon(Icons.calendar_today_outlined, size: 18),
            label: Text(
              formattedDate,
              style: VidyaTypography.tabular(Theme.of(context).textTheme.labelLarge!),
            ),
          ),
        ),
        const SizedBox(width: VidyaSpacing.sm),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: VidyaColors.surface,
            borderRadius: BorderRadius.circular(VidyaRadii.pill),
            border: Border.all(color: badgeColor.withValues(alpha: 0.5)),
          ),
          child: Text(
            badgeLabel,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(color: badgeColor),
          ),
        ),
      ],
    );
  }
}

class _SummaryChipBar extends StatelessWidget {
  const _SummaryChipBar({required this.summary});

  final AttendanceSummaryCounts summary;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: VidyaSpacing.sm,
      runSpacing: VidyaSpacing.sm,
      children: [
        _CountPill(label: 'Present', count: summary.presentCount, color: VidyaColors.success),
        _CountPill(label: 'Absent', count: summary.absentCount, color: VidyaColors.error),
        _CountPill(label: 'Late', count: summary.lateCount, color: VidyaColors.warning),
        _CountPill(label: 'Half Day', count: summary.halfDayCount, color: VidyaColors.warning),
        _CountPill(label: 'Excused', count: summary.excusedCount, color: VidyaColors.primary),
        // Always keep Not Marked distinct from Absent.
        _CountPill(
          label: 'Not Marked',
          count: summary.notMarkedCount,
          color: VidyaColors.textSecondary,
        ),
      ],
    );
  }
}

class _CountPill extends StatelessWidget {
  const _CountPill({
    required this.label,
    required this.count,
    required this.color,
  });

  final String label;
  final int count;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.labelSmall?.copyWith(color: VidyaColors.textPrimary);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: VidyaColors.surface,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
        border: Border.all(color: VidyaColors.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 8,
            height: 8,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle),
          ),
          const SizedBox(width: 6),
          Text('$label: ', style: style),
          Text(
            '$count',
            style: style != null ? VidyaTypography.tabular(style.copyWith(fontWeight: FontWeight.w700)) : null,
          ),
        ],
      ),
    );
  }
}

class _ConflictDiffCard extends StatelessWidget {
  const _ConflictDiffCard({
    required this.conflicts,
    required this.entries,
    required this.isReadOnly,
    required this.onKeepServer,
    required this.onKeepAllServer,
    required this.onCorrect,
  });

  final List<AttendanceConflictItem> conflicts;
  final List<AttendanceEntry> entries;
  final bool isReadOnly;
  final ValueChanged<String> onKeepServer;
  final VoidCallback onKeepAllServer;
  final ValueChanged<AttendanceConflictItem> onCorrect;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(VidyaSpacing.md),
      decoration: BoxDecoration(
        color: VidyaColors.warningSoft,
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        border: Border.all(color: VidyaColors.warning.withValues(alpha: 0.6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.sync_problem_outlined, color: VidyaColors.warning),
              const SizedBox(width: VidyaSpacing.sm),
              Expanded(
                child: Text(
                  conflicts.length == 1
                      ? '1 conflicting mark needs review'
                      : '${conflicts.length} conflicting marks need review',
                  style: theme.textTheme.titleMedium,
                ),
              ),
              TextButton(
                onPressed: onKeepAllServer,
                child: const Text('Keep All Server'),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.xs),
          Text(
            'These students already have a different mark on the server. Choose whether to keep the saved mark or submit an audited correction.',
            style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textPrimary),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          for (final c in conflicts) ...[
            Builder(
              builder: (context) {
                final student = entries.where((e) => e.studentId == c.studentId).firstOrNull;
                final label = student != null
                    ? (student.rollNumber != null
                        ? 'Roll ${student.rollNumber} · ${student.fullName}'
                        : student.fullName)
                    : 'Student ${c.studentId}';
                return Container(
                  margin: const EdgeInsets.only(top: VidyaSpacing.xs),
                  padding: const EdgeInsets.all(VidyaSpacing.sm),
                  decoration: BoxDecoration(
                    color: VidyaColors.surface,
                    borderRadius: BorderRadius.circular(VidyaRadii.md),
                    border: Border.all(color: VidyaColors.border),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(label, style: theme.textTheme.labelMedium),
                      const SizedBox(height: 2),
                      Text(
                        'Saved on server: ${c.existingStatus.label}  |  Your choice: ${c.requestedStatus.label}',
                        style: theme.textTheme.bodySmall,
                      ),
                      const SizedBox(height: VidyaSpacing.xs),
                      Wrap(
                        spacing: VidyaSpacing.sm,
                        children: [
                          OutlinedButton(
                            onPressed: () => onKeepServer(c.studentId),
                            child: const Text('Keep Server'),
                          ),
                          if (!isReadOnly)
                            OutlinedButton(
                              onPressed: () => onCorrect(c),
                              child: Text('Correct to ${c.requestedStatus.label}'),
                            ),
                        ],
                      ),
                    ],
                  ),
                );
              },
            ),
          ],
        ],
      ),
    );
  }
}

class _StudentAttendanceRowCard extends StatelessWidget {
  const _StudentAttendanceRowCard({
    required this.entry,
    required this.draftStatus,
    required this.isReadOnly,
    required this.onDraftChanged,
    required this.onEditPressed,
  });

  final AttendanceEntry entry;
  final AttendanceStatus? draftStatus;
  final bool isReadOnly;
  final ValueChanged<AttendanceStatus?> onDraftChanged;
  final VoidCallback onEditPressed;

  Color _statusColor(AttendanceStatus status) => switch (status) {
        AttendanceStatus.present => VidyaColors.success,
        AttendanceStatus.absent => VidyaColors.error,
        AttendanceStatus.late || AttendanceStatus.halfDay => VidyaColors.warning,
        AttendanceStatus.excused => VidyaColors.primary,
      };

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final rollPrefix =
        entry.rollNumber != null ? 'Roll ${entry.rollNumber.toString().padLeft(2, '0')}' : 'No roll';

    return Container(
      padding: const EdgeInsets.all(VidyaSpacing.md),
      decoration: BoxDecoration(
        color: VidyaColors.surface,
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        border: Border.all(
          color: draftStatus != null ? VidyaColors.primary : VidyaColors.border,
          width: draftStatus != null ? 1.5 : 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(entry.fullName, style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      '$rollPrefix · Adm ${entry.admissionNumber}',
                      style: VidyaTypography.tabular(theme.textTheme.bodySmall!),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              if (entry.isMarked && entry.status != null)
                _StatusBadge(
                  label: entry.status!.label,
                  color: _statusColor(entry.status!),
                )
              else if (draftStatus != null)
                _StatusBadge(
                  label: 'Draft: ${draftStatus!.label}',
                  color: VidyaColors.primary,
                )
              else
                const _StatusBadge(
                  label: 'Not marked',
                  color: VidyaColors.textSecondary,
                ),
            ],
          ),
          if (entry.consentState == AttendanceConsentState.consentPending ||
              !entry.attendanceCardGranted ||
              entry.captureMode != null ||
              entry.correctedAt != null) ...[
            const SizedBox(height: VidyaSpacing.xs),
            Wrap(
              spacing: VidyaSpacing.xs,
              runSpacing: VidyaSpacing.xs,
              children: [
                if (entry.captureMode != null)
                  _MetaTag(text: entry.captureMode!.label),
                if (entry.correctedAt != null)
                  const _MetaTag(text: 'Corrected'),
                if (entry.consentState == AttendanceConsentState.consentPending)
                  const _MetaTag(text: 'Consent pending')
                else if (!entry.attendanceCardGranted)
                  const _MetaTag(text: 'No card scan consent'),
              ],
            ),
          ],
          const SizedBox(height: VidyaSpacing.sm),
          if (entry.isMarked) ...[
            if (!isReadOnly)
              Align(
                alignment: Alignment.centerRight,
                child: OutlinedButton.icon(
                  onPressed: onEditPressed,
                  icon: const Icon(Icons.edit_outlined, size: 16),
                  label: const Text('Edit Mark'),
                ),
              ),
          ] else
            Wrap(
              spacing: VidyaSpacing.xs,
              runSpacing: VidyaSpacing.xs,
              children: [
                for (final status in AttendanceStatus.values)
                  _StatusToggleButton(
                    label: status.shortCode,
                    semanticsLabel: '${entry.fullName} ${status.label}',
                    selected: draftStatus == status,
                    accent: _statusColor(status),
                    onTap: isReadOnly
                        ? null
                        : () => onDraftChanged(draftStatus == status ? null : status),
                  ),
              ],
            ),
        ],
      ),
    );
  }
}

class _StatusBadge extends StatelessWidget {
  const _StatusBadge({required this.label, required this.color});

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
        border: Border.all(color: color.withValues(alpha: 0.5)),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelSmall?.copyWith(color: color),
      ),
    );
  }
}

class _MetaTag extends StatelessWidget {
  const _MetaTag({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: VidyaColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(VidyaRadii.sm),
        border: Border.all(color: VidyaColors.border),
      ),
      child: Text(text, style: Theme.of(context).textTheme.labelSmall),
    );
  }
}

class _StatusToggleButton extends StatelessWidget {
  const _StatusToggleButton({
    required this.label,
    required this.semanticsLabel,
    required this.selected,
    required this.accent,
    required this.onTap,
  });

  final String label;
  final String semanticsLabel;
  final bool selected;
  final Color accent;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      label: semanticsLabel,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(VidyaRadii.md),
        child: Container(
          constraints: const BoxConstraints(minWidth: 48, minHeight: 44),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: selected ? accent.withValues(alpha: 0.12) : VidyaColors.surfaceSubtle,
            borderRadius: BorderRadius.circular(VidyaRadii.md),
            border: Border.all(
              color: selected ? accent : VidyaColors.border,
              width: selected ? 1.5 : 1,
            ),
          ),
          child: Text(
            label,
            style: Theme.of(context).textTheme.labelMedium?.copyWith(
                  color: selected ? accent : VidyaColors.textPrimary,
                ),
          ),
        ),
      ),
    );
  }
}

class _BottomSubmitBar extends StatelessWidget {
  const _BottomSubmitBar({
    required this.draftCount,
    required this.unmarkedCount,
    required this.totalStudents,
    required this.isSubmitting,
    required this.canRetrySameRequest,
    required this.onSaveDraft,
    required this.onSubmitClass,
    required this.onRetry,
  });

  final int draftCount;
  final int unmarkedCount;
  final int totalStudents;
  final bool isSubmitting;
  final bool canRetrySameRequest;
  final VoidCallback onSaveDraft;
  final VoidCallback onSubmitClass;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Container(
        padding: const EdgeInsets.fromLTRB(
          VidyaSpacing.md,
          VidyaSpacing.sm,
          VidyaSpacing.md,
          VidyaSpacing.md,
        ),
        decoration: const BoxDecoration(
          color: VidyaColors.surface,
          border: Border(top: BorderSide(color: VidyaColors.border)),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (unmarkedCount > 0 && !canRetrySameRequest)
              Padding(
                padding: const EdgeInsets.only(bottom: VidyaSpacing.xs),
                child: Text(
                  '$unmarkedCount unmarked — mark all students to submit class, or Save Progress.',
                  style: Theme.of(context).textTheme.labelSmall,
                  textAlign: TextAlign.center,
                ),
              ),
            if (canRetrySameRequest)
              FilledButton.icon(
                onPressed: isSubmitting ? null : onRetry,
                icon: const Icon(Icons.refresh),
                label: Text(isSubmitting ? 'Retrying...' : 'Retry Save Safely'),
              )
            else
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: draftCount > 0 && !isSubmitting ? onSaveDraft : null,
                      child: const Text('Save Progress'),
                    ),
                  ),
                  const SizedBox(width: VidyaSpacing.sm),
                  Expanded(
                    child: FilledButton(
                      onPressed: unmarkedCount == 0 && totalStudents > 0 && !isSubmitting
                          ? onSubmitClass
                          : null,
                      child: Text(isSubmitting ? 'Saving...' : 'Submit Class'),
                    ),
                  ),
                ],
              ),
          ],
        ),
      ),
    );
  }
}
