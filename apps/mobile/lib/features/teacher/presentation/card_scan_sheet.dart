// Card-scan sheet combining just-in-time camera QR scanning with manual card code fallback.

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../core/permissions/camera_permission.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/mark_attendance_controller.dart';
import '../domain/teacher_models.dart';
import 'correct_attendance_dialog.dart';

/// Optional custom camera preview builder enabling widget tests without physical camera hardware.
typedef CardScannerPreviewBuilder = Widget Function(
  BuildContext context,
  void Function(String rawCode) onDetected,
);

/// Bottom sheet letting teachers scan student ID cards via camera or manual card code entry.
class CardScanSheet extends ConsumerStatefulWidget {
  const CardScanSheet({
    super.key,
    required this.sectionId,
    this.scannerBuilder,
  });

  final String sectionId;
  final CardScannerPreviewBuilder? scannerBuilder;

  @override
  ConsumerState<CardScanSheet> createState() => _CardScanSheetState();
}

class _CardScanSheetState extends ConsumerState<CardScanSheet> with WidgetsBindingObserver {
  final _manualCardCtrl = TextEditingController();
  final _formKey = GlobalKey<FormState>();

  AttendanceStatus _scanStatus = AttendanceStatus.present;
  CameraAccessStatus? _cameraStatus;
  bool _checkingPermission = true;
  bool _scanningHttpBusy = false;
  CardScanOutcome? _lastOutcome;

