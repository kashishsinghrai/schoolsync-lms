// Shared privacy-filtered attendance models, consent enums, and bounded date-range helpers.

import 'package:intl/intl.dart';

/// Maximum inclusive calendar days allowed by `/parent/children/.../attendance` and `/student/attendance`.
const int maxAttendanceRangeDays = 93;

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

/// Parental consent indicator surfaced on attendance and roster rows.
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

/// Consent categories tracked in the append-only `parent_consents` ledger.
enum ConsentType {
  dataProcessing('DATA_PROCESSING', 'Portal and Record Processing'),
  attendanceCard('ATTENDANCE_CARD', 'ID Card Attendance Scan'),
  communications('COMMUNICATIONS', 'School Communications');

  const ConsentType(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static ConsentType fromWire(String? value) {
    for (final type in ConsentType.values) {
      if (type.wireValue == value) {
        return type;
      }
    }
    return ConsentType.dataProcessing;
  }
}

/// Immutable consent decision appended by a parent or offline paper form.
enum ConsentStatus {
  granted('GRANTED', 'Granted'),
  revoked('REVOKED', 'Withdrawn');

  const ConsentStatus(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static ConsentStatus fromWire(String? value) {
    for (final status in ConsentStatus.values) {
      if (status.wireValue == value) {
        return status;
      }
    }
    return ConsentStatus.revoked;
  }
}

/// Provenance channel recorded on each consent ledger row.
enum ConsentCaptureChannel {
  adminOfflineForm('ADMIN_OFFLINE_FORM', 'School office form'),
  mobileApp('MOBILE_APP', 'Mobile app'),
  webPortal('WEB_PORTAL', 'Web portal');

  const ConsentCaptureChannel(this.wireValue, this.label);

  final String wireValue;
  final String label;

  static ConsentCaptureChannel fromWire(String? value) {
    for (final channel in ConsentCaptureChannel.values) {
      if (channel.wireValue == value) {
        return channel;
      }
    }
    return ConsentCaptureChannel.mobileApp;
  }
}

/// Effective consent state computed across all active parent links for a student.
class ConsentSummary {
  const ConsentSummary({
    required this.dataProcessingGranted,
    required this.attendanceCardGranted,
    required this.communicationsGranted,
    required this.hasActiveParentLink,
    required this.anyParentRevokedDataProcessing,
    required this.anyParentRevokedAttendanceCard,
  });

  final bool dataProcessingGranted;
  final bool attendanceCardGranted;
  final bool communicationsGranted;
  final bool hasActiveParentLink;
  final bool anyParentRevokedDataProcessing;
  final bool anyParentRevokedAttendanceCard;

  factory ConsentSummary.fromJson(Map<String, dynamic> json) {
    return ConsentSummary(
      dataProcessingGranted: (json['data_processing_granted'] as bool?) ?? false,
      attendanceCardGranted: (json['attendance_card_granted'] as bool?) ?? false,
      communicationsGranted: (json['communications_granted'] as bool?) ?? false,
      hasActiveParentLink: (json['has_active_parent_link'] as bool?) ?? false,
      anyParentRevokedDataProcessing:
          (json['any_parent_revoked_data_processing'] as bool?) ?? false,
      anyParentRevokedAttendanceCard:
          (json['any_parent_revoked_attendance_card'] as bool?) ?? false,
    );
  }
}

/// Aggregated attendance totals separating `NOT_MARKED` cleanly from `ABSENT`.
class PersonalAttendanceSummary {
  const PersonalAttendanceSummary({
    this.totalDays = 0,
    this.markedCount = 0,
    this.notMarkedCount = 0,
    this.presentCount = 0,
    this.absentCount = 0,
    this.lateCount = 0,
    this.halfDayCount = 0,
    this.excusedCount = 0,
    this.consentPendingCount = 0,
  });

  final int totalDays;
  final int markedCount;
  final int notMarkedCount;
  final int presentCount;
  final int absentCount;
  final int lateCount;
  final int halfDayCount;
  final int excusedCount;
  final int consentPendingCount;

