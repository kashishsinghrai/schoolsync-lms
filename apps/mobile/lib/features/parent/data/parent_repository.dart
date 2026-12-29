// Repository implementing Parent child listing, attendance view, consents, and assisted reset.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/parent_models.dart';

/// Contract for all Parent portal endpoints scoped strictly to actively linked children.
abstract interface class ParentRepository {
  /// Returns paginated children linked actively to the authenticated parent.
  Future<ParentChildrenPage> listChildren({int limit = 50, int offset = 0});

  /// Returns bounded paginated attendance history for an actively linked child.
  Future<ParentChildAttendanceReport> fetchChildAttendance({
    required String studentId,
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  });

  /// Returns caller parent's consent ledger rows and effective multi-parent summary.
  Future<ConsentHistoryReport> fetchChildConsents({required String studentId});

  /// Appends a GRANTED or REVOKED parental consent decision via MOBILE_APP.
  Future<ConsentWriteResult> recordChildConsent({
    required String studentId,
    required ParentConsentDecisionPayload payload,
  });

  /// Issues a 2-hour single-use assisted reset code for an activated linked child.
  Future<AssistedResetIssueResult> issueAssistedReset({required String studentId});
}

/// Dio HTTP implementation targeting `/api/v1/parent/*` endpoints.
class DioParentRepository implements ParentRepository {
  const DioParentRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ParentChildrenPage> listChildren({
    int limit = 50,
    int offset = 0,
  }) {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children',
        queryParameters: {'limit': limit, 'offset': offset},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ParentChildrenPage.fromJson(response.data!);
    });
  }

  @override
  Future<ParentChildAttendanceReport> fetchChildAttendance({
    required String studentId,
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/attendance',
        queryParameters: {
          'limit': limit,
          'offset': offset,
          'from_date': ?fromDate,
          'to_date': ?toDate,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ParentChildAttendanceReport.fromJson(response.data!);
    });
  }

  @override
  Future<ConsentHistoryReport> fetchChildConsents({required String studentId}) {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/consents',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConsentHistoryReport.fromJson(response.data!);
    });
  }

  @override
  Future<ConsentWriteResult> recordChildConsent({
    required String studentId,
    required ParentConsentDecisionPayload payload,
  }) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/consents',
        data: payload.toJson(),
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConsentWriteResult.fromJson(response.data!);
    });
  }

  @override
  Future<AssistedResetIssueResult> issueAssistedReset({required String studentId}) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/reset-password',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return AssistedResetIssueResult.fromJson(response.data!);
    });
  }
}

/// Provides the Parent repository bound to the authenticated API Dio pipeline.
final parentRepositoryProvider = Provider<ParentRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioParentRepository(bundle.dio);
});
