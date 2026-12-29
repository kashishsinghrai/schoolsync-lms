// Typed models for Parent portal child listing, attendance history, consents, and reset slips.

import '../../../shared/models/personal_attendance.dart';

/// Actively linked child summary returned by `GET /api/v1/parent/children`.
class ParentChild {
  const ParentChild({
    required this.studentId,
    required this.fullName,
    required this.admissionNumber,
    required this.studentCardCode,
    this.gradeLevel,
    required this.activated,
    required this.relationshipType,
    required this.consentSummary,
  });

  final String studentId;
  final String fullName;
  final String admissionNumber;
  final String studentCardCode;
  final int? gradeLevel;
  final bool activated;
  final String relationshipType;
  final ConsentSummary consentSummary;

  /// Human-readable relationship label avoiding raw uppercase database codes in UI.
  String get relationshipLabel => switch (relationshipType) {
        'MOTHER' => 'Mother',
        'FATHER' => 'Father',
        'GUARDIAN' => 'Guardian',
        'LEGAL_GUARDIAN' => 'Legal guardian',
        'GRANDPARENT' => 'Grandparent',
        _ => 'Parent / Guardian',
      };

  /// Compact display summary for child selectors.
  String get subtitleLabel {
    final grade = gradeLevel != null ? 'Grade $gradeLevel · ' : '';
    return '$grade$admissionNumber';
  }

  ParentChild copyWith({ConsentSummary? consentSummary, bool? activated}) {
    return ParentChild(
      studentId: studentId,
      fullName: fullName,
      admissionNumber: admissionNumber,
      studentCardCode: studentCardCode,
      gradeLevel: gradeLevel,
      activated: activated ?? this.activated,
      relationshipType: relationshipType,
      consentSummary: consentSummary ?? this.consentSummary,
    );
  }

  factory ParentChild.fromJson(Map<String, dynamic> json) {
    return ParentChild(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      gradeLevel: (json['grade_level'] as num?)?.toInt(),
      activated: (json['activated'] as bool?) ?? false,
      relationshipType: json['relationship_type'] as String,
      consentSummary: ConsentSummary.fromJson(
        json['consent_summary'] as Map<String, dynamic>,
      ),
    );
  }

  @override
  String toString() => 'ParentChild(studentId: $studentId, activated: $activated)';
}

