// HTTP repository wrapping mobile authentication, onboarding, and password recovery endpoints.

import 'package:dio/dio.dart';

import '../../../core/network/api_error.dart';
import '../domain/auth_models.dart';

/// Auth, onboarding, and password recovery contract abstracting network transport for testing.
abstract interface class AuthRepository {
  /// Authenticates a teacher or parent using school code, role, email/phone, and password.
  Future<TokenSessionResponse> loginStaffOrParent(StaffOrParentLoginInput input);

  /// Authenticates a student using school code, admission number, and password.
  Future<TokenSessionResponse> loginStudentByAdmission(StudentAdmissionLoginInput input);

  /// Authenticates a student using globally unique student card code and password.
  Future<TokenSessionResponse> loginStudentByCard(StudentCardLoginInput input);

  /// Loads current authenticated principal, school, and optional student profile.
  Future<MeResponse> fetchMe();

  /// Revokes the active session family for this device.
  Future<void> logout(String? refreshToken);

  /// Revokes all active sessions across every device by incrementing token_version.
  Future<int> logoutAll();

  /// Redeems an emailed onboarding invitation token.
  Future<AcceptInviteResult> acceptInvite(AcceptInviteInput input);

  /// Activates a provisioned student account by admission number and 8-char code.
  Future<ActivateStudentResult> activateStudentByAdmission(
    StudentActivateByAdmissionInput input,
  );

  /// Activates a provisioned student account by card code and 8-char code.
  Future<ActivateStudentResult> activateStudentByCard(
    StudentActivateByCardInput input,
  );

  /// Requests a password reset email (uniform response whether or not account matches).
  Future<String> requestForgotPassword(ForgotPasswordInput input);

  /// Completes self-service email password reset and revokes prior sessions.
  Future<void> resetPassword(ResetPasswordInput input);

  /// Redeems an 8-char parent/admin assisted reset code by admission number.
  Future<void> redeemAssistedResetByAdmission(RedeemResetByAdmissionInput input);

  /// Redeems an 8-char assisted reset code by student card code.
  Future<void> redeemAssistedResetByCard(RedeemResetByCardInput input);
}

/// Dio implementation communicating with FastAPI `/api/v1/auth/*` endpoints.
class DioAuthRepository implements AuthRepository {
  /// Builds an auth repository backed by the configured mobile Dio client.
  const DioAuthRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<TokenSessionResponse> loginStaffOrParent(StaffOrParentLoginInput input) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/login',
        data: input.toJson(),
      );
      return TokenSessionResponse.fromJson(response.data!);
    });
  }

  @override
  Future<TokenSessionResponse> loginStudentByAdmission(StudentAdmissionLoginInput input) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/login',
        data: input.toJson(),
      );
      return TokenSessionResponse.fromJson(response.data!);
    });
  }

  @override
  Future<TokenSessionResponse> loginStudentByCard(StudentCardLoginInput input) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/login',
        data: input.toJson(),
      );
      return TokenSessionResponse.fromJson(response.data!);
    });
  }

  @override
  Future<MeResponse> fetchMe() {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/auth/me',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return MeResponse.fromJson(response.data!);
    });
  }

  @override
  Future<void> logout(String? refreshToken) {
    return _guard(() async {
      await _dio.post<void>(
        '/api/v1/auth/logout',
        data: refreshToken != null && refreshToken.isNotEmpty
            ? {'refresh_token': refreshToken}
            : null,
      );
    });
  }

  @override
  Future<int> logoutAll() {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/logout-all',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ((response.data?['revoked_sessions'] as num?) ?? 0).toInt();
    });
  }

  @override
  Future<AcceptInviteResult> acceptInvite(AcceptInviteInput input) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/accept-invite',
        data: input.toJson(),
      );
      return AcceptInviteResult.fromJson(response.data!);
    });
  }

  @override
  Future<ActivateStudentResult> activateStudentByAdmission(
    StudentActivateByAdmissionInput input,
  ) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/activate-student',
        data: input.toJson(),
      );
      return ActivateStudentResult.fromJson(response.data!);
    });
  }

  @override
  Future<ActivateStudentResult> activateStudentByCard(
    StudentActivateByCardInput input,
  ) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/activate-student',
        data: input.toJson(),
      );
      return ActivateStudentResult.fromJson(response.data!);
    });
  }

  @override
  Future<String> requestForgotPassword(ForgotPasswordInput input) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/auth/forgot-password',
        data: input.toJson(),
      );
      return (response.data?['message'] as String?) ??
          'If an eligible account matches those details, a password reset link has been sent.';
    });
  }

  @override
  Future<void> resetPassword(ResetPasswordInput input) {
    return _guard(() async {
      await _dio.post<void>(
        '/api/v1/auth/reset-password',
        data: input.toJson(),
      );
    });
  }

  @override
  Future<void> redeemAssistedResetByAdmission(RedeemResetByAdmissionInput input) {
    return _guard(() async {
      await _dio.post<void>(
        '/api/v1/auth/redeem-assisted-reset',
        data: input.toJson(),
      );
    });
  }

  @override
  Future<void> redeemAssistedResetByCard(RedeemResetByCardInput input) {
    return _guard(() async {
      await _dio.post<void>(
        '/api/v1/auth/redeem-assisted-reset',
        data: input.toJson(),
      );
    });
  }
}
