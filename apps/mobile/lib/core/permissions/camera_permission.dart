// Just-in-time camera permission abstraction enabling deterministic scanner tests without hardware.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:permission_handler/permission_handler.dart';

/// Simplified camera access outcomes used by attendance card scanning UI.
enum CameraAccessStatus {
  granted,
  denied,
  permanentlyDenied,
}

/// Abstracts OS camera permission checks and prompts for testability and clean UI recovery.
abstract interface class CameraPermissionService {
  /// Checks current camera authorization without prompting the OS dialog.
  Future<CameraAccessStatus> checkStatus();

  /// Triggers the OS camera permission prompt after user-facing rationale.
  Future<CameraAccessStatus> requestPermission();

  /// Opens OS app settings when permission was permanently denied.
  Future<bool> openAppSettingsPage();
}

/// Production permission service backed by `permission_handler`.
class PermissionHandlerCameraService implements CameraPermissionService {
  const PermissionHandlerCameraService();

  CameraAccessStatus _mapStatus(PermissionStatus status) {
    if (status.isGranted || status.isLimited) {
      return CameraAccessStatus.granted;
    }
    if (status.isPermanentlyDenied || status.isRestricted) {
      return CameraAccessStatus.permanentlyDenied;
    }
    return CameraAccessStatus.denied;
  }

  @override
  Future<CameraAccessStatus> checkStatus() async {
    return _mapStatus(await Permission.camera.status);
  }

  @override
  Future<CameraAccessStatus> requestPermission() async {
    return _mapStatus(await Permission.camera.request());
  }

  @override
  Future<bool> openAppSettingsPage() {
    return openAppSettings();
  }
}

final cameraPermissionProvider = Provider<CameraPermissionService>((ref) {
  return const PermissionHandlerCameraService();
});
