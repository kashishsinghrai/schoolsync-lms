// Unit tests proving single-flight refresh locking, 409 grace recovery, reuse wipes, and safe logging.

import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_client.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';

typedef _AdapterResponder = Future<ResponseBody> Function(
  RequestOptions options,
  int callIndex,
);

class _MockHttpClientAdapter implements HttpClientAdapter {
  _MockHttpClientAdapter(this._responder);

  final _AdapterResponder _responder;
  int _calls = 0;
  final List<RequestOptions> recordedRequests = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    _calls += 1;
    recordedRequests.add(options);
    return _responder(options, _calls);
  }

  @override
  void close({bool force = false}) {}
}

ResponseBody _jsonResponse(
  int statusCode,
  Map<String, dynamic> body, {
  Map<String, List<String>>? headers,
}) {
  return ResponseBody.fromString(
    jsonEncode(body),
    statusCode,
    headers: {
      Headers.contentTypeHeader: [Headers.jsonContentType],
      ...?headers,
    },
  );
}

Map<String, dynamic> _sessionJson({
  required String accessToken,
  required String refreshToken,
  String role = 'TEACHER',
}) {
  return {
    'access_token': accessToken,
    'token_type': 'bearer',
    'expires_in': 900,
    'refresh_token': refreshToken,
    'user': {
      'id': '00000000-0000-0000-0000-000000000001',
      'school_id': '00000000-0000-0000-0000-000000000002',
      'role': role,
      'full_name': 'Ananya Deshmukh',
      'email': 'ananya@sunrise.edu',
      'phone': null,
      'username': null,
      'must_change_password': false,
    },
    'school': {
      'id': '00000000-0000-0000-0000-000000000002',
      'name': 'Sunrise Public School',
      'code': 'SUNRISE',
      'status': 'APPROVED',
    },
  };
}

