// Typed Teacher sections, roster, attendance, card scan, and conflict models without student PII.

/// Attendance status recorded strictly on existing AttendanceRecord rows (`NOT_MARKED` omits rows).
enum AttendanceStatus {
  present('PRESENT', 'Present', 'P'),
  absent('ABSENT', 'Absent', 'A'),
  late('LATE', 'Late', 'L'),
  halfDay('HALF_DAY', 'Half Day', 'HD'),
  excused('EXCUSED', 'Excused', 'EX');

  const AttendanceStatus(this.wireValue, this.label, this.shortCode);

  final String wireValue;
  final String label;
  final String shortCode;

  static AttendanceStatus? fromWire(String? value) {
    if (value == null) {
      return null;
    }
    for (final status in AttendanceStatus.values) {
      if (status.wireValue == value) {
        return status;
      }
    }
    return null;
  }
}

/// Source channel recorded for an attendance mark.
enum AttendanceCaptureMode {
  roster('ROSTER', 'Roster'),
  cardScan('CARD_SCAN', 'Card Scan');

  const AttendanceCaptureMode(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static AttendanceCaptureMode? fromWire(String? value) {
    if (value == null) {
      return null;
    }
    for (final mode in AttendanceCaptureMode.values) {
      if (mode.wireValue == value) {
        return mode;
      }
    }
    return null;
  }
}

/// Section daily attendance lifecycle status.
enum AttendanceSessionStatus {
  open('OPEN', 'Open'),
  submitted('SUBMITTED', 'Submitted'),
  locked('LOCKED', 'Locked');

  const AttendanceSessionStatus(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static AttendanceSessionStatus fromWire(String? value) {
    for (final status in AttendanceSessionStatus.values) {
      if (status.wireValue == value) {
        return status;
      }
    }
    return AttendanceSessionStatus.open;
  }
}

/// Parental consent indicator surfaced on teacher roster and attendance rows.
enum AttendanceConsentState {
  granted('GRANTED', 'Consent granted'),
  consentPending('CONSENT_PENDING', 'Consent pending');

  const AttendanceConsentState(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static AttendanceConsentState fromWire(String? value) {
    for (final state in AttendanceConsentState.values) {
      if (state.wireValue == value) {
        return state;
      }
    }
    return AttendanceConsentState.consentPending;
  }
}

/// Teacher role assigned on a section.
enum TeacherAssignmentRole {
  classTeacher('CLASS_TEACHER', 'Class Teacher'),
  coTeacher('CO_TEACHER', 'Co-Teacher');

  const TeacherAssignmentRole(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static TeacherAssignmentRole fromWire(String? value) {
    for (final role in TeacherAssignmentRole.values) {
      if (role.wireValue == value) {
        return role;
      }
    }
    return TeacherAssignmentRole.classTeacher;
  }
}

/// Section metadata assigned to the authenticated teacher (`GET /api/v1/teacher/sections`).
class TeacherSectionSummary {
  const TeacherSectionSummary({
    required this.sectionId,
    required this.schoolId,
    required this.academicYearId,
    required this.academicYearName,
    required this.academicYearStartDate,
    required this.academicYearEndDate,
    required this.academicYearIsCurrent,
    required this.classId,
    required this.className,
    required this.gradeLevel,
    required this.sectionName,
    this.roomLabel,
    this.capacity,
    required this.sectionIsActive,
    required this.assignmentRole,
    required this.assignedAt,
  });

  final String sectionId;
  final String schoolId;
  final String academicYearId;
  final String academicYearName;
  final String academicYearStartDate;
  final String academicYearEndDate;
  final bool academicYearIsCurrent;
  final String classId;
  final String className;
  final int gradeLevel;
  final String sectionName;
  final String? roomLabel;
  final int? capacity;
  final bool sectionIsActive;
  final TeacherAssignmentRole assignmentRole;
  final DateTime assignedAt;

  String get displayName => '$className · $sectionName';

