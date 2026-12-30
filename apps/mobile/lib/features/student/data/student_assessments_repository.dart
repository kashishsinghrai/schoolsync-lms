// Repository wrapping consent-gated Student Daily Quiz, Results, and Study Mode endpoints.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/student_assessments_models.dart';

abstract interface class StudentAssessmentsRepository {
  Future<List<StudentQuizSummary>> listQuizzes();

  Future<StudentQuizDetail> fetchQuizDetail({required String quizId});

  Future<QuizAttemptResult> submitQuiz({
    required String quizId,
    required Map<String, String> answers,
    required String clientRequestId,
  });

  Future<StudentResultsOverview> fetchResults();

  Future<StudyModeHint> requestStudyHint({
    required String subjectId,
    required String taskTitle,
    String? chapterTitle,
  });
}

class DioStudentAssessmentsRepository implements StudentAssessmentsRepository {
  const DioStudentAssessmentsRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<StudentQuizSummary>> listQuizzes() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/quizzes',
        queryParameters: const {'limit': 50, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentQuizSummary.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<StudentQuizDetail> fetchQuizDetail({required String quizId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/quizzes/$quizId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentQuizDetail.fromJson(res.data!);
    });
  }

  @override
  Future<QuizAttemptResult> submitQuiz({
    required String quizId,
    required Map<String, String> answers,
    required String clientRequestId,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/quizzes/$quizId/submit',
        data: {
          'answers': answers,
          'client_request_id': clientRequestId,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return QuizAttemptResult.fromJson(res.data!);
    });
  }

  @override
  Future<StudentResultsOverview> fetchResults() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/results',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentResultsOverview.fromJson(res.data!);
    });
  }

  @override
  Future<StudyModeHint> requestStudyHint({
    required String subjectId,
    required String taskTitle,
    String? chapterTitle,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/study-mode/hint',
        data: {
          'subject_id': subjectId,
          'task_title': taskTitle.trim(),
          if (chapterTitle != null && chapterTitle.trim().isNotEmpty)
            'chapter_title': chapterTitle.trim(),
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudyModeHint.fromJson(res.data!);
    });
  }
}

final studentAssessmentsRepositoryProvider = Provider<StudentAssessmentsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioStudentAssessmentsRepository(bundle.dio);
});
