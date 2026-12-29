// Configured Dio HTTP client enforcing mobile transport headers and redacting sensitive telemetry.

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

import '../config/app_config.dart';
import '../storage/token_store.dart';
import 'auth_interceptor.dart';

/// Records strictly non-sensitive request metadata (never headers, tokens, or payloads).
class SafeHttpLogger extends Interceptor {
  SafeHttpLogger({this.logSink});

  final void Function(String line)? logSink;

  void _emit(String line) {
    if (!kDebugMode) {
      return;
    }
    if (logSink != null) {
      logSink!(line);
      return;
    }
    debugPrint(line);
  }

  @override
  void onResponse(
    Response<dynamic> response,
    ResponseInterceptorHandler handler,
  ) {
    final reqId = response.headers.value('x-request-id') ?? '-';
    _emit(
      '${response.requestOptions.method} ${response.requestOptions.uri.path} '
      '-> ${response.statusCode} req=$reqId',
    );
    handler.next(response);
  }

  @override
  void onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) {
    final status = err.response?.statusCode ?? 0;
    final reqId = err.response?.headers.value('x-request-id') ?? '-';
    _emit(
      '${err.requestOptions.method} ${err.requestOptions.uri.path} '
      '-> HTTP $status req=$reqId',
    );
    handler.next(err);
  }
}

/// Bundles the primary API client, dedicated refresh client, and shared auth coordinator.
class ApiClientBundle {
  ApiClientBundle._({
    required this.dio,
    required this.refreshDio,
    required this.coordinator,
  });

  /// Main Dio client with Bearer auth and single-flight refresh retry support.
  final Dio dio;

  /// Dedicated unintercepted Dio client used strictly for `/auth/refresh` and retry replays.
  final Dio refreshDio;

  /// Shared refresh coordinator managing locking and lifecycle callbacks.
  final AuthSessionCoordinator coordinator;

  /// Builds a paired API and refresh client sharing optional [httpClientAdapter] for testing.
  factory ApiClientBundle.create({
    required AppConfig config,
    required TokenStore tokenStore,
    HttpClientAdapter? httpClientAdapter,
    Duration graceRetryDelay = const Duration(milliseconds: 150),
    int maxGraceRetries = 2,
  }) {
    final baseOptions = BaseOptions(
      baseUrl: config.apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 20),
      sendTimeout: const Duration(seconds: 15),
      headers: const {
        'X-Client-Platform': 'mobile',
        'Accept': 'application/json',
      },
    );

    final refreshDio = Dio(baseOptions);
    final apiDio = Dio(baseOptions);
    if (httpClientAdapter != null) {
      refreshDio.httpClientAdapter = httpClientAdapter;
      apiDio.httpClientAdapter = httpClientAdapter;
    }

    final coordinator = AuthSessionCoordinator(
      tokenStore: tokenStore,
      refreshDio: refreshDio,
      retryDio: refreshDio,
      graceRetryDelay: graceRetryDelay,
      maxGraceRetries: maxGraceRetries,
    );

    apiDio.interceptors.addAll([
      coordinator,
      SafeHttpLogger(),
    ]);
    refreshDio.interceptors.add(SafeHttpLogger());

    return ApiClientBundle._(
      dio: apiDio,
      refreshDio: refreshDio,
      coordinator: coordinator,
    );
  }
}
