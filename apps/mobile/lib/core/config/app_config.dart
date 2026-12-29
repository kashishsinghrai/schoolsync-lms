// Build-time API configuration and strict release-mode HTTPS validation.

import 'package:flutter/foundation.dart';

/// Runtime environment configuration supplied via `--dart-define`.
class AppConfig {
  /// Creates an application config with validated base API URL.
  const AppConfig({
    required this.apiBaseUrl,
    required this.appEnv,
  });

  /// Normalized API base URL without a trailing slash (e.g. `https://api.example.com`).
  final String apiBaseUrl;

  /// Environment label (`development`, `staging`, `production`).
  final String appEnv;

  static const _rawBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:4000',
  );

  static const _rawEnv = String.fromEnvironment(
    'APP_ENV',
    defaultValue: 'development',
  );

  static const Set<String> _debugLoopbackHosts = {
    'localhost',
    '127.0.0.1',
    '10.0.2.2',
  };

  /// Loads and validates configuration from `--dart-define` flags.
  factory AppConfig.fromEnvironment() {
    final normalizedUrl = validateApiBaseUrl(
      _rawBaseUrl,
      isReleaseMode: kReleaseMode,
    );
    return AppConfig(
      apiBaseUrl: normalizedUrl,
      appEnv: _rawEnv.trim().toLowerCase(),
    );
  }

  /// Validates that release builds enforce HTTPS and debug cleartext stays local-only.
  ///
  /// Refusing plain HTTP on remote hosts prevents credential, refresh-token, and
  /// student data interception across shared school or carrier networks.
  static String validateApiBaseUrl(
    String rawUrl, {
    required bool isReleaseMode,
  }) {
    final trimmed = rawUrl.trim();
    if (trimmed.isEmpty) {
      throw StateError('API_BASE_URL must not be empty.');
    }

    final uri = Uri.tryParse(trimmed);
    if (uri == null || !uri.hasScheme || uri.host.isEmpty) {
      throw StateError('API_BASE_URL must be a valid URL with scheme and host.');
    }

    final scheme = uri.scheme.toLowerCase();
    if (scheme != 'https' && scheme != 'http') {
      throw StateError('API_BASE_URL scheme must be https or http.');
    }

    if (isReleaseMode && scheme != 'https') {
      throw StateError('Release builds require an https:// API_BASE_URL.');
    }

    if (scheme == 'http' && !_debugLoopbackHosts.contains(uri.host.toLowerCase())) {
      throw StateError(
        'Plain HTTP API_BASE_URL is restricted to localhost or 10.0.2.2 in non-release builds.',
      );
    }

    return trimmed.replaceFirst(RegExp(r'/+$'), '');
  }
}
