// Standardized FastAPI error parser and plain-language message formatter.

import 'package:dio/dio.dart';

/// Parsed error response matching the FastAPI error envelope cleanly.
class ApiError implements Exception {
  /// Creates a structured API error.
  const ApiError({
    required this.statusCode,
    required this.code,
    required this.message,
    this.details,
    this.requestId,
    this.retryAfterSeconds,
  });

  /// HTTP status code (`0` indicates local transport/connectivity failure).
  final int statusCode;

  /// Machine-readable server error code (e.g. `CONSENT_REQUIRED`, `RATE_LIMITED`).
  final String code;

  /// Plain fallback message from the server or transport layer.
  final String message;

  /// Optional Pydantic field list or conflict payload (`details`).
  final dynamic details;

  /// Correlated `X-Request-Id` header or envelope field for support triage.
  final String? requestId;

  /// Parsed `Retry-After` duration in seconds for `429` lockouts.
  final int? retryAfterSeconds;

  /// Parses an HTTP error or Dio transport failure without recording secrets.
  factory ApiError.fromDioException(DioException err) {
    final response = err.response;
    if (response == null) {
      final code = switch (err.type) {
        DioExceptionType.connectionTimeout ||
        DioExceptionType.sendTimeout ||
        DioExceptionType.receiveTimeout => 'REQUEST_TIMEOUT',
        DioExceptionType.connectionError => 'NETWORK_UNAVAILABLE',
        _ => 'NETWORK_ERROR',
      };
      return ApiError(
        statusCode: 0,
        code: code,
        message: 'Could not reach the server. Check your internet connection and try again.',
      );
    }

    final status = response.statusCode ?? 0;
    final data = response.data;
    String? envelopeCode;
    String? envelopeMessage;
    dynamic details;
    String? requestId;

    if (data is Map<String, dynamic>) {
      requestId = data['request_id'] as String?;
      final inner = data['error'];
      if (inner is Map<String, dynamic>) {
        envelopeCode = inner['code'] as String?;
        envelopeMessage = inner['message'] as String?;
        details = inner['details'];
      }
    }

    final headerReqId = response.headers.value('x-request-id');
    final retryRaw = response.headers.value('retry-after');
    final retrySeconds = retryRaw != null ? int.tryParse(retryRaw.trim()) : null;

    return ApiError(
      statusCode: status,
      code: envelopeCode ?? 'HTTP_$status',
      message: envelopeMessage ??
          (status == 429
              ? 'Too many attempts. Please wait briefly before trying again.'
              : 'Request could not be completed.'),
      details: details,
      requestId: requestId ?? headerReqId,
      retryAfterSeconds: retrySeconds,
    );
  }
}

/// Extracts per-field messages from a FastAPI 422 validation `details` list.
Map<String, String> extractFieldErrors(ApiError error) {
  final rawDetails = error.details;
  if (rawDetails is! List) {
    return const {};
  }

  final map = <String, String>{};
  for (final item in rawDetails) {
    if (item is! Map) {
      continue;
    }
    final loc = item['loc'];
    final msg = item['msg'];
    if (loc is! List || loc.isEmpty || msg is! String) {
      continue;
    }
    final field = loc.last.toString();
    if (field.isNotEmpty && !map.containsKey(field)) {
      map[field] = msg;
    }
  }
  return map;
}

/// Formats an [ApiError] into concise user-friendly text without internal jargon.
String formatFriendlyApiError(ApiError error) {
  if (error.code == 'RATE_LIMITED') {
    final seconds = error.retryAfterSeconds;
    if (seconds != null && seconds > 0) {
      return 'Too many tries. Please wait $seconds seconds before trying again.';
    }
    return 'Too many tries. Please wait a moment before trying again.';
  }

  return switch (error.code) {
    'TOKEN_REUSE_DETECTED' ||
    'REFRESH_TOKEN_EXPIRED' ||
    'INVALID_REFRESH_TOKEN' ||
    'TOKEN_REVOKED' =>
      'Your session ended. Please sign in again.',
    'CONSENT_REQUIRED' =>
      'Parental consent for student portal access is missing or withdrawn. Ask your parent or school office to enable it.',
    'ACCOUNT_INACTIVE' =>
      'This account is inactive or waiting to be activated. Complete activation or contact your school.',
    'SCHOOL_SUSPENDED' =>
      'Your school account is currently suspended. Please contact your school administrator.',
    'SCHOOL_REJECTED' =>
      'This school registration is not active. Please verify the school code with your school office.',
    'SCHOOL_PENDING_APPROVAL' || 'SCHOOL_NOT_VERIFIED' =>
      'This school is still completing onboarding approval. Please try again later.',
    'STUDENT_ALREADY_ACTIVATED' =>
      'This student account is already activated. Sign in with your password or reset it if forgotten.',
    'ACTIVATION_CODE_EXPIRED' =>
      'This activation code has expired. Ask your school office to issue a new code.',
    'CODE_LOCKED_MAX_ATTEMPTS' =>
      'Too many wrong code attempts locked this code. Ask your parent or school office to issue a new code.',
    'INVALID_ACTIVATION_CODE' =>
      'Check your school or card details and 8-character activation code, then try again.',
    'INVITE_EXPIRED' || 'INVITE_REVOKED' || 'INVITE_LOCKED' || 'INVITE_ALREADY_USED' =>
      error.message,
    'INVALID_RESET_TOKEN' || 'RESET_TOKEN_EXPIRED' || 'RESET_TOKEN_ALREADY_USED' || 'RESET_TOKEN_REVOKED' =>
      error.message,
    'INVALID_RESET_CODE' || 'STUDENT_NOT_ACTIVATED' => error.message,
    'NETWORK_UNAVAILABLE' || 'REQUEST_TIMEOUT' => error.message,
    _ => error.message,
  };
}