  MobileScannerController? _scannerController;
  final Map<String, DateTime> _recentCodeScans = {};

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    Future.microtask(_loadPermissionStatus);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _manualCardCtrl.dispose();
    _disposeScanner();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final controller = _scannerController;
    if (controller == null) {
      return;
    }
    // Pause hardware camera stream immediately when app leaves foreground.
    if (state == AppLifecycleState.inactive || state == AppLifecycleState.paused) {
      unawaited(controller.stop());
    } else if (state == AppLifecycleState.resumed &&
        _cameraStatus == CameraAccessStatus.granted) {
      unawaited(controller.start());
    }
  }

  void _ensureScannerController() {
    if (widget.scannerBuilder != null || _scannerController != null) {
      return;
    }
    // Keep returnImage false so camera frames stay strictly transient and are never saved.
    _scannerController = MobileScannerController(
      returnImage: false,
      detectionSpeed: DetectionSpeed.normal,
    );
  }

  void _disposeScanner() {
    final controller = _scannerController;
    _scannerController = null;
    if (controller != null) {
      unawaited(controller.dispose());
    }
  }

  Future<void> _loadPermissionStatus() async {
    final permission = await ref.read(cameraPermissionProvider).checkStatus();
    if (!mounted) {
      return;
    }
    if (permission == CameraAccessStatus.granted) {
      _ensureScannerController();
    }
    setState(() {
      _cameraStatus = permission;
      _checkingPermission = false;
    });
  }

  Future<void> _requestCameraPermission() async {
    final permission = await ref.read(cameraPermissionProvider).requestPermission();
    if (!mounted) {
      return;
    }
    if (permission == CameraAccessStatus.granted) {
      _ensureScannerController();
    }
    setState(() {
      _cameraStatus = permission;
    });
  }

  Future<void> _submitCardCode(String rawCode, {required bool fromCamera}) async {
    final normalized = rawCode.trim().toUpperCase();
    if (normalized.length < 3 || _scanningHttpBusy) {
      return;
    }

    if (fromCamera) {
      final lastScanned = _recentCodeScans[normalized];
      // Prevent holding a card steadily in front of the lens from flooding /card-scan.
      if (lastScanned != null &&
          DateTime.now().difference(lastScanned) < const Duration(seconds: 2)) {
        return;
      }
      _recentCodeScans[normalized] = DateTime.now();
    }

    setState(() {
      _scanningHttpBusy = true;
    });

    final outcome = await ref
        .read(markAttendanceControllerProvider(widget.sectionId).notifier)
        .scanCard(cardCode: normalized, status: _scanStatus);

    if (!mounted) {
      return;
    }

    if (outcome is CardScanSuccess && !fromCamera) {
      _manualCardCtrl.clear();
    }
    setState(() {
      _scanningHttpBusy = false;
      _lastOutcome = outcome;
    });
  }

  Future<void> _openConflictCorrection(CardScanConflict conflictState) async {
    final controller = ref.read(markAttendanceControllerProvider(widget.sectionId).notifier);
    final updated = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => CorrectAttendanceDialog(
        studentName: conflictState.studentName,
        currentStatus: conflictState.conflict.existingStatus,
        initialTargetStatus: _scanStatus,
        onSubmit: ({required status, remarks, required correctionReason}) =>
            controller.correctRecord(
          recordId: conflictState.conflict.existingRecordId,
          status: status,
          remarks: remarks,
          correctionReason: correctionReason,
          expectedVersion: conflictState.conflict.existingVersion,
        ),
      ),
    );
    if (updated == true && mounted) {
      setState(() {
        _lastOutcome = CardScanSuccess(
          studentName: conflictState.studentName,
          status: _scanStatus,
          idempotentReplay: false,
        );
      });
    }
  }

  Widget _buildScannerArea() {
    if (_checkingPermission) {
      return const SizedBox(
        height: 160,
        child: Center(child: CircularProgressIndicator()),
      );
    }

    if (_cameraStatus != CameraAccessStatus.granted) {
      final permanentlyDenied = _cameraStatus == CameraAccessStatus.permanentlyDenied;
      return VidyaCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Icon(Icons.photo_camera_outlined, color: VidyaColors.primary),
                const SizedBox(width: VidyaSpacing.sm),
                Expanded(
                  child: Text(
                    permanentlyDenied ? 'Camera Permission Disabled' : 'Camera Access Needed',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ],
            ),
            const SizedBox(height: VidyaSpacing.xs),
            Text(
              permanentlyDenied
                  ? 'Enable camera access in device settings to scan cards, or type the student card code below.'
                  : 'Camera access lets you scan student attendance cards. No photos or videos are saved.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: VidyaSpacing.md),
            if (permanentlyDenied)
              OutlinedButton.icon(
                onPressed: () => ref.read(cameraPermissionProvider).openAppSettingsPage(),
                icon: const Icon(Icons.settings_outlined, size: 18),
                label: const Text('Open App Settings'),
              )
            else
              FilledButton.icon(
                onPressed: _requestCameraPermission,
                icon: const Icon(Icons.qr_code_scanner, size: 18),
                label: const Text('Allow Camera for Card Scan'),
              ),
          ],
        ),
      );
    }

    if (widget.scannerBuilder != null) {
      return ClipRRect(
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        child: SizedBox(
          height: 200,
          child: widget.scannerBuilder!(
            context,
            (code) => unawaited(_submitCardCode(code, fromCamera: true)),
          ),
        ),
      );
    }

    final controller = _scannerController;
    if (controller == null) {
      return const SizedBox.shrink();
    }

    return ClipRRect(
      borderRadius: BorderRadius.circular(VidyaRadii.lg),
      child: Container(
        height: 210,
        decoration: BoxDecoration(
          border: Border.all(color: VidyaColors.border),
          borderRadius: BorderRadius.circular(VidyaRadii.lg),
        ),
        child: MobileScanner(
          controller: controller,
          onDetect: (capture) {
            final value = capture.barcodes.firstOrNull?.rawValue;
            if (value != null && value.trim().isNotEmpty) {
              unawaited(_submitCardCode(value, fromCamera: true));
            }
          },
        ),
      ),
    );
  }

  Widget _buildOutcomeBanner(CardScanOutcome outcome) {
    return switch (outcome) {
      CardScanSuccess s => VidyaAlertBanner(
          variant: VidyaAlertVariant.success,
          title: s.idempotentReplay ? 'Already recorded' : 'Card scanned',
          message: '${s.studentName} marked ${s.status.label}.',
        ),
      CardScanConsentBlocked c => VidyaAlertBanner(
          variant: VidyaAlertVariant.warning,
          title: 'Parental consent needed for card scan',
          message: c.message,
        ),
      CardScanConflict c => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            VidyaAlertBanner(
              variant: VidyaAlertVariant.warning,
              title: 'Already marked with a different status',
              message: c.message,
            ),
            const SizedBox(height: VidyaSpacing.sm),
            OutlinedButton(
              onPressed: () => _openConflictCorrection(c),
              child: Text('Correct to ${_scanStatus.label}'),
            ),
          ],
        ),
      CardScanFailure f => VidyaAlertBanner(
          variant: VidyaAlertVariant.error,
          title: 'Card scan failed',
          message: f.message,
        ),
    };
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: VidyaSpacing.lg,
          right: VidyaSpacing.lg,
          top: VidyaSpacing.md,
          bottom: MediaQuery.viewInsetsOf(context).bottom + VidyaSpacing.lg,
        ),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text('Scan Student ID Card', style: theme.textTheme.titleLarge),
                  ),
                  IconButton(
                    onPressed: () => Navigator.of(context).pop(),
                    tooltip: 'Close scanner',
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const SizedBox(height: VidyaSpacing.sm),
              VidyaSegmentedSelector<AttendanceStatus>(
                selected: _scanStatus,
                onChanged: (next) => setState(() => _scanStatus = next),
                options: const [
                  VidyaSegmentOption(value: AttendanceStatus.present, label: 'Scan Present'),
                  VidyaSegmentOption(value: AttendanceStatus.late, label: 'Scan Late'),
                ],
              ),
              const SizedBox(height: VidyaSpacing.md),
              _buildScannerArea(),
              const SizedBox(height: VidyaSpacing.md),
              if (_lastOutcome != null) ...[
                _buildOutcomeBanner(_lastOutcome!),
                const SizedBox(height: VidyaSpacing.md),
              ],
              Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    TextFormField(
                      controller: _manualCardCtrl,
                      textCapitalization: TextCapitalization.characters,
                      autocorrect: false,
                      enableSuggestions: false,
                      textInputAction: TextInputAction.done,
                      validator: (val) => (val == null || val.trim().length < 3)
                          ? 'Enter at least 3 characters of the card code.'
                          : null,
                      onFieldSubmitted: (_) {
                        if (_formKey.currentState?.validate() ?? false) {
                          unawaited(_submitCardCode(_manualCardCtrl.text, fromCamera: false));
                        }
                      },
                      decoration: const InputDecoration(
                        labelText: 'Manual card code fallback',
                        hintText: 'Type code printed on ID card',
                      ),
                    ),
                    const SizedBox(height: VidyaSpacing.sm),
                    FilledButton(
                      onPressed: _scanningHttpBusy
                          ? null
                          : () {
                              if (_formKey.currentState?.validate() ?? false) {
                                unawaited(_submitCardCode(_manualCardCtrl.text, fromCamera: false));
                              }
                            },
                      child: Text(
                        _scanningHttpBusy
                            ? 'Recording...'
                            : 'Mark ${_scanStatus.label} by Card Code',
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