  factory TeacherSectionSummary.fromJson(Map<String, dynamic> json) {
    return TeacherSectionSummary(
      sectionId: json['section_id'] as String,
      schoolId: json['school_id'] as String,
      academicYearId: json['academic_year_id'] as String,
      academicYearName: json['academic_year_name'] as String,
      academicYearStartDate: json['academic_year_start_date'] as String,
      academicYearEndDate: json['academic_year_end_date'] as String,
      academicYearIsCurrent: json['academic_year_is_current'] as bool,
      classId: json['class_id'] as String,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      sectionName: json['section_name'] as String,
      roomLabel: json['room_label'] as String?,
      capacity: (json['capacity'] as num?)?.toInt(),
      sectionIsActive: json['section_is_active'] as bool,
      assignmentRole: TeacherAssignmentRole.fromWire(json['assignment_role'] as String?),
      assignedAt: DateTime.parse(json['assigned_at'] as String),
    );
  }
}

/// Paginated assigned section list response.
class TeacherSectionListResult {
  const TeacherSectionListResult({
    required this.items,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final List<TeacherSectionSummary> items;
  final int total;
  final int limit;
  final int offset;

  factory TeacherSectionListResult.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>? ?? const []);
    return TeacherSectionListResult(
      items: rawItems
          .map((e) => TeacherSectionSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
      total: (json['total'] as num).toInt(),
      limit: (json['limit'] as num).toInt(),
      offset: (json['offset'] as num).toInt(),
    );
  }
}

/// Academic-only student roster item without email or phone PII (`TeacherRosterStudentItem`).
class TeacherRosterStudent {
  const TeacherRosterStudent({
    required this.studentId,
    required this.enrolmentId,
    required this.fullName,
    required this.admissionNumber,
    required this.studentCardCode,
    this.rollNumber,
    required this.enrolmentStatus,
    required this.startDate,
    this.endDate,
    required this.activated,
    required this.consentState,
    required this.attendanceCardGranted,
  });

  final String studentId;
  final String enrolmentId;
  final String fullName;
  final String admissionNumber;
  final String studentCardCode;
  final int? rollNumber;
  final String enrolmentStatus;
  final String startDate;
  final String? endDate;
  final bool activated;
  final AttendanceConsentState consentState;
  final bool attendanceCardGranted;

  factory TeacherRosterStudent.fromJson(Map<String, dynamic> json) {
    return TeacherRosterStudent(
      studentId: json['student_id'] as String,
      enrolmentId: json['enrolment_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      rollNumber: (json['roll_number'] as num?)?.toInt(),
      enrolmentStatus: json['enrolment_status'] as String,
      startDate: json['start_date'] as String,
      endDate: json['end_date'] as String?,
      activated: json['activated'] as bool,
      consentState: AttendanceConsentState.fromWire(json['consent_state'] as String?),
      attendanceCardGranted: json['attendance_card_granted'] as bool,
    );
  }
}

/// Paginated date-effective roster for a section (`TeacherSectionRosterResponse`).
class TeacherSectionRosterResult {
  const TeacherSectionRosterResult({
    required this.sectionId,
    required this.sectionName,
    required this.classId,
    required this.className,
    required this.gradeLevel,
    required this.academicYearId,
    required this.academicYearName,
    required this.effectiveDate,
    required this.items,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final String sectionId;
  final String sectionName;
  final String classId;
  final String className;
  final int gradeLevel;
  final String academicYearId;
  final String academicYearName;
  final String effectiveDate;
  final List<TeacherRosterStudent> items;
  final int total;
  final int limit;
  final int offset;

  factory TeacherSectionRosterResult.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>? ?? const []);
    return TeacherSectionRosterResult(
      sectionId: json['section_id'] as String,
      sectionName: json['section_name'] as String,
      classId: json['class_id'] as String,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      academicYearId: json['academic_year_id'] as String,
      academicYearName: json['academic_year_name'] as String,
      effectiveDate: json['effective_date'] as String,
      items: rawItems
          .map((e) => TeacherRosterStudent.fromJson(e as Map<String, dynamic>))
          .toList(),
      total: (json['total'] as num).toInt(),
      limit: (json['limit'] as num).toInt(),
      offset: (json['offset'] as num).toInt(),
    );
  }
}

/// Daily summary counters explicitly distinguishing `notMarkedCount` from `absentCount`.
class AttendanceSummaryCounts {
  const AttendanceSummaryCounts({
    this.totalStudents = 0,
    this.markedCount = 0,
    this.notMarkedCount = 0,
    this.presentCount = 0,
    this.absentCount = 0,
    this.lateCount = 0,
    this.halfDayCount = 0,
    this.excusedCount = 0,
    this.consentPendingCount = 0,
  });

