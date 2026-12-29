// Repository implementing consent-gated Student learning resources and Lesson Check submissions.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/student_academics_models.dart';

/// Contract for Student approved resources and lesson check responses.
abstract interface class StudentAcademicsRepository {
  Future<StudentResourcesFeed> fetchResourcesFeed({
    String? subjectId,
    int limit = 20,
    int offset = 0,
  });

  Future<LessonCheckResult> submitLessonCheck({
    required String topicId,
    required UnderstandingLevel understandingLevel,
    String? trickyNote,
  });
}

class DioStudentAcademicsRepository implements StudentAcademicsRepository {
  const DioStudentAcademicsRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<StudentResourcesFeed> fetchResourcesFeed({
    String? subjectId,
    int limit = 20,
    int offset = 0,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/resources',
        queryParameters: {
          'subject_id': ?subjectId,
          'limit': limit,
          'offset': offset,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentResourcesFeed.fromJson(res.data!);
    });
  }

  @override
  Future<LessonCheckResult> submitLessonCheck({
    required String topicId,
    required UnderstandingLevel understandingLevel,
    String? trickyNote,
  }) {
    return _guard(() async {
      final trimmed = trickyNote?.trim();
      final res = await _dio.put<Map<String, dynamic>>(
        '/api/v1/student/topics/$topicId/lesson-check',
        data: {
          'understanding_level': understandingLevel.apiValue,
          if (trimmed != null && trimmed.isNotEmpty) 'tricky_note': trimmed,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return LessonCheckResult.fromJson(res.data!);
    });
  }
}

final studentAcademicsRepositoryProvider = Provider<StudentAcademicsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioStudentAcademicsRepository(bundle.dio);
});
