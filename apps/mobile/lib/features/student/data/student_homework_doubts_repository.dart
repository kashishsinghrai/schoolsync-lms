// Repository wrapping consent-gated Student Homework submission and Ask-a-Doubt endpoints.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../../teacher/domain/homework_doubts_models.dart';
import '../domain/student_homework_doubts_models.dart';

abstract interface class StudentHomeworkDoubtsRepository {
  Future<List<StudentSectionSubject>> fetchSubjects();

  Future<List<StudentHomeworkTask>> fetchHomework({String? subjectId});

  Future<StudentHomeworkSubmissionView> submitHomework({
    required String homeworkId,
    String? submissionText,
    List<String> attachmentKeys = const [],
  });

  Future<List<StudentDoubtSummary>> listDoubts({DoubtThreadStatus? status});

  Future<StudentDoubtDetail> fetchDoubtDetail({required String threadId});

  Future<StudentDoubtDetail> createDoubt({
    required String subjectId,
    String? chapterId,
    String? topicId,
    required String title,
    required String body,
    List<String> attachmentKeys = const [],
  });

  Future<StudentDoubtDetail> replyDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
  });

  Future<StudentDoubtDetail> resolveDoubt({required String threadId});
}

class DioStudentHomeworkDoubtsRepository implements StudentHomeworkDoubtsRepository {
  const DioStudentHomeworkDoubtsRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<List<StudentSectionSubject>> fetchSubjects() {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/subjects',
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentSectionSubject.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<List<StudentHomeworkTask>> fetchHomework({String? subjectId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/homework',
        queryParameters: {
          'limit': 50,
          'offset': 0,
          'subject_id': ?subjectId,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentHomeworkTask.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<StudentHomeworkSubmissionView> submitHomework({
    required String homeworkId,
    String? submissionText,
    List<String> attachmentKeys = const [],
  }) {
    return _guard(() async {
      final cleaned = submissionText?.trim();
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/homework/$homeworkId/submit',
        data: {
          if (cleaned != null && cleaned.isNotEmpty) 'submission_text': cleaned,
          'attachment_keys': attachmentKeys,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentHomeworkSubmissionView.fromJson(
        res.data!['submission'] as Map<String, dynamic>,
      );
    });
  }

  @override
  Future<List<StudentDoubtSummary>> listDoubts({DoubtThreadStatus? status}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/doubts',
        queryParameters: {
          'limit': 50,
          'offset': 0,
          if (status != null) 'status': status.apiValue,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      final raw = res.data!['items'] as List<dynamic>? ?? const [];
      return raw
          .map((e) => StudentDoubtSummary.fromJson(e as Map<String, dynamic>))
          .toList(growable: false);
    });
  }

  @override
  Future<StudentDoubtDetail> fetchDoubtDetail({required String threadId}) {
    return _guard(() async {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/student/doubts/$threadId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentDoubtDetail.fromJson(res.data!);
    });
  }

  @override
  Future<StudentDoubtDetail> createDoubt({
    required String subjectId,
    String? chapterId,
    String? topicId,
    required String title,
    required String body,
    List<String> attachmentKeys = const [],
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/doubts',
        data: {
          'subject_id': subjectId,
          'chapter_id': ?chapterId,
          'topic_id': ?topicId,
          'title': title.trim(),
          'body': body.trim(),
          'attachment_keys': attachmentKeys,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentDoubtDetail.fromJson(res.data!);
    });
  }

  @override
  Future<StudentDoubtDetail> replyDoubt({
    required String threadId,
    required String body,
    List<String> attachmentKeys = const [],
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/doubts/$threadId/reply',
        data: {
          'body': body.trim(),
          'attachment_keys': attachmentKeys,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentDoubtDetail.fromJson(res.data!);
    });
  }

  @override
  Future<StudentDoubtDetail> resolveDoubt({required String threadId}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/student/doubts/$threadId/resolve',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return StudentDoubtDetail.fromJson(res.data!);
    });
  }
}

final studentHomeworkDoubtsRepositoryProvider =
    Provider<StudentHomeworkDoubtsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioStudentHomeworkDoubtsRepository(bundle.dio);
});