  final int totalStudents;
  final int markedCount;
  final int notMarkedCount;
  final int presentCount;
  final int absentCount;
  final int lateCount;
  final int halfDayCount;
  final int excusedCount;
  final int consentPendingCount;

  factory AttendanceSummaryCounts.fromJson(Map<String, dynamic> json) {
    return AttendanceSummaryCounts(
      totalStudents: (json['total_students'] as num?)?.toInt() ?? 0,
      markedCount: (json['marked_count'] as num?)?.toInt() ?? 0,
      notMarkedCount: (json['not_marked_count'] as num?)?.toInt() ?? 0,
      presentCount: (json['present_count'] as num?)?.toInt() ?? 0,
      absentCount: (json['absent_count'] as num?)?.toInt() ?? 0,
      lateCount: (json['late_count'] as num?)?.toInt() ?? 0,
      halfDayCount: (json['half_day_count'] as num?)?.toInt() ?? 0,
      excusedCount: (json['excused_count'] as num?)?.toInt() ?? 0,
      consentPendingCount: (json['consent_pending_count'] as num?)?.toInt() ?? 0,
    );
  }
}

/// Single student attendance entry (`AttendanceEntryItem`); contains zero email or phone PII.
class AttendanceEntry {
  const AttendanceEntry({
    required this.markingStatus,
    this.recordId,
    required this.studentId,
    required this.enrolmentId,
    required this.fullName,
    required this.admissionNumber,
    required this.studentCardCode,
    this.rollNumber,
    required this.enrolmentStatus,
    this.status,
    this.captureMode,
    required this.consentState,
    required this.attendanceCardGranted,
    this.remarks,
    this.lateMarkReason,
    this.markedAt,
    this.correctedAt,
    this.correctionReason,
    this.version,
  });

  /// `"MARKED"` when an AttendanceRecord row exists, or `"NOT_MARKED"` when unrecorded.
  final String markingStatus;
  final String? recordId;
  final String studentId;
  final String enrolmentId;
  final String fullName;
  final String admissionNumber;
  final String studentCardCode;
  final int? rollNumber;
  final String enrolmentStatus;
  final AttendanceStatus? status;
  final AttendanceCaptureMode? captureMode;
  final AttendanceConsentState consentState;
  final bool attendanceCardGranted;
  final String? remarks;
  final String? lateMarkReason;
  final DateTime? markedAt;
  final DateTime? correctedAt;
  final String? correctionReason;
  final int? version;

  bool get isMarked => markingStatus == 'MARKED' && recordId != null;

