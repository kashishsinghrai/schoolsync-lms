// Repository wrapping Teacher Question Paper Builder and Marks Entry APIs.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/teacher_assessments_models.dart';

abstract interface class TeacherAssessmentsRepository {
  Future<List<TeacherQuestionPaper>> listQuestionPapers({required String sectionId});

  Future<TeacherQuestionPaper> draftAiQuestionPaper({
    required String sectionId,
    required String subjectId,
    required String title,
    required List<String> chapterIds,
    required int easyMarks,
    required int mediumMarks,
    required int hardMarks,
  });

  Future<void> verifyQuestionBankItem({required String questionId});

  Future<TeacherQuestionPaper> shuffleQuestionPaper({
    required String paperId,
    required List<String> questionIds,
  });

  Future<TeacherQuestionPaper> submitQuestionPaper({required String paperId});

  Future<List<TeacherAssessmentSummary>> listAssessments({required String sectionId});

  Future<TeacherAssessmentSummary> createAssessment({
    required String sectionId,
    required String subjectId,
    required String termLabel,
    required String name,
    required ExamAssessmentType assessmentType,
    required String assessmentDate,
    required double maxMarks,
    required double passMarks,
  });

  Future<AssessmentMarksDetail> fetchAssessmentMarks({required String assessmentId});

  Future<AssessmentMarksDetail> saveAssessmentMarks({
    required String assessmentId,
    required int expectedVersion,
    required List<MarkEntrySubmission> entries,
  });

  Future<TeacherAssessmentSummary> publishAssessment({required String assessmentId});
}

class DioTeacherAssessmentsRepository implements TeacherAssessmentsRepository {
  const DioTeacherAssessmentsRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<TeacherQuestionPaper>> listQuestionPapers({required String sectionId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/question-papers',
        queryParameters: {'section_id': sectionId, 'limit': 25, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => TeacherQuestionPaper.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<TeacherQuestionPaper> draftAiQuestionPaper({
    required String sectionId,
    required String subjectId,
    required String title,
    required List<String> chapterIds,
    required int easyMarks,
    required int mediumMarks,
    required int hardMarks,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/question-papers/ai-draft',
        data: {
          'section_id': sectionId,
          'subject_id': subjectId,
          'title': title.trim(),
          'chapter_ids': chapterIds,
          'easy_marks': easyMarks,
          'medium_marks': mediumMarks,
          'hard_marks': hardMarks,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherQuestionPaper.fromJson(res.data!);
    });
  }

  @override
  Future<void> verifyQuestionBankItem({required String questionId}) {
    return _guard(() async {
      await _dio.patch<Map<String, dynamic>>(
        '/api/v1/teacher/question-bank/$questionId',
        data: const {'mark_verified': true},
        options: Options(extra: const {'requiresAuth': true}),
      );
    });
  }

  @override
  Future<TeacherQuestionPaper> shuffleQuestionPaper({
    required String paperId,
    required List<String> questionIds,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/question-papers/$paperId/shuffle',
        data: {'question_ids': questionIds},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherQuestionPaper.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherQuestionPaper> submitQuestionPaper({required String paperId}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/question-papers/$paperId/submit',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherQuestionPaper.fromJson(res.data!);
    });
  }

  @override
  Future<List<TeacherAssessmentSummary>> listAssessments({required String sectionId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/assessments',
        queryParameters: {'section_id': sectionId, 'limit': 50, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => TeacherAssessmentSummary.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<TeacherAssessmentSummary> createAssessment({
    required String sectionId,
    required String subjectId,
    required String termLabel,
    required String name,
    required ExamAssessmentType assessmentType,
    required String assessmentDate,
    required double maxMarks,
    required double passMarks,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/assessments',
        data: {
          'section_id': sectionId,
          'subject_id': subjectId,
          'term_label': termLabel.trim(),
          'name': name.trim(),
          'assessment_type': assessmentType.apiValue,
          'assessment_date': assessmentDate,
          'max_marks': maxMarks,
          'pass_marks': passMarks,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherAssessmentSummary.fromJson(res.data!);
    });
  }

  @override
  Future<AssessmentMarksDetail> fetchAssessmentMarks({required String assessmentId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/assessments/$assessmentId/marks',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return AssessmentMarksDetail.fromJson(res.data!);
    });
  }

  @override
  Future<AssessmentMarksDetail> saveAssessmentMarks({
    required String assessmentId,
    required int expectedVersion,
    required List<MarkEntrySubmission> entries,
  }) {
    return _guard(() async {
      final res = await _dio.put<Map<String, dynamic>>(
        '/api/v1/teacher/assessments/$assessmentId/marks',
        data: {
          'expected_version': expectedVersion,
          'entries': entries.map((e) => e.toJson()).toList(growable: false),
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return AssessmentMarksDetail.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherAssessmentSummary> publishAssessment({required String assessmentId}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/assessments/$assessmentId/publish',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherAssessmentSummary.fromJson(res.data!);
    });
  }
}

final teacherAssessmentsRepositoryProvider = Provider<TeacherAssessmentsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioTeacherAssessmentsRepository(bundle.dio);
});
