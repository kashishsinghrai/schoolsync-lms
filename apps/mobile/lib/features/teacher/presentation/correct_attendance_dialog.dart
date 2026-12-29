// Audited pre-cutoff attendance correction dialog enforcing mandatory correction_reason.

import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../domain/teacher_models.dart';

/// Callback submitting an audited single-record update (`PATCH /attendance/records/{id}`).
typedef SubmitCorrectionCallback = Future<String?> Function({
  required AttendanceStatus status,
  String? remarks,
  required String correctionReason,
});

/// Modal dialog capturing status, optional remark, and mandatory reason (>= 3 chars) for edits.
class CorrectAttendanceDialog extends StatefulWidget {
  const CorrectAttendanceDialog({
    super.key,
    required this.studentName,
    required this.currentStatus,
    this.initialTargetStatus,
    this.initialRemarks,
    required this.onSubmit,
  });

  final String studentName;
  final AttendanceStatus? currentStatus;
  final AttendanceStatus? initialTargetStatus;
  final String? initialRemarks;
  final SubmitCorrectionCallback onSubmit;

  @override
  State<CorrectAttendanceDialog> createState() => _CorrectAttendanceDialogState();
}

class _CorrectAttendanceDialogState extends State<CorrectAttendanceDialog> {
  final _formKey = GlobalKey<FormState>();
  final _reasonCtrl = TextEditingController();
  late final TextEditingController _remarksCtrl;
  late AttendanceStatus _selectedStatus;
  bool _submitting = false;
  String? _serverError;

  @override
  void initState() {
    super.initState();
    _selectedStatus = widget.initialTargetStatus ?? widget.currentStatus ?? AttendanceStatus.present;
    _remarksCtrl = TextEditingController(text: widget.initialRemarks ?? '');
  }

  @override
  void dispose() {
    _reasonCtrl.dispose();
    _remarksCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting || !(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    setState(() {
      _submitting = true;
      _serverError = null;
    });

    final errorMessage = await widget.onSubmit(
      status: _selectedStatus,
      remarks: _remarksCtrl.text.trim().isEmpty ? null : _remarksCtrl.text.trim(),
      correctionReason: _reasonCtrl.text.trim(),
    );

    if (!mounted) {
      return;
    }
    if (errorMessage == null) {
      Navigator.of(context).pop(true);
      return;
    }
    setState(() {
      _submitting = false;
      _serverError = errorMessage;
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return AlertDialog(
      title: Text('Correct Mark · ${widget.studentName}'),
      content: SingleChildScrollView(
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (widget.currentStatus != null) ...[
                Text(
                  'Current saved status: ${widget.currentStatus!.label}',
                  style: theme.textTheme.bodySmall,
                ),
                const SizedBox(height: VidyaSpacing.sm),
              ],
              if (_serverError != null) ...[
                VidyaAlertBanner(
                  variant: VidyaAlertVariant.error,
                  title: 'Could not save correction',
                  message: _serverError!,
                ),
                const SizedBox(height: VidyaSpacing.md),
              ],
              Text('New status', style: theme.textTheme.labelMedium),
              const SizedBox(height: VidyaSpacing.sm),
              Wrap(
                spacing: VidyaSpacing.sm,
                runSpacing: VidyaSpacing.sm,
                children: [
                  for (final status in AttendanceStatus.values)
                    ChoiceChip(
                      label: Text(status.label),
                      selected: _selectedStatus == status,
                      onSelected: _submitting
                          ? null
                          : (_) => setState(() => _selectedStatus = status),
                    ),
                ],
              ),
              const SizedBox(height: VidyaSpacing.md),
              TextFormField(
                controller: _reasonCtrl,
                maxLines: 2,
                maxLength: 500,
                validator: (val) {
                  final trimmed = (val ?? '').trim();
                  if (trimmed.length < 3) {
                    return 'Enter a reason of at least 3 characters for the audit log.';
                  }
                  return null;
                },
                decoration: const InputDecoration(
                  labelText: 'Correction reason',
                  hintText: 'e.g. Student arrived with gate pass',
                ),
              ),
              const SizedBox(height: VidyaSpacing.sm),
              TextFormField(
                controller: _remarksCtrl,
                maxLength: 255,
                decoration: const InputDecoration(
                  labelText: 'Remarks (optional)',
                ),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Saving...' : 'Save Correction'),
        ),
      ],
    );
  }
}
