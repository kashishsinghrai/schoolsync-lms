// Repository implementing authenticated Student self-attendance queries.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/student_models.dart';

/// Contract for Student self-service attendance lookups.
abstract interface class StudentRepository {
  /// Returns paginated attendance entries inside a bounded window (`<= 93` days).
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  });
}

/// Dio HTTP implementation targeting `/api/v1/student/*` endpoints.
///
/// Marks `requiresAuth: true` without `targetStudentScoped403` so a `403 CONSENT_REQUIRED`
/// response triggers `AuthSessionCoordinator` to wipe local tokens and route to the consent gate.
class DioStudentRepository implements StudentRepository {
  const DioStudentRepository(this._dio);

  final Dio _dio;

  @override
  Future<StudentSelfAttendanceReport> fetchSelfAttendance({
    String? fromDate,
    String? toDate,
    int limit = 31,
    int offset = 0,
  }) async {
    try {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/attendance',
        queryParameters: {
          'limit': limit,
          'offset': offset,
          'from_date': ?fromDate,
          'to_date': ?toDate,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentSelfAttendanceReport.fromJson(response.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

/// Provides the Student repository bound to the authenticated API Dio pipeline.
final studentRepositoryProvider = Provider<StudentRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioStudentRepository(bundle.dio);
});