/// Paginated response from `GET /api/v1/parent/children`.
class ParentChildrenPage {
  const ParentChildrenPage({
    required this.children,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final List<ParentChild> children;
  final int total;
  final int limit;
  final int offset;

  factory ParentChildrenPage.fromJson(Map<String, dynamic> json) {
    final rawList = (json['children'] as List<dynamic>?) ?? const [];
    return ParentChildrenPage(
      children: rawList
          .map((item) => ParentChild.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      total: (json['total'] as num?)?.toInt() ?? 0,
      limit: (json['limit'] as num?)?.toInt() ?? 20,
      offset: (json['offset'] as num?)?.toInt() ?? 0,
    );
  }
}

/// Paginated child attendance window returned by `GET /api/v1/parent/children/{id}/attendance`.
class ParentChildAttendanceReport {
  const ParentChildAttendanceReport({
    required this.studentId,
    required this.fullName,
    required this.admissionNumber,
    required this.studentCardCode,
    this.gradeLevel,
    required this.schoolTimezone,
    required this.fromDate,
    required this.toDate,
    required this.consentSummary,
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
  final ConsentSummary consentSummary;
  final PersonalAttendanceSummary summary;
  final List<PersonalAttendanceEntry> items;
  final int total;
  final int limit;
  final int offset;

  factory ParentChildAttendanceReport.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return ParentChildAttendanceReport(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      gradeLevel: (json['grade_level'] as num?)?.toInt(),
      schoolTimezone: json['school_timezone'] as String,
      fromDate: json['from_date'] as String,
      toDate: json['to_date'] as String,
      consentSummary: ConsentSummary.fromJson(
        json['consent_summary'] as Map<String, dynamic>,
      ),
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
  String toString() =>
      'ParentChildAttendanceReport(studentId: $studentId, total: $total)';
}

/// Immutable append-only row from `parent_consents` visible for the caller parent.
class ConsentRecord {
  const ConsentRecord({
    required this.id,
    required this.schoolId,
    required this.parentId,
    required this.studentId,
    required this.consentType,
    required this.consentVersion,
    required this.status,
    required this.capturedVia,
    required this.recordedById,
    this.notes,
    required this.createdAt,
  });

  final String id;
  final String schoolId;
  final String parentId;
  final String studentId;
  final ConsentType consentType;
  final String consentVersion;
  final ConsentStatus status;
  final ConsentCaptureChannel capturedVia;
  final String recordedById;
  final String? notes;
  final DateTime createdAt;

  factory ConsentRecord.fromJson(Map<String, dynamic> json) {
    return ConsentRecord(
      id: json['id'] as String,
      schoolId: json['school_id'] as String,
      parentId: json['parent_id'] as String,
      studentId: json['student_id'] as String,
      consentType: ConsentType.fromWire(json['consent_type'] as String?),
      consentVersion: json['consent_version'] as String,
      status: ConsentStatus.fromWire(json['status'] as String?),
      capturedVia: ConsentCaptureChannel.fromWire(json['captured_via'] as String?),
      recordedById: json['recorded_by_id'] as String,
      notes: json['notes'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
    );
  }

  @override
  String toString() =>
      'ConsentRecord(id: $id, type: ${consentType.wireValue}, status: ${status.wireValue})';
}

/// Caller parent's consent history paired with the aggregate effective consent summary.
class ConsentHistoryReport {
  const ConsentHistoryReport({
    required this.studentId,
    required this.summary,
    required this.records,
  });

  final String studentId;
  final ConsentSummary summary;
  final List<ConsentRecord> records;

  factory ConsentHistoryReport.fromJson(Map<String, dynamic> json) {
    final rawRecords = (json['records'] as List<dynamic>?) ?? const [];
    return ConsentHistoryReport(
      studentId: json['student_id'] as String,
      summary: ConsentSummary.fromJson(json['summary'] as Map<String, dynamic>),
      records: rawRecords
          .map((item) => ConsentRecord.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

/// Response returned after appending a parent consent decision (`POST .../consents`).
class ConsentWriteResult {
  const ConsentWriteResult({
    required this.record,
    required this.summary,
  });

  final ConsentRecord record;
  final ConsentSummary summary;

  factory ConsentWriteResult.fromJson(Map<String, dynamic> json) {
    return ConsentWriteResult(
      record: ConsentRecord.fromJson(json['record'] as Map<String, dynamic>),
      summary: ConsentSummary.fromJson(json['summary'] as Map<String, dynamic>),
    );
  }
}

/// Request payload sent by the Parent mobile portal when granting or revoking consent.
///
/// Explicitly forces `captured_via: "MOBILE_APP"` per Phase 5 consent auditing rules.
class ParentConsentDecisionPayload {
  const ParentConsentDecisionPayload({
    required this.consentType,
    required this.status,
    this.consentVersion = 'v1.0',
    this.notes,
  });

  final ConsentType consentType;
  final ConsentStatus status;
  final String consentVersion;
  final String? notes;

  Map<String, dynamic> toJson() => {
        'consent_type': consentType.wireValue,
        'status': status.wireValue,
        'consent_version': consentVersion,
        'captured_via': ConsentCaptureChannel.mobileApp.wireValue,
        'notes': ?notes,
      };
}

/// Ephemeral one-time child password reset slip issued by a linked parent.
///
/// Overrides `toString` without embedding [resetCode] so crash/debug logs cannot leak secrets.
class AssistedResetIssueResult {
  const AssistedResetIssueResult({
    required this.studentId,
    required this.resetCode,
    required this.expiresAt,
    required this.revokedSessions,
    required this.deliveryChannel,
  });

  final String studentId;
  final String resetCode;
  final DateTime expiresAt;
  final int revokedSessions;
  final String deliveryChannel;

  factory AssistedResetIssueResult.fromJson(Map<String, dynamic> json) {
    return AssistedResetIssueResult(
      studentId: json['student_id'] as String,
      resetCode: json['reset_code'] as String,
      expiresAt: DateTime.parse(json['expires_at'] as String).toLocal(),
      revokedSessions: (json['revoked_sessions'] as num?)?.toInt() ?? 0,
      deliveryChannel: json['delivery_channel'] as String,
    );
  }

  @override
  String toString() =>
      'AssistedResetIssueResult(studentId: $studentId, revokedSessions: $revokedSessions)';
}
