// Unit tests for release HTTPS config guard, error formatting, and memory-vs-secure TokenStore boundaries.

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';

void main() {
  group('AppConfig.validateApiBaseUrl', () {
    test('allows https in both debug and release modes', () {
      expect(
        AppConfig.validateApiBaseUrl('https://api.vidyasetu.example/', isReleaseMode: true),
        'https://api.vidyasetu.example',
      );
      expect(
        AppConfig.validateApiBaseUrl('https://api.vidyasetu.example/v1/', isReleaseMode: false),
        'https://api.vidyasetu.example/v1',
      );
    });

    test('allows loopback HTTP only in non-release mode', () {
      expect(
        AppConfig.validateApiBaseUrl('http://10.0.2.2:4000/', isReleaseMode: false),
        'http://10.0.2.2:4000',
      );
      expect(
        AppConfig.validateApiBaseUrl('http://localhost:4000', isReleaseMode: false),
        'http://localhost:4000',
      );
      expect(
        () => AppConfig.validateApiBaseUrl('http://10.0.2.2:4000', isReleaseMode: true),
        throwsStateError,
      );
    });

    test('rejects cleartext HTTP to non-loopback hosts even in debug builds', () {
      expect(
        () => AppConfig.validateApiBaseUrl('http://staging.schoolsync.example', isReleaseMode: false),
        throwsStateError,
      );
    });
  });

  group('TokenStore', () {
    test('keeps access token strictly in memory while persisting only refresh token', () async {
      final storage = InMemorySecureStorage();
      var now = DateTime.utc(2026, 12, 29, 10, 0, 0);
      final store = TokenStore(storage, clock: () => now);

      await store.saveSession(
        accessToken: 'jwt_access_secret_value',
        expiresInSeconds: 900,
        refreshToken: 'opaque_refresh_secret_value',
      );

      expect(store.accessToken, 'jwt_access_secret_value');
      expect(await store.readRefreshToken(), 'opaque_refresh_secret_value');
      expect(await storage.read('schoolsync_mobile_refresh_token'), 'opaque_refresh_secret_value');
      expect(await storage.read('access_token'), isNull);

      expect(store.isAccessTokenExpiringSoon(), isFalse);
      now = now.add(const Duration(seconds: 850));
      expect(store.isAccessTokenExpiringSoon(), isTrue);

      await store.clearAll();
      expect(store.accessToken, isNull);
      expect(await store.readRefreshToken(), isNull);
    });
  });

  group('ApiError parsing and formatting', () {
    test('extracts Retry-After countdown for RATE_LIMITED responses', () {
      final err = ApiError.fromDioException(
        DioException(
          requestOptions: RequestOptions(path: '/api/v1/auth/login'),
          response: Response<dynamic>(
            requestOptions: RequestOptions(path: '/api/v1/auth/login'),
            statusCode: 429,
            headers: Headers.fromMap({
              'retry-after': ['42'],
              'x-request-id': ['req-123'],
            }),
            data: {
              'success': false,
              'error': {
                'code': 'RATE_LIMITED',
                'message': 'Too many attempts.',
                'details': null,
              },
              'request_id': 'req-123',
            },
          ),
        ),
      );

      expect(err.code, 'RATE_LIMITED');
      expect(err.retryAfterSeconds, 42);
      expect(formatFriendlyApiError(err), contains('42 seconds'));
    });
  });
}
