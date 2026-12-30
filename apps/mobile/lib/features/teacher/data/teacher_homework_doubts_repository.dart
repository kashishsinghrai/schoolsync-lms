// Repository wrapping Teacher homework creation, submission grading, reminders, and doubts APIs.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/homework_doubts_models.dart';

/// Contract for Teacher Homework, Submissions, Reminders, and Student Doubts workflows.
abstract interface class TeacherHomeworkDoubtsRepository {
  Future<List<TeacherHomeworkItem>> fetchSectionHomework({
    required String sectionId,
    String? subjectId,
  });

  Future<TeacherHomeworkItem> createHomework({
    required String sectionId,
    required String subjectId,
    String? topicId,
    required String title,
    required String instructions,
    required DateTime dueAt,
    int? maxMarks,
    HomeworkLifecycleStatus status = HomeworkLifecycleStatus.published,
    List<String> attachmentKeys = const [],
  });

  Future<TeacherHomeworkSubmissionsPage> fetchHomeworkSubmissions({
    required String homeworkId,
  });

  Future<TeacherHomeworkRosterStudent> gradeSubmission({
    required String submissionId,
    String status = 'GRADED',
    int? score,
    String? teacherFeedback,
  });

  Future<DateTime> sendHomeworkReminder({
    required String homeworkId,
    required String studentId,
  });

  Future<List<TeacherDoubtItem>> listTeacherDoubts({
    DoubtThreadStatus? status,
    String? sectionId,
    String? subjectId,
  });

  Future<TeacherDoubtAiDraft> generateDoubtAiDraft({required String threadId});

  Future<TeacherDoubtItem> replyToDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
    bool aiAssistedDraft = false,
    bool markAnswered = true,
  });

  Future<TeacherDoubtItem> resolveDoubt({required String threadId});
}

class DioTeacherHomeworkDoubtsRepository implements TeacherHomeworkDoubtsRepository {
  const DioTeacherHomeworkDoubtsRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<TeacherHomeworkItem>> fetchSectionHomework({
    required String sectionId,
    String? subjectId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/homework',
        queryParameters: {
          'limit': 50,
          'offset': 0,
          'subject_id': ?subjectId,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((item) => TeacherHomeworkItem.fromJson(item as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<TeacherHomeworkItem> createHomework({
    required String sectionId,
    required String subjectId,
    String? topicId,
    required String title,
    required String instructions,
    required DateTime dueAt,
    int? maxMarks,
    HomeworkLifecycleStatus status = HomeworkLifecycleStatus.published,
    List<String> attachmentKeys = const [],
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/homework',
        data: {
          'subject_id': subjectId,
          'topic_id': ?topicId,
          'title': title.trim(),
          'instructions': instructions.trim(),
          'due_at': dueAt.toUtc().toIso8601String(),
          'max_marks': ?maxMarks,
          'status': status.apiValue,
          'attachment_keys': attachmentKeys,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherHomeworkItem.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherHomeworkSubmissionsPage> fetchHomeworkSubmissions({
    required String homeworkId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/homework/$homeworkId/submissions',
        queryParameters: const {'limit': 100, 'offset': 0},
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherHomeworkSubmissionsPage.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherHomeworkRosterStudent> gradeSubmission({
    required String submissionId,
    String status = 'GRADED',
    int? score,
    String? teacherFeedback,
  }) {
    return _guard(() async {
      final feedback = teacherFeedback?.trim();
      final res = await _dio.patch<Map<String, dynamic>>(
        '/api/v1/teacher/homework-submissions/$submissionId/grade',
        data: {
          'status': status,
          'score': ?score,
          if (feedback != null && feedback.isNotEmpty) 'teacher_feedback': feedback,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherHomeworkRosterStudent.fromJson(res.data!);
    });
  }

  @override
  Future<DateTime> sendHomeworkReminder({
    required String homeworkId,
    required String studentId,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/homework/$homeworkId/remind/$studentId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return DateTime.parse(res.data!['reminded_at'] as String);
    });
  }

  @override
  Future<List<TeacherDoubtItem>> listTeacherDoubts({
    DoubtThreadStatus? status,
    String? sectionId,
    String? subjectId,
  }) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/doubts',
        queryParameters: {
          'limit': 50,
          'offset': 0,
          if (status != null) 'status': status.apiValue,
          'section_id': ?sectionId,
          'subject_id': ?subjectId,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((item) => TeacherDoubtItem.fromJson(item as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<TeacherDoubtAiDraft> generateDoubtAiDraft({required String threadId}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/doubts/$threadId/ai-draft',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherDoubtAiDraft.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherDoubtItem> replyToDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
    bool aiAssistedDraft = false,
    bool markAnswered = true,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/doubts/$threadId/reply',
        data: {
          'body': body.trim(),
          'attachment_keys': attachmentKeys,
          'ai_assisted_draft': aiAssistedDraft,
          'mark_answered': markAnswered,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherDoubtItem.fromJson(res.data!);
    });
  }

  @override
  Future<TeacherDoubtItem> resolveDoubt({required String threadId}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/doubts/$threadId/resolve',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherDoubtItem.fromJson(res.data!);
    });
  }
}

final teacherHomeworkDoubtsRepositoryProvider =
    Provider<TeacherHomeworkDoubtsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioTeacherHomeworkDoubtsRepository(bundle.dio);
});