  factory PersonalAttendanceSummary.fromJson(Map<String, dynamic> json) {
    return PersonalAttendanceSummary(
      totalDays: (json['total_days'] as num?)?.toInt() ?? 0,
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

/// Privacy-filtered attendance entry shared by Parent child view and Student self view.
///
/// Staff identifiers, internal remarks, and raw correction notes are excluded at the API boundary
/// and intentionally absent from this model so UI widgets cannot render them.
class PersonalAttendanceEntry {
  const PersonalAttendanceEntry({
    required this.attendanceDate,
    required this.markingStatus,
    this.status,
    this.captureMode,
    this.consentState,
    required this.className,
    required this.gradeLevel,
    required this.sectionName,
    required this.academicYearName,
    this.markedAt,
    required this.wasCorrected,
    this.correctedAt,
  });

  final String attendanceDate;
  final String markingStatus;
  final AttendanceStatus? status;
  final AttendanceCaptureMode? captureMode;
  final AttendanceConsentState? consentState;
  final String className;
  final int gradeLevel;
  final String sectionName;
  final String academicYearName;
  final DateTime? markedAt;
  final bool wasCorrected;
  final DateTime? correctedAt;

  /// True when no attendance mark exists yet (never conflated with ABSENT).
  bool get isNotMarked => markingStatus == 'NOT_MARKED' || status == null;

  factory PersonalAttendanceEntry.fromJson(Map<String, dynamic> json) {
    final markedRaw = json['marked_at'] as String?;
    final correctedRaw = json['corrected_at'] as String?;
    return PersonalAttendanceEntry(
      attendanceDate: json['attendance_date'] as String,
      markingStatus: json['marking_status'] as String,
      status: AttendanceStatus.fromWire(json['status'] as String?),
      captureMode: AttendanceCaptureMode.fromWire(json['capture_mode'] as String?),
      consentState: json['consent_state'] != null
          ? AttendanceConsentState.fromWire(json['consent_state'] as String?)
          : null,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      sectionName: json['section_name'] as String,
      academicYearName: json['academic_year_name'] as String,
      markedAt: markedRaw != null ? DateTime.parse(markedRaw).toLocal() : null,
      wasCorrected: (json['was_corrected'] as bool?) ?? false,
      correctedAt: correctedRaw != null ? DateTime.parse(correctedRaw).toLocal() : null,
    );
  }
}

/// Formats a local calendar date as ISO `YYYY-MM-DD`.
String formatIsoDate(DateTime value) {
  final year = value.year.toString().padLeft(4, '0');
  final month = value.month.toString().padLeft(2, '0');
  final day = value.day.toString().padLeft(2, '0');
  return '$year-$month-$day';
}

/// Parses an ISO `YYYY-MM-DD` date into a date-only local `DateTime`.
DateTime parseIsoDate(String raw) {
  final parsed = DateTime.parse(raw);
  return DateTime(parsed.year, parsed.month, parsed.day);
}

/// Formats an ISO date into Indian-style medium text (`29 Dec 2026`), localized safely.
String formatHumanDate(String isoDate, {String? localeTag}) {
  try {
    final date = parseIsoDate(isoDate);
    if (localeTag != null && localeTag.isNotEmpty) {
      try {
        return DateFormat('d MMM yyyy', localeTag).format(date);
      } catch (_) {
        // Fall through to default bundled date symbols when intl locale data is uninitialized.
      }
    }
    return DateFormat('d MMM yyyy').format(date);
  } catch (_) {
    return isoDate;
  }
}

/// Formats a timestamp concisely for corrected/marked subtitles without timezone clutter.
String formatShortDateTime(DateTime value, {String? localeTag}) {
  final local = value.toLocal();
  if (localeTag != null && localeTag.isNotEmpty) {
    try {
      return DateFormat('d MMM yyyy, h:mm a', localeTag).format(local);
    } catch (_) {
      // Fall through cleanly when locale date formatting symbols are not initialized.
    }
  }
  return DateFormat('d MMM yyyy, h:mm a').format(local);
}

/// Validates inclusive attendance query dates against order, future fence, and the 93-day window.
String? validateAttendanceDateWindow({
  required DateTime fromDate,
  required DateTime toDate,
  DateTime? maxAllowedDate,
}) {
  // Compare using UTC midnights so daylight-saving shifts never distort whole-day diffs.
  final utcFrom = DateTime.utc(fromDate.year, fromDate.month, fromDate.day);
  final utcTo = DateTime.utc(toDate.year, toDate.month, toDate.day);

  if (maxAllowedDate != null) {
    final utcMax = DateTime.utc(
      maxAllowedDate.year,
      maxAllowedDate.month,
      maxAllowedDate.day,
    );
    if (utcTo.isAfter(utcMax) || utcFrom.isAfter(utcMax)) {
      return 'Choose dates up to today (${formatIsoDate(maxAllowedDate)}).';
    }
  }

  if (utcFrom.isAfter(utcTo)) {
    return 'Start date must be on or before the end date.';
  }

  final spanDays = utcTo.difference(utcFrom).inDays + 1;
  if (spanDays > maxAttendanceRangeDays) {
    return 'Choose $maxAttendanceRangeDays days or fewer in a single range.';
  }

  return null;
}
