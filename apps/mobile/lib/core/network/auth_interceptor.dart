// Single-flight refresh rotation interceptor supporting 10s 409 grace retries and terminal wipes.

import 'dart:async';

import 'package:dio/dio.dart';

import '../../features/auth/domain/auth_models.dart';
import '../storage/token_store.dart';
import 'api_error.dart';

/// Invoked after refresh succeeds to keep auth state synchronized.
typedef SessionRefreshedCallback = void Function(TokenSessionResponse session);

/// Invoked when refresh fails with a terminal revocation, consent block, or wrong-role violation.
typedef SessionInvalidatedCallback = void Function(
  String errorCode,
  String message,
  UserRole? role,
);

/// Handles mobile Bearer token injection, single-flight refresh rotation, and 409 grace retries.
class AuthSessionCoordinator extends Interceptor {
  /// Builds an interceptor coordinating concurrent 401 refreshes over [refreshDio].
  AuthSessionCoordinator({
    required this._tokenStore,
    required this._refreshDio,
    required this._retryDio,
    this._onSessionRefreshed,
    this._onSessionInvalidated,
    this._graceRetryDelay = const Duration(milliseconds: 150),
    this._maxGraceRetries = 2,
  });

  final TokenStore _tokenStore;
  final Dio _refreshDio;
  final Dio _retryDio;
  SessionRefreshedCallback? _onSessionRefreshed;
  SessionInvalidatedCallback? _onSessionInvalidated;
  final Duration _graceRetryDelay;
  final int _maxGraceRetries;

  Future<TokenSessionResponse?>? _inFlightRefresh;

  static const Set<String> _terminalInvalidationCodes = {
    'TOKEN_REUSE_DETECTED',
    'TOKEN_REVOKED',
    'INVALID_REFRESH_TOKEN',
    'REFRESH_TOKEN_EXPIRED',
    'CONSENT_REQUIRED',
    'ACCOUNT_INACTIVE',
    'SCHOOL_SUSPENDED',
    'SCHOOL_REJECTED',
  };

  /// Updates session lifecycle hooks cleanly once providers wire up.
  void setLifecycleHooks({
    SessionRefreshedCallback? onSessionRefreshed,
    SessionInvalidatedCallback? onSessionInvalidated,
  }) {
    _onSessionRefreshed = onSessionRefreshed;
    _onSessionInvalidated = onSessionInvalidated;
  }

  /// Ensures all concurrent callers share at most one in-flight `/auth/refresh` request.
  ///
  /// Returning a shared Future avoids sending the previous rotated refresh token twice
  /// after the backend rotation commits, preventing false reuse revocation.
  Future<TokenSessionResponse?> singleFlightRefresh() {
    final existing = _inFlightRefresh;
    if (existing != null) {
      return existing;
    }

    final future = _executeRefresh().whenComplete(() {
      _inFlightRefresh = null;
    });
    _inFlightRefresh = future;
    return future;
  }