  factory AttendanceEntry.fromJson(Map<String, dynamic> json) {
    final markedAtRaw = json['marked_at'] as String?;
    final correctedAtRaw = json['corrected_at'] as String?;
    return AttendanceEntry(
      markingStatus: json['marking_status'] as String,
      recordId: json['record_id'] as String?,
      studentId: json['student_id'] as String,
      enrolmentId: json['enrolment_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      rollNumber: (json['roll_number'] as num?)?.toInt(),
      enrolmentStatus: json['enrolment_status'] as String,
      status: AttendanceStatus.fromWire(json['status'] as String?),
      captureMode: AttendanceCaptureMode.fromWire(json['capture_mode'] as String?),
      consentState: AttendanceConsentState.fromWire(json['consent_state'] as String?),
      attendanceCardGranted: (json['attendance_card_granted'] as bool?) ?? false,
      remarks: json['remarks'] as String?,
      lateMarkReason: json['late_mark_reason'] as String?,
      markedAt: markedAtRaw != null ? DateTime.parse(markedAtRaw) : null,
      correctedAt: correctedAtRaw != null ? DateTime.parse(correctedAtRaw) : null,
      correctionReason: json['correction_reason'] as String?,
      version: (json['version'] as num?)?.toInt(),
    );
  }
}

/// Complete section daily attendance response (`SectionAttendanceResponse`).
class SectionAttendanceSheet {
  const SectionAttendanceSheet({
    this.sessionId,
    required this.schoolId,
    required this.academicYearId,
    required this.academicYearName,
    required this.sectionId,
    required this.sectionName,
    required this.classId,
    required this.className,
    required this.gradeLevel,
    required this.attendanceDate,
    required this.sessionStatus,
    required this.sessionVersion,
    required this.pastTeacherCutoff,
    required this.teacherEditDeadlineAt,
    required this.summary,
    required this.entries,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final String? sessionId;
  final String schoolId;
  final String academicYearId;
  final String academicYearName;
  final String sectionId;
  final String sectionName;
  final String classId;
  final String className;
  final int gradeLevel;
  final String attendanceDate;
  final AttendanceSessionStatus sessionStatus;
  final int sessionVersion;
  final bool pastTeacherCutoff;
  final DateTime teacherEditDeadlineAt;
  final AttendanceSummaryCounts summary;
  final List<AttendanceEntry> entries;
  final int total;
  final int limit;
  final int offset;

  bool get isReadOnlyForTeacher =>
      sessionStatus == AttendanceSessionStatus.locked || pastTeacherCutoff;

  String get displayTitle => '$className · $sectionName';

  factory SectionAttendanceSheet.fromJson(Map<String, dynamic> json) {
    final rawEntries = (json['entries'] as List<dynamic>? ?? const []);
    return SectionAttendanceSheet(
      sessionId: json['session_id'] as String?,
      schoolId: json['school_id'] as String,
      academicYearId: json['academic_year_id'] as String,
      academicYearName: json['academic_year_name'] as String,
      sectionId: json['section_id'] as String,
      sectionName: json['section_name'] as String,
      classId: json['class_id'] as String,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      attendanceDate: json['attendance_date'] as String,
      sessionStatus: AttendanceSessionStatus.fromWire(json['session_status'] as String?),
      sessionVersion: (json['session_version'] as num).toInt(),
      pastTeacherCutoff: json['past_teacher_cutoff'] as bool,
      teacherEditDeadlineAt: DateTime.parse(json['teacher_edit_deadline_at'] as String),
      summary: AttendanceSummaryCounts.fromJson(json['summary'] as Map<String, dynamic>),
      entries: rawEntries
          .map((e) => AttendanceEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
      total: (json['total'] as num).toInt(),
      limit: (json['limit'] as num).toInt(),
      offset: (json['offset'] as num).toInt(),
    );
  }
}

/// Server record returned by card scan and individual correction endpoints.
class AttendanceRecordResult {
  const AttendanceRecordResult({
    required this.id,
    required this.schoolId,
    required this.sessionId,
    required this.sectionId,
    required this.studentId,
    required this.attendanceDate,
    required this.status,
    required this.captureMode,
    required this.consentState,
    this.remarks,
    this.lateMarkReason,
    required this.markedAt,
    this.correctedAt,
    this.correctionReason,
    required this.version,
    required this.sessionStatus,
    required this.sessionVersion,
    required this.idempotentReplay,
  });

  final String id;
  final String schoolId;
  final String sessionId;
  final String sectionId;
  final String studentId;
  final String attendanceDate;
  final AttendanceStatus status;
  final AttendanceCaptureMode captureMode;
  final AttendanceConsentState consentState;
  final String? remarks;
  final String? lateMarkReason;
  final DateTime markedAt;
  final DateTime? correctedAt;
  final String? correctionReason;
  final int version;
  final AttendanceSessionStatus sessionStatus;
  final int sessionVersion;
  final bool idempotentReplay;

  factory AttendanceRecordResult.fromJson(Map<String, dynamic> json) {
    final correctedRaw = json['corrected_at'] as String?;
    return AttendanceRecordResult(
      id: json['id'] as String,
      schoolId: json['school_id'] as String,
      sessionId: json['session_id'] as String,
      sectionId: json['section_id'] as String,
      studentId: json['student_id'] as String,
      attendanceDate: json['attendance_date'] as String,
      status: AttendanceStatus.fromWire(json['status'] as String?) ?? AttendanceStatus.present,
      captureMode:
          AttendanceCaptureMode.fromWire(json['capture_mode'] as String?) ?? AttendanceCaptureMode.roster,
      consentState: AttendanceConsentState.fromWire(json['consent_state'] as String?),
      remarks: json['remarks'] as String?,
      lateMarkReason: json['late_mark_reason'] as String?,
      markedAt: DateTime.parse(json['marked_at'] as String),
      correctedAt: correctedRaw != null ? DateTime.parse(correctedRaw) : null,
      correctionReason: json['correction_reason'] as String?,
      version: (json['version'] as num).toInt(),
      sessionStatus: AttendanceSessionStatus.fromWire(json['session_status'] as String?),
      sessionVersion: (json['session_version'] as num).toInt(),
      idempotentReplay: (json['idempotent_replay'] as bool?) ?? false,
    );
  }
}

/// Single conflicting student record returned inside `409 ATTENDANCE_CONFLICT`.
class AttendanceConflictItem {
  const AttendanceConflictItem({
    required this.studentId,
    required this.existingRecordId,
    required this.existingSectionId,
    required this.existingStatus,
    required this.existingVersion,
    required this.requestedStatus,
  });

  final String studentId;
  final String existingRecordId;
  final String existingSectionId;
  final AttendanceStatus existingStatus;
  final int existingVersion;
  final AttendanceStatus requestedStatus;

  factory AttendanceConflictItem.fromJson(Map<String, dynamic> json) {
    return AttendanceConflictItem(
      studentId: json['student_id'] as String,
      existingRecordId: json['existing_record_id'] as String,
      existingSectionId: json['existing_section_id'] as String,
      existingStatus:
          AttendanceStatus.fromWire(json['existing_status'] as String?) ?? AttendanceStatus.present,
      existingVersion: (json['existing_version'] as num).toInt(),
      requestedStatus:
          AttendanceStatus.fromWire(json['requested_status'] as String?) ?? AttendanceStatus.present,
    );
  }

  /// Extracts structured conflict items cleanly from a server 409 error payload.
  static List<AttendanceConflictItem> listFromErrorDetails(dynamic details) {
    if (details is! Map) {
      return const [];
    }
    final raw = details['conflicts'];
    if (raw is! List) {
      return const [];
    }
    final parsed = <AttendanceConflictItem>[];
    for (final item in raw) {
      if (item is Map<String, dynamic>) {
        parsed.add(AttendanceConflictItem.fromJson(item));
      } else if (item is Map) {
        parsed.add(AttendanceConflictItem.fromJson(Map<String, dynamic>.from(item)));
      }
    }
    return parsed;
  }
}

/// Single student selection sent inside [RosterSavePayload].
class RosterEntryPayload {
  const RosterEntryPayload({
    required this.studentId,
    required this.status,
    this.remarks,
  });

  final String studentId;
  final AttendanceStatus status;
  final String? remarks;

  Map<String, dynamic> toJson() {
    final trimmed = remarks?.trim();
    return {
      'student_id': studentId,
      'status': status.wireValue,
      if (trimmed != null && trimmed.isNotEmpty) 'remarks': trimmed,
    };
  }
}

/// Atomic batch roster payload (`POST /api/v1/teacher/sections/{section_id}/attendance/roster`).
class RosterSavePayload {
  const RosterSavePayload({
    required this.attendanceDate,
    required this.submit,
    required this.clientRequestId,
    required this.entries,
  });

  final String attendanceDate;
  final bool submit;
  final String clientRequestId;
  final List<RosterEntryPayload> entries;

  Map<String, dynamic> toJson() => {
        'attendance_date': attendanceDate,
        'submit': submit,
        'client_request_id': clientRequestId,
        'entries': entries.map((e) => e.toJson()).toList(),
      };
}

/// Card scan attendance request (`POST /api/v1/teacher/sections/{section_id}/attendance/card-scan`).
class CardScanPayload {
  const CardScanPayload({
    required this.studentCardCode,
    this.attendanceDate,
    this.status = AttendanceStatus.present,
  });

  final String studentCardCode;
  final String? attendanceDate;
  final AttendanceStatus status;

  Map<String, dynamic> toJson() => {
        'student_card_code': studentCardCode.trim().toUpperCase(),
        if (attendanceDate != null) 'attendance_date': attendanceDate,
        'status': status == AttendanceStatus.late ? 'LATE' : 'PRESENT',
      };
}

/// Audited record correction payload (`PATCH /api/v1/teacher/attendance/records/{record_id}`).
class CorrectAttendancePayload {
  const CorrectAttendancePayload({
    required this.status,
    this.remarks,
    required this.correctionReason,
    this.expectedVersion,
  });

  final AttendanceStatus status;
  final String? remarks;
  final String correctionReason;
  final int? expectedVersion;

  Map<String, dynamic> toJson() {
    final trimmedRemarks = remarks?.trim();
    return {
      'status': status.wireValue,
      if (trimmedRemarks != null && trimmedRemarks.isNotEmpty) 'remarks': trimmedRemarks,
      'correction_reason': correctionReason.trim(),
      if (expectedVersion != null) 'expected_version': expectedVersion,
    };
  }
}
