// Repository implementing Teacher assigned sections, roster fetch, batch marking, card scan, and corrections.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/teacher_models.dart';

/// Contract for all Teacher section and daily attendance operations.
abstract interface class TeacherRepository {
  /// Returns paginated assigned sections for the authenticated teacher.
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  });

  /// Fetches date-effective student roster for an assigned section.
  Future<TeacherSectionRosterResult> fetchSectionRoster({
    required String sectionId,
    String? attendanceDate,
    int limit = 100,
    int offset = 0,
  });

  /// Fetches complete section attendance sheet across pagination boundaries.
  Future<SectionAttendanceSheet> fetchSectionAttendance({
    required String sectionId,
    String? attendanceDate,
  });

  /// Saves partial roster progress (`submit: false`) or finalizes class (`submit: true`).
  Future<SectionAttendanceSheet> saveRosterAttendance({
    required String sectionId,
    required RosterSavePayload payload,
  });

  /// Records PRESENT or LATE attendance using a student attendance card code.
  Future<AttendanceRecordResult> scanCard({
    required String sectionId,
    required CardScanPayload payload,
  });

  /// Updates an unlocked pre-cutoff attendance record with mandatory reason and version check.
  Future<AttendanceRecordResult> correctRecord({
    required String recordId,
    required CorrectAttendancePayload payload,
  });
}

/// Dio HTTP implementation targeting `/api/v1/teacher/*` endpoints.
class DioTeacherRepository implements TeacherRepository {
  const DioTeacherRepository(this._dio);

  final Dio _dio;

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<TeacherSectionListResult> listSections({
    String? academicYearId,
    int limit = 100,
    int offset = 0,
  }) {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/sections',
        queryParameters: {
          'academic_year_id': ?academicYearId,
          'limit': limit,
          'offset': offset,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherSectionListResult.fromJson(response.data!);
    });
  }

  @override
  Future<TeacherSectionRosterResult> fetchSectionRoster({
    required String sectionId,
    String? attendanceDate,
    int limit = 100,
    int offset = 0,
  }) {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/roster',
        queryParameters: {
          'attendance_date': ?attendanceDate,
          'limit': limit,
          'offset': offset,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TeacherSectionRosterResult.fromJson(response.data!);
    });
  }

  @override
  Future<SectionAttendanceSheet> fetchSectionAttendance({
    required String sectionId,
    String? attendanceDate,
  }) {
    return _guard(() async {
      const pageLimit = 200;
      final firstResp = await _dio.get<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/attendance',
        queryParameters: {
          'attendance_date': ?attendanceDate,
          'limit': pageLimit,
          'offset': 0,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      final firstSheet = SectionAttendanceSheet.fromJson(firstResp.data!);
      if (firstSheet.entries.length >= firstSheet.total) {
        return firstSheet;
      }

      // Fetch any remaining pages cleanly so large sections never miss unmarked students.
      final combined = List<AttendanceEntry>.from(firstSheet.entries);
      var offset = combined.length;
      while (offset < firstSheet.total) {
        final nextResp = await _dio.get<Map<String, dynamic>>(
          '/api/v1/teacher/sections/$sectionId/attendance',
          queryParameters: {
            'attendance_date': ?attendanceDate,
            'limit': pageLimit,
            'offset': offset,
          },
          options: Options(extra: const {'requiresAuth': true}),
        );
        final nextSheet = SectionAttendanceSheet.fromJson(nextResp.data!);
        if (nextSheet.entries.isEmpty) {
          break;
        }
        combined.addAll(nextSheet.entries);
        offset += nextSheet.entries.length;
      }

      return SectionAttendanceSheet(
        sessionId: firstSheet.sessionId,
        schoolId: firstSheet.schoolId,
        academicYearId: firstSheet.academicYearId,
        academicYearName: firstSheet.academicYearName,
        sectionId: firstSheet.sectionId,
        sectionName: firstSheet.sectionName,
        classId: firstSheet.classId,
        className: firstSheet.className,
        gradeLevel: firstSheet.gradeLevel,
        attendanceDate: firstSheet.attendanceDate,
        sessionStatus: firstSheet.sessionStatus,
        sessionVersion: firstSheet.sessionVersion,
        pastTeacherCutoff: firstSheet.pastTeacherCutoff,
        teacherEditDeadlineAt: firstSheet.teacherEditDeadlineAt,
        summary: firstSheet.summary,
        entries: combined,
        total: firstSheet.total,
        limit: combined.length,
        offset: 0,
      );
    });
  }

  @override
  Future<SectionAttendanceSheet> saveRosterAttendance({
    required String sectionId,
    required RosterSavePayload payload,
  }) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/attendance/roster',
        queryParameters: const {'limit': 200, 'offset': 0},
        data: payload.toJson(),
        options: Options(extra: const {'requiresAuth': true}),
      );
      return SectionAttendanceSheet.fromJson(response.data!);
    });
  }

  @override
  Future<AttendanceRecordResult> scanCard({
    required String sectionId,
    required CardScanPayload payload,
  }) {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/v1/teacher/sections/$sectionId/attendance/card-scan',
        data: payload.toJson(),
        // Target student consent/inactive 403 must surface inline instead of wiping teacher session.
        options: Options(
          extra: const {
            'requiresAuth': true,
            'targetStudentScoped403': true,
          },
        ),
      );
      return AttendanceRecordResult.fromJson(response.data!);
    });
  }

  @override
  Future<AttendanceRecordResult> correctRecord({
    required String recordId,
    required CorrectAttendancePayload payload,
  }) {
    return _guard(() async {
      final response = await _dio.patch<Map<String, dynamic>>(
        '/api/v1/teacher/attendance/records/$recordId',
        data: payload.toJson(),
        options: Options(extra: const {'requiresAuth': true}),
      );
      return AttendanceRecordResult.fromJson(response.data!);
    });
  }
}

final teacherRepositoryProvider = Provider<TeacherRepository>((ref) {
  return DioTeacherRepository(ref.watch(apiClientBundleProvider).dio);
});