  Future<TokenSessionResponse?> _executeRefresh() async {
    var storedRefresh = await _tokenStore.readRefreshToken();
    if (storedRefresh == null) {
      _tokenStore.clearAccessTokenOnly();
      return null;
    }

    for (var attempt = 0; attempt <= _maxGraceRetries; attempt++) {
      try {
        final response = await _refreshDio.post<Map<String, dynamic>>(
          '/api/v1/auth/refresh',
          data: {'refresh_token': storedRefresh},
          options: Options(
            headers: const {
              'X-Client-Platform': 'mobile',
              'Accept': 'application/json',
            },
          ),
        );

        final data = response.data;
        if (data == null) {
          return null;
        }

        final session = TokenSessionResponse.fromJson(data);
        if (!session.user.role.isMobileSupported) {
          await _tokenStore.clearAll();
          _onSessionInvalidated?.call(
            'UNSUPPORTED_MOBILE_ROLE',
            'Administrator accounts must use the web portal.',
            session.user.role,
          );
          return null;
        }

        await _tokenStore.saveSession(
          accessToken: session.accessToken,
          expiresInSeconds: session.expiresIn,
          refreshToken: session.refreshToken,
        );
        _onSessionRefreshed?.call(session);
        return session;
      } on DioException catch (err) {
        final apiError = ApiError.fromDioException(err);

        // Inside the backend's 10s grace window, preserve storage and re-read latest token.
        if (apiError.statusCode == 409 && apiError.code == 'REFRESH_CONCURRENT_RETRY') {
          if (attempt < _maxGraceRetries) {
            await Future<void>.delayed(_graceRetryDelay);
            final updatedRefresh = await _tokenStore.readRefreshToken();
            if (updatedRefresh == null) {
              _tokenStore.clearAccessTokenOnly();
              return null;
            }
            storedRefresh = updatedRefresh;
            continue;
          }
          // Exhausted grace retries without invalidation: drop memory token and wait cleanly.
          _tokenStore.clearAccessTokenOnly();
          return null;
        }

        if (_terminalInvalidationCodes.contains(apiError.code) || apiError.statusCode == 401) {
          await _tokenStore.clearAll();
          _onSessionInvalidated?.call(
            apiError.code,
            formatFriendlyApiError(apiError),
            null,
          );
          return null;
        }

        if (apiError.statusCode == 403) {
          await _tokenStore.clearAll();
          _onSessionInvalidated?.call(
            apiError.code,
            formatFriendlyApiError(apiError),
            null,
          );
          return null;
        }

        // Preserve persisted refresh token across transient network/429 outages so users stay signed in.
        return null;
      }
    }

    return null;
  }

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    options.headers['X-Client-Platform'] = 'mobile';
    options.headers.putIfAbsent('Accept', () => 'application/json');

    final requiresAuth = options.extra['requiresAuth'] == true;
    if (requiresAuth) {
      if (_tokenStore.isAccessTokenExpiringSoon()) {
        final hasRefresh = await _tokenStore.readRefreshToken() != null;
        if (hasRefresh) {
          await singleFlightRefresh();
        }
      }
      final accessToken = _tokenStore.accessToken;
      if (accessToken != null && accessToken.isNotEmpty) {
        options.headers['Authorization'] = 'Bearer $accessToken';
      }
    }

    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final request = err.requestOptions;
    final status = err.response?.statusCode;
    final requiresAuth = request.extra['requiresAuth'] == true;
    final alreadyRetried = request.extra['_retriedAfterRefresh'] == true;

    if (status == 401 && requiresAuth && !alreadyRetried) {
      final refreshed = await singleFlightRefresh();
      if (refreshed != null) {
        final retryOptions = Options(
          method: request.method,
          headers: {
            ...request.headers,
            'Authorization': 'Bearer ${refreshed.accessToken}',
          },
          responseType: request.responseType,
          contentType: request.contentType,
          extra: {
            ...request.extra,
            '_retriedAfterRefresh': true,
          },
        );
        try {
          final retriedResponse = await _retryDio.request<dynamic>(
            request.path,
            data: request.data,
            queryParameters: request.queryParameters,
            options: retryOptions,
          );
          handler.resolve(retriedResponse);
          return;
        } on DioException catch (retryErr) {
          handler.next(retryErr);
          return;
        }
      }
    }

    // Surface caller session revocation/inactivation immediately, but never wipe a Teacher's
    // session when a card scan rejects a target student (targetStudentScoped403).
    final isTargetStudentOnly = request.extra['targetStudentScoped403'] == true;
    if (status == 403 && requiresAuth && !isTargetStudentOnly) {
      final parsed = ApiError.fromDioException(err);
      if (parsed.code == 'CONSENT_REQUIRED' || parsed.code == 'ACCOUNT_INACTIVE') {
        await _tokenStore.clearAll();
        _onSessionInvalidated?.call(
          parsed.code,
          formatFriendlyApiError(parsed),
          null,
        );
      }
    }

    handler.next(err);
  }
}
