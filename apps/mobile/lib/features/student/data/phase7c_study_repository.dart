// Repository wrapping consent-gated verified Mind Map and Model Paper student APIs.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/phase7c_study_models.dart';

abstract interface class StudentPhase7CRepository {
  Future<List<StudentMindMapItem>> listMindMaps();

  Future<List<StudentModelPaperSummary>> listModelPapers();

  Future<StudentModelPaperDetail> fetchModelPaperDetail({required String paperId});

  Future<StudentModelPaperSubmitResult> submitModelPaperPractice({
    required String paperId,
    required Map<int, String> answers,
  });
}

class DioStudentPhase7CRepository implements StudentPhase7CRepository {
  const DioStudentPhase7CRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<StudentMindMapItem>> listMindMaps() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/mind-maps',
        queryParameters: const {'limit': 50, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentMindMapItem.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<List<StudentModelPaperSummary>> listModelPapers() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/model-papers',
        queryParameters: const {'limit': 50, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentModelPaperSummary.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<StudentModelPaperDetail> fetchModelPaperDetail({required String paperId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/model-papers/$paperId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentModelPaperDetail.fromJson(res.data!);
    });
  }

  @override
  Future<StudentModelPaperSubmitResult> submitModelPaperPractice({
    required String paperId,
    required Map<int, String> answers,
  }) {
    return _guard(() async {
      final payloadAnswers = [
        for (final entry in answers.entries)
          {'question_no': entry.key, 'selected_answer': entry.value},
      ];
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/model-papers/$paperId/submit',
        data: {'answers': payloadAnswers},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentModelPaperSubmitResult.fromJson(res.data!);
    });
  }
}

final studentPhase7CRepositoryProvider = Provider<StudentPhase7CRepository>(
  (ref) => DioStudentPhase7CRepository(ref.watch(apiClientBundleProvider).dio),
);
