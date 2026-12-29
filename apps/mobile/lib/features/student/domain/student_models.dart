// Typed Student self-attendance response model strictly excluding staff IDs and internal notes.

import '../../../shared/models/personal_attendance.dart';

/// Paginated self-attendance report returned by `GET /api/v1/student/attendance`.
class StudentSelfAttendanceReport {
  const StudentSelfAttendanceReport({
    required this.studentId,
    required this.fullName,
    required this.admissionNumber,
    required this.studentCardCode,
    this.gradeLevel,
    required this.schoolTimezone,
    required this.fromDate,
    required this.toDate,
    required this.summary,
    required this.items,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final String studentId;
  final String fullName;
  final String admissionNumber;
  final String studentCardCode;
  final int? gradeLevel;
  final String schoolTimezone;
  final String fromDate;
  final String toDate;
  final PersonalAttendanceSummary summary;
  final List<PersonalAttendanceEntry> items;
  final int total;
  final int limit;
  final int offset;

  factory StudentSelfAttendanceReport.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return StudentSelfAttendanceReport(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      gradeLevel: (json['grade_level'] as num?)?.toInt(),
      schoolTimezone: json['school_timezone'] as String,
      fromDate: json['from_date'] as String,
      toDate: json['to_date'] as String,
      summary: PersonalAttendanceSummary.fromJson(
        json['summary'] as Map<String, dynamic>,
      ),
      items: rawItems
          .map((item) => PersonalAttendanceEntry.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      total: (json['total'] as num?)?.toInt() ?? 0,
      limit: (json['limit'] as num?)?.toInt() ?? 31,
      offset: (json['offset'] as num?)?.toInt() ?? 0,
    );
  }

  @override
  String toString() => 'StudentSelfAttendanceReport(studentId: $studentId, total: $total)';
}