void main() {
  const testConfig = AppConfig(
    apiBaseUrl: 'https://api.schoolsync.example',
    appEnv: 'test',
  );

  test('shares a single /refresh POST across 5 concurrent 401 requests with mobile headers', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'stale_access_token',
      expiresInSeconds: 900,
      refreshToken: 'initial_refresh_token_001',
    );

    var refreshCount = 0;
    final adapter = _MockHttpClientAdapter((options, _) async {
      if (options.path == '/api/v1/auth/refresh') {
        refreshCount += 1;
        expect(options.headers['X-Client-Platform'], 'mobile');
        expect(options.headers['Origin'], isNull);
        expect(options.headers['Cookie'], isNull);
        expect(options.data, {'refresh_token': 'initial_refresh_token_001'});
        await Future<void>.delayed(const Duration(milliseconds: 25));
        return _jsonResponse(
          200,
          _sessionJson(
            accessToken: 'fresh_access_token_002',
            refreshToken: 'rotated_refresh_token_002',
          ),
        );
      }

      final authHeader = options.headers['Authorization'] as String?;
      if (authHeader != 'Bearer fresh_access_token_002') {
        return _jsonResponse(401, {
          'success': false,
          'error': {'code': 'TOKEN_EXPIRED', 'message': 'Expired', 'details': null},
        });
      }

      return _jsonResponse(200, {'ok': true});
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
      graceRetryDelay: const Duration(milliseconds: 5),
    );

    final responses = await Future.wait(
      List.generate(
        5,
        (_) => bundle.dio.get<Map<String, dynamic>>(
          '/api/v1/teacher/sections',
          options: Options(extra: const {'requiresAuth': true}),
        ),
      ),
    );

    expect(refreshCount, 1);
    for (final res in responses) {
      expect(res.data, {'ok': true});
    }
    expect(tokenStore.accessToken, 'fresh_access_token_002');
    expect(await tokenStore.readRefreshToken(), 'rotated_refresh_token_002');
  });

  test('recovers cleanly on 409 REFRESH_CONCURRENT_RETRY inside grace window without wiping tokens', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'stale_access_token',
      expiresInSeconds: 900,
      refreshToken: 'racing_refresh_token_001',
    );

    var refreshAttempts = 0;
    var invalidated = false;
    final adapter = _MockHttpClientAdapter((options, _) async {
      if (options.path == '/api/v1/auth/refresh') {
        refreshAttempts += 1;
        if (refreshAttempts == 1) {
          // Simulate another concurrent request updating secure storage during the grace window.
          await storage.write('schoolsync_mobile_refresh_token', 'latest_refresh_token_002');
          return _jsonResponse(409, {
            'success': false,
            'error': {
              'code': 'REFRESH_CONCURRENT_RETRY',
              'message': 'Retry with latest token.',
              'details': null,
            },
          });
        }
        expect(options.data, {'refresh_token': 'latest_refresh_token_002'});
        return _jsonResponse(
          200,
          _sessionJson(
            accessToken: 'recovered_access_003',
            refreshToken: 'rotated_refresh_003',
          ),
        );
      }

      if (options.headers['Authorization'] != 'Bearer recovered_access_003') {
        return _jsonResponse(401, {
          'success': false,
          'error': {'code': 'TOKEN_EXPIRED', 'message': 'Expired', 'details': null},
        });
      }
      return _jsonResponse(200, {'ok': true});
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
      graceRetryDelay: const Duration(milliseconds: 5),
    );
    bundle.coordinator.setLifecycleHooks(
      onSessionInvalidated: (_, _, _) => invalidated = true,
    );

    final res = await bundle.dio.get<Map<String, dynamic>>(
      '/api/v1/teacher/sections',
      options: Options(extra: const {'requiresAuth': true}),
    );

    expect(refreshAttempts, 2);
    expect(invalidated, isFalse);
    expect(res.data, {'ok': true});
    expect(await tokenStore.readRefreshToken(), 'rotated_refresh_003');
  });

  test('caps 409 grace retries without infinite loops', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'stale_access',
      expiresInSeconds: 900,
      refreshToken: 'persistent_refresh_token',
    );

    var refreshAttempts = 0;
    final adapter = _MockHttpClientAdapter((options, _) async {
      if (options.path == '/api/v1/auth/refresh') {
        refreshAttempts += 1;
        return _jsonResponse(409, {
          'success': false,
          'error': {
            'code': 'REFRESH_CONCURRENT_RETRY',
            'message': 'Busy.',
            'details': null,
          },
        });
      }
      return _jsonResponse(401, {
        'success': false,
        'error': {'code': 'TOKEN_EXPIRED', 'message': 'Expired', 'details': null},
      });
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
      graceRetryDelay: const Duration(milliseconds: 1),
      maxGraceRetries: 2,
    );

    final refreshed = await bundle.coordinator.singleFlightRefresh();
    expect(refreshed, isNull);
    expect(refreshAttempts, 3);
    expect(tokenStore.accessToken, isNull);
    // Do not wipe stored refresh token simply because bounded 409 grace retries were exhausted.
    expect(await tokenStore.readRefreshToken(), 'persistent_refresh_token');
  });

  test('wipes memory and secure storage immediately on 401 TOKEN_REUSE_DETECTED', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'stale_access',
      expiresInSeconds: 900,
      refreshToken: 'replayed_refresh_token',
    );

    String? invalidatedCode;
    final adapter = _MockHttpClientAdapter((options, _) async {
      return _jsonResponse(401, {
        'success': false,
        'error': {
          'code': 'TOKEN_REUSE_DETECTED',
          'message': 'Refresh token reuse detected.',
          'details': null,
        },
      });
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
    );
    bundle.coordinator.setLifecycleHooks(
      onSessionInvalidated: (code, _, _) => invalidatedCode = code,
    );

    final refreshed = await bundle.coordinator.singleFlightRefresh();
    expect(refreshed, isNull);
    expect(invalidatedCode, 'TOKEN_REUSE_DETECTED');
    expect(tokenStore.accessToken, isNull);
    expect(await tokenStore.readRefreshToken(), isNull);
  });

  test('wipes tokens and reports CONSENT_REQUIRED on 403 student consent revocation', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'student_access',
      expiresInSeconds: 900,
      refreshToken: 'student_refresh',
    );

    String? invalidatedCode;
    final adapter = _MockHttpClientAdapter((options, _) async {
      return _jsonResponse(403, {
        'success': false,
        'error': {
          'code': 'CONSENT_REQUIRED',
          'message': 'Parental DATA_PROCESSING consent is missing or revoked.',
          'details': null,
        },
      });
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
    );
    bundle.coordinator.setLifecycleHooks(
      onSessionInvalidated: (code, _, _) => invalidatedCode = code,
    );

    await expectLater(
      bundle.dio.get<Map<String, dynamic>>(
        '/api/v1/student/attendance',
        options: Options(extra: const {'requiresAuth': true}),
      ),
      throwsA(isA<DioException>()),
    );

    expect(invalidatedCode, 'CONSENT_REQUIRED');
    expect(tokenStore.accessToken, isNull);
    expect(await tokenStore.readRefreshToken(), isNull);
  });

  test('preserves Teacher session when /card-scan rejects target student with 403 CONSENT_REQUIRED',
      () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: 'teacher_access',
      expiresInSeconds: 900,
      refreshToken: 'teacher_refresh_token',
    );

    var invalidated = false;
    final adapter = _MockHttpClientAdapter((options, _) async {
      return _jsonResponse(403, {
        'success': false,
        'error': {
          'code': 'CONSENT_REQUIRED',
          'message': 'Card scan requires parental DATA_PROCESSING and ATTENDANCE_CARD consents.',
          'details': null,
        },
      });
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
    );
    bundle.coordinator.setLifecycleHooks(
      onSessionInvalidated: (_, _, _) => invalidated = true,
    );

    await expectLater(
      bundle.dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/sections/sec-1/attendance/card-scan',
        data: const {'student_card_code': 'SUN_CARD_1'},
        options: Options(
          extra: const {
            'requiresAuth': true,
            'targetStudentScoped403': true,
          },
        ),
      ),
      throwsA(isA<DioException>()),
    );

    expect(invalidated, isFalse);
    expect(tokenStore.accessToken, 'teacher_access');
    expect(await tokenStore.readRefreshToken(), 'teacher_refresh_token');
  });

  test('preserves refresh token across transient network outages', () async {
    final storage = InMemorySecureStorage();
    final tokenStore = TokenStore(storage);
    await tokenStore.saveSession(
      accessToken: '',
      expiresInSeconds: 0,
      refreshToken: 'offline_saved_refresh_token',
    );

    final adapter = _MockHttpClientAdapter((options, _) async {
      throw DioException(
        requestOptions: options,
        type: DioExceptionType.connectionError,
        message: 'No network',
      );
    });

    final bundle = ApiClientBundle.create(
      config: testConfig,
      tokenStore: tokenStore,
      httpClientAdapter: adapter,
    );

    final res = await bundle.coordinator.singleFlightRefresh();
    expect(res, isNull);
    expect(await tokenStore.readRefreshToken(), 'offline_saved_refresh_token');
  });

  test('SafeHttpLogger never logs headers, tokens, card codes, or bodies', () async {
    final loggedLines = <String>[];
    final logger = SafeHttpLogger(logSink: loggedLines.add);
    final opts = RequestOptions(
      path: '/api/v1/auth/login',
      method: 'POST',
      headers: const {'Authorization': 'Bearer super_secret_jwt_123'},
      data: const {
        'password': 'SuperSecretPassword!123',
        'student_card_code': 'SUN_CARD_999',
      },
    );
    final resp = Response<dynamic>(
      requestOptions: opts,
      statusCode: 200,
      headers: Headers.fromMap({'x-request-id': ['req-safe-01']}),
      data: {'refresh_token': 'secret_refresh_token_xyz'},
    );

    logger.onResponse(resp, ResponseInterceptorHandler());
    expect(loggedLines, ['POST /api/v1/auth/login -> 200 req=req-safe-01']);
    final combined = loggedLines.join('\n');
    expect(combined.contains('super_secret_jwt_123'), isFalse);
    expect(combined.contains('SuperSecretPassword!123'), isFalse);
    expect(combined.contains('SUN_CARD_999'), isFalse);
    expect(combined.contains('secret_refresh_token_xyz'), isFalse);
  });
}
