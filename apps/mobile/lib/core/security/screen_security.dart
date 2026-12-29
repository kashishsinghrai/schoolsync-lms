// Scoped Android FLAG_SECURE wrapper for screens displaying or accepting one-time codes.

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Manages screenshot and screen-recording protection on Android windows.
abstract class ScreenSecurityController {
  /// Acquires one active secure-window lease; restores normal screenshots only at zero leases.
  Future<void> acquire();

  /// Releases one secure-window lease cleanly.
  Future<void> release();
}

/// Platform MethodChannel implementation wired to Android `MainActivity`.
class PlatformScreenSecurityController implements ScreenSecurityController {
  PlatformScreenSecurityController({MethodChannel? channel})
      : _channel = channel ?? const MethodChannel('com.schoolsync.mobile/screen_security');

  final MethodChannel _channel;
  int _activeLeases = 0;

  @override
  Future<void> acquire() async {
    _activeLeases += 1;
    if (_activeLeases == 1) {
      await _apply(true);
    }
  }

  @override
  Future<void> release() async {
    if (_activeLeases > 0) {
      _activeLeases -= 1;
    }
    if (_activeLeases == 0) {
      await _apply(false);
    }
  }

  Future<void> _apply(bool enable) async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return;
    }
    try {
      await _channel.invokeMethod<void>('setSecure', {'secure': enable});
    } on MissingPluginException {
      // Ignore gracefully in environments without the Android host channel (e.g. widget tests).
    }
  }
}

/// No-op implementation useful inside isolated tests or non-Android previews.
class NoopScreenSecurityController implements ScreenSecurityController {
  int acquireCount = 0;
  int releaseCount = 0;

  @override
  Future<void> acquire() async {
    acquireCount += 1;
  }

  @override
  Future<void> release() async {
    releaseCount += 1;
  }
}

final screenSecurityProvider = Provider<ScreenSecurityController>((ref) {
  return PlatformScreenSecurityController();
});

/// Wraps a subtree so FLAG_SECURE stays active strictly while this sensitive screen is mounted.
class SensitiveScreenGuard extends ConsumerStatefulWidget {
  const SensitiveScreenGuard({
    super.key,
    required this.child,
  });

  final Widget child;

  @override
  ConsumerState<SensitiveScreenGuard> createState() => _SensitiveScreenGuardState();
}

class _SensitiveScreenGuardState extends ConsumerState<SensitiveScreenGuard> {
  late final ScreenSecurityController _controller;

  @override
  void initState() {
    super.initState();
    _controller = ref.read(screenSecurityProvider);
    _controller.acquire();
  }

  @override
  void dispose() {
    _controller.release();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
