// Teacher API repository for viewing assigned Parent Concerns and personal Trust SLA metrics.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../../parent/domain/trust_ops_models.dart';

abstract interface class TeacherTrustOpsRepository {
  Future<ConcernListResponse> fetchAssignedConcerns({
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  });

  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId});

  Future<ConcernDetailResponse> updateConcern({
    required String concernId,
    required int expectedVersion,
    ConcernStatus? status,
    String? noteText,
    String? resolutionSummary,
  });

  Future<TrustDashboardScorecard> fetchTeacherTrustSlas();
}

class DioTeacherTrustOpsRepository implements TeacherTrustOpsRepository {
  const DioTeacherTrustOpsRepository(this._dio);

  final Dio _dio;

  @override
  Future<ConcernListResponse> fetchAssignedConcerns({
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  }) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/school/concerns',
        queryParameters: {
          'assigned_to_me': true,
          if (status != null) 'status': status.apiValue,
          'limit': limit,
          'offset': offset,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernListResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/school/concerns/$concernId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernDetailResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ConcernDetailResponse> updateConcern({
    required String concernId,
    required int expectedVersion,
    ConcernStatus? status,
    String? noteText,
    String? resolutionSummary,
  }) async {
    try {
      final res = await _dio.patch<Map<String, dynamic>>(
        '/api/v1/school/concerns/$concernId',
        data: {
          'expected_version': expectedVersion,
          if (status != null) 'status': status.apiValue,
          if (noteText != null && noteText.trim().isNotEmpty) 'note_text': noteText.trim(),
          if (resolutionSummary != null && resolutionSummary.trim().isNotEmpty)
            'resolution_summary': resolutionSummary.trim(),
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernDetailResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<TrustDashboardScorecard> fetchTeacherTrustSlas() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/trust-slas',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TrustDashboardScorecard.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

final teacherTrustOpsRepositoryProvider = Provider<TeacherTrustOpsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioTeacherTrustOpsRepository(bundle.dio);
});
