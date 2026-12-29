// Repository wrapping Teacher syllabus plan, taught marking, notes, AI draft, and resources APIs.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/syllabus_models.dart';

/// Contract for Teacher syllabus planning and Lesson Page workflows.
abstract interface class TeacherSyllabusRepository {
  Future<List<TeacherSyllabusAssignment>> listAssignments();

  Future<TeacherSyllabusPlan> fetchSectionSyllabus({
    required String sectionId,
    String? subjectId,
  });

  Future<SyllabusTopicSummary> markTopicTaught({
    required String topicId,
    String? taughtDate,
    int periodsSpent = 1,
  });

  Future<SyllabusTopicSummary> updateTopicNotes({
    required String topicId,
    String? summaryNotes,
    bool? summaryShared,
  });

  Future<LessonAISummaryDraft> draftAiSummary({
    required String topicId,
    String rawOutline = '',
  });

  Future<List<LearningResourceItem>> fetchChapterResources({
    required String chapterId,
  });

  Future<LearningResourceItem> updateResourceStatus({
    required String resourceId,
    required ResourceApprovalState status,
  });

  Future<LessonCheckSummary> fetchTopicLessonChecks({
    required String topicId,
  });
}

class DioTeacherSyllabusRepository implements TeacherSyllabusRepository {
  const DioTeacherSyllabusRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<TeacherSyllabusAssignment>> listAssignments() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/syllabus/assignments',
        queryParameters: const {'limit': 100, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((item) => TeacherSyllabusAssignment.fromJson(item as Map<String, dynamic>))
          .toList();
    });
  }

  @override
  Future<TeacherSyllabusPlan> fetchSectionSyllabus({
    required String sectionId,
    String? subjectId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/syllabus',
        queryParameters: {
          'subject_id': ?subjectId,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherSyllabusPlan.fromJson(res.data!);
    });
  }

  @override
  Future<SyllabusTopicSummary> markTopicTaught({
    required String topicId,
    String? taughtDate,
    int periodsSpent = 1,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/topics/$topicId/mark-taught',
        data: {
          'taught_date': ?taughtDate,
          'periods_spent': periodsSpent,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return SyllabusTopicSummary.fromJson(res.data!);
    });
  }

  @override
  Future<SyllabusTopicSummary> updateTopicNotes({
    required String topicId,
    String? summaryNotes,
    bool? summaryShared,
  }) {
    return _guard(() async {
      final payload = <String, dynamic>{};
      if (summaryNotes != null) {
        payload['summary_notes'] = summaryNotes;
      }
      if (summaryShared != null) {
        payload['summary_shared'] = summaryShared;
      }
      final res = await _dio.patch<Map<String, dynamic>>(
        '/api/v1/teacher/topics/$topicId/notes',
        data: payload,
        options: Options(extra: const {'requiresAuth': true}),
      );
      return SyllabusTopicSummary.fromJson(res.data!);
    });
  }

  @override
  Future<LessonAISummaryDraft> draftAiSummary({
    required String topicId,
    String rawOutline = '',
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/topics/$topicId/ai-summary',
        data: {'raw_outline': rawOutline},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return LessonAISummaryDraft.fromJson(res.data!);
    });
  }

  @override
  Future<List<LearningResourceItem>> fetchChapterResources({
    required String chapterId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/chapters/$chapterId/resources',
        queryParameters: const {'limit': 50, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((item) => LearningResourceItem.fromJson(item as Map<String, dynamic>))
          .toList();
    });
  }

  @override
  Future<LearningResourceItem> updateResourceStatus({
    required String resourceId,
    required ResourceApprovalState status,
  }) {
    return _guard(() async {
      final res = await _dio.patch<Map<String, dynamic>>(
        '/api/v1/teacher/resources/$resourceId',
        data: {'approval_status': status.apiValue},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return LearningResourceItem.fromJson(res.data!);
    });
  }

  @override
  Future<LessonCheckSummary> fetchTopicLessonChecks({
    required String topicId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/topics/$topicId/lesson-checks',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return LessonCheckSummary.fromJson(res.data!);
    });
  }
}

final teacherSyllabusRepositoryProvider = Provider<TeacherSyllabusRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioTeacherSyllabusRepository(bundle.dio);
});
