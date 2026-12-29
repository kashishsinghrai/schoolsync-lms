// Encrypted OS storage for long-lived refresh tokens and memory-only store for short-lived access JWTs.

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Abstraction over OS-backed key-value encryption so storage stays testable without native plugins.
abstract interface class SecureKeyValueStorage {
  /// Reads a stored string value or returns null when absent.
  Future<String?> read(String key);

  /// Persists a string value encrypted at rest.
  Future<void> write(String key, String value);

  /// Removes a single key cleanly.
  Future<void> delete(String key);
}

/// Production OS keystore wrapper (`EncryptedSharedPreferences` on Android, Keychain on iOS).
class FlutterSecureKeyValueStorage implements SecureKeyValueStorage {
  /// Builds secure storage configured to exclude tokens from device backups where supported.
  FlutterSecureKeyValueStorage()
      : _storage = const FlutterSecureStorage(
          aOptions: AndroidOptions(
            encryptedSharedPreferences: true,
            resetOnError: true,
          ),
          iOptions: IOSOptions(
            accessibility: KeychainAccessibility.first_unlock_this_device,
          ),
        );

  final FlutterSecureStorage _storage;

  @override
  Future<String?> read(String key) => _storage.read(key: key);

  @override
  Future<void> write(String key, String value) => _storage.write(key: key, value: value);

  @override
  Future<void> delete(String key) => _storage.delete(key: key);
}

/// Simple memory implementation used strictly inside automated tests.
class InMemorySecureStorage implements SecureKeyValueStorage {
  final Map<String, String> _entries = <String, String>{};

  @override
  Future<String?> read(String key) async => _entries[key];

  @override
  Future<void> write(String key, String value) async {
    _entries[key] = value;
  }

  @override
  Future<void> delete(String key) async {
    _entries.remove(key);
  }
}

/// Holds short-lived access JWT strictly in memory and delegates refresh token persistence to OS storage.
class TokenStore {
  /// Creates a token store with an optional clock override for deterministic unit tests.
  TokenStore(
    this._secureStorage, {
    DateTime Function()? clock,
  }) : _clock = clock ?? DateTime.now;

  static const _refreshTokenKey = 'schoolsync_mobile_refresh_token';

  final SecureKeyValueStorage _secureStorage;
  final DateTime Function() _clock;

  String? _accessToken;
  DateTime? _accessExpiresAt;

  /// Current short-lived Bearer JWT kept strictly in memory.
  String? get accessToken => _accessToken;

  /// Returns true when memory has no access token or expiry falls within [threshold].
  bool isAccessTokenExpiringSoon([
    Duration threshold = const Duration(seconds: 60),
  ]) {
    final token = _accessToken;
    final expiresAt = _accessExpiresAt;
    if (token == null || token.isEmpty || expiresAt == null) {
      return true;
    }
    return !_clock().toUtc().add(threshold).isBefore(expiresAt);
  }

  /// Stores access token in memory and persists rotated refresh token into encrypted storage.
  Future<void> saveSession({
    required String accessToken,
    required int expiresInSeconds,
    String? refreshToken,
  }) async {
    _accessToken = accessToken;
    _accessExpiresAt = _clock().toUtc().add(Duration(seconds: expiresInSeconds));
    if (refreshToken != null && refreshToken.isNotEmpty) {
      await _secureStorage.write(_refreshTokenKey, refreshToken);
    }
  }

  /// Reads the persisted refresh token from OS secure storage.
  Future<String?> readRefreshToken() async {
    final value = await _secureStorage.read(_refreshTokenKey);
    if (value == null || value.trim().isEmpty) {
      return null;
    }
    return value.trim();
  }

  /// Clears in-memory access credentials while preserving the persisted refresh token.
  void clearAccessTokenOnly() {
    _accessToken = null;
    _accessExpiresAt = null;
  }

  /// Wipes both memory access token and persisted refresh token cleanly.
  Future<void> clearAll() async {
    clearAccessTokenOnly();
    await _secureStorage.delete(_refreshTokenKey);
  }
}
