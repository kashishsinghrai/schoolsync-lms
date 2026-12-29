// Attendance state machine managing NOT_MARKED drafts, client_request_id retries, card scan, and 409 conflicts.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import '../../../core/network/api_error.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../data/teacher_repository.dart';
import '../domain/teacher_models.dart';

/// Function type generating UUID v4 idempotency keys (injectable for deterministic tests).
typedef IdempotencyKeyGenerator = String Function();

final idempotencyKeyGeneratorProvider = Provider<IdempotencyKeyGenerator>((ref) {
  const uuid = Uuid();
  return uuid.v4;
});

/// Structured feedback returned to the card-scan modal without leaking raw card codes.
sealed class CardScanOutcome {
  const CardScanOutcome();
}

/// Card scan marked or replayed idempotently.
class CardScanSuccess extends CardScanOutcome {
  const CardScanSuccess({
    required this.studentName,
    required this.status,
    required this.idempotentReplay,
  });

  final String studentName;
  final AttendanceStatus status;
  final bool idempotentReplay;
}

/// Card scan blocked cleanly because student lacks parental DATA_PROCESSING or ATTENDANCE_CARD consent.
class CardScanConsentBlocked extends CardScanOutcome {
  const CardScanConsentBlocked(this.message);

  final String message;
}

/// Card scan hit an existing differing status on the same date (never silently overwritten).
class CardScanConflict extends CardScanOutcome {
  const CardScanConflict({
    required this.message,
    required this.conflict,
    required this.studentName,
  });

  final String message;
  final AttendanceConflictItem conflict;
  final String studentName;
}

/// Card scan failed with validation, unassigned, locked, cutoff, or network error.
class CardScanFailure extends CardScanOutcome {
  const CardScanFailure(this.message);

  final String message;
}

/// State backing `MarkAttendanceScreen` for a single section.
class MarkAttendanceState {
  const MarkAttendanceState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.sheet,
    this.schoolTodayIso,
    this.selectedDateIso,
    this.draftStatuses = const {},
    this.draftRemarks = const {},
    this.pendingClientRequestId,
    this.pendingSubmitFlag,
    this.pendingConflicts = const [],
    this.bannerMessage,
    this.bannerVariant,
    this.canRetrySameRequest = false,
  });

  final bool isLoading;
  final bool isSubmitting;
  final SectionAttendanceSheet? sheet;
  final String? schoolTodayIso;
  final String? selectedDateIso;
  final Map<String, AttendanceStatus> draftStatuses;
  final Map<String, String?> draftRemarks;
  final String? pendingClientRequestId;
  final bool? pendingSubmitFlag;
  final List<AttendanceConflictItem> pendingConflicts;
  final String? bannerMessage;
  final VidyaAlertVariant? bannerVariant;
  final bool canRetrySameRequest;

  bool get isReadOnly => sheet?.isReadOnlyForTeacher ?? false;

  /// Number of enrolled students currently marked neither on the server nor in local drafts.
  int get unmarkedAfterDraftCount {
    final activeSheet = sheet;
    if (activeSheet == null) {
      return 0;
    }
    var unmarked = 0;
    for (final entry in activeSheet.entries) {
      if (!entry.isMarked && !draftStatuses.containsKey(entry.studentId)) {
        unmarked += 1;
      }
    }
    return unmarked;
  }

  /// Live counts merging committed server records with unsaved drafts while separating `NOT_MARKED`.
  AttendanceSummaryCounts get effectiveSummary {
    final activeSheet = sheet;
    if (activeSheet == null) {
      return const AttendanceSummaryCounts();
    }
    var present = 0;
    var absent = 0;
    var late = 0;
    var halfDay = 0;
    var excused = 0;
    var notMarked = 0;
    var consentPending = 0;

    for (final entry in activeSheet.entries) {
      if (entry.consentState == AttendanceConsentState.consentPending) {
        consentPending += 1;
      }
      final effective = entry.isMarked ? entry.status : draftStatuses[entry.studentId];
      switch (effective) {
        case AttendanceStatus.present:
          present += 1;
        case AttendanceStatus.absent:
          absent += 1;
        case AttendanceStatus.late:
          late += 1;
        case AttendanceStatus.halfDay:
          halfDay += 1;
        case AttendanceStatus.excused:
          excused += 1;
        case null:
          notMarked += 1;
      }
    }

    final total = activeSheet.entries.length;
    return AttendanceSummaryCounts(
      totalStudents: total,
      markedCount: total - notMarked,
      notMarkedCount: notMarked,
      presentCount: present,
      absentCount: absent,
      lateCount: late,
      halfDayCount: halfDay,
      excusedCount: excused,
      consentPendingCount: consentPending,
    );
  }

  MarkAttendanceState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    SectionAttendanceSheet? sheet,
    String? schoolTodayIso,
    String? selectedDateIso,
    Map<String, AttendanceStatus>? draftStatuses,
    Map<String, String?>? draftRemarks,
    String? pendingClientRequestId,
    bool? pendingSubmitFlag,
    bool clearClientRequestId = false,
    List<AttendanceConflictItem>? pendingConflicts,
    String? bannerMessage,
    VidyaAlertVariant? bannerVariant,
    bool clearBanner = false,
    bool? canRetrySameRequest,
  }) {
    return MarkAttendanceState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      sheet: sheet ?? this.sheet,
      schoolTodayIso: schoolTodayIso ?? this.schoolTodayIso,
      selectedDateIso: selectedDateIso ?? this.selectedDateIso,
      draftStatuses: draftStatuses ?? this.draftStatuses,
      draftRemarks: draftRemarks ?? this.draftRemarks,
      pendingClientRequestId:
          clearClientRequestId ? null : (pendingClientRequestId ?? this.pendingClientRequestId),
      pendingSubmitFlag:
          clearClientRequestId ? null : (pendingSubmitFlag ?? this.pendingSubmitFlag),
      pendingConflicts: pendingConflicts ?? this.pendingConflicts,
      bannerMessage: clearBanner ? null : (bannerMessage ?? this.bannerMessage),
      bannerVariant: clearBanner ? null : (bannerVariant ?? this.bannerVariant),
      canRetrySameRequest: canRetrySameRequest ?? this.canRetrySameRequest,
    );
  }
}

/// Manages attendance sheet fetching, idempotent batch drafts, card scans, and conflict resolution.
class MarkAttendanceController extends AutoDisposeFamilyNotifier<MarkAttendanceState, String> {
  TeacherRepository get _repository => ref.read(teacherRepositoryProvider);
  IdempotencyKeyGenerator get _newIdempotencyKey => ref.read(idempotencyKeyGeneratorProvider);

  bool _loadInvoked = false;
  int _loadGeneration = 0;

  @override
  MarkAttendanceState build(String arg) {
    _loadInvoked = false;
    _loadGeneration = 0;
    Future.microtask(() {
      if (!_loadInvoked) {
        return loadAttendance();
      }
    });
    return const MarkAttendanceState(isLoading: true);
  }

  /// Loads or reloads section attendance for [dateIso] (or school local today when omitted).
  Future<void> loadAttendance({String? dateIso, bool preserveDraft = false}) async {
    _loadInvoked = true;
    final requestGen = ++_loadGeneration;
    final targetDate = dateIso ?? state.selectedDateIso;
    state = state.copyWith(
      isLoading: true,
      selectedDateIso: targetDate,
      clearBanner: !preserveDraft,
    );

    try {
      final loaded = await _repository.fetchSectionAttendance(
        sectionId: arg,
        attendanceDate: targetDate,
      );
      if (requestGen != _loadGeneration) {
        // Ignore stale network response superseded by a newer date switch or manual reload.
        return;
      }
      final cleanedDrafts = <String, AttendanceStatus>{};
      final cleanedRemarks = <String, String?>{};
      if (preserveDraft) {
        for (final entry in loaded.entries) {
          if (!entry.isMarked && state.draftStatuses.containsKey(entry.studentId)) {
            cleanedDrafts[entry.studentId] = state.draftStatuses[entry.studentId]!;
            if (state.draftRemarks.containsKey(entry.studentId)) {
              cleanedRemarks[entry.studentId] = state.draftRemarks[entry.studentId];
            }
          }
        }
      }
      state = MarkAttendanceState(
        isLoading: false,
        sheet: loaded,
        schoolTodayIso: state.schoolTodayIso ?? (targetDate == null ? loaded.attendanceDate : null),
        selectedDateIso: loaded.attendanceDate,
        draftStatuses: preserveDraft ? cleanedDrafts : const {},
        draftRemarks: preserveDraft ? cleanedRemarks : const {},
        pendingConflicts: preserveDraft ? state.pendingConflicts : const [],
        bannerMessage: preserveDraft ? state.bannerMessage : null,
        bannerVariant: preserveDraft ? state.bannerVariant : null,
      );
    } on ApiError catch (err) {
      if (requestGen != _loadGeneration) {
        return;
      }
      state = state.copyWith(
        isLoading: false,
        bannerVariant: VidyaAlertVariant.error,
        bannerMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      if (requestGen != _loadGeneration) {
        return;
      }
      state = state.copyWith(
        isLoading: false,
        bannerVariant: VidyaAlertVariant.error,
        bannerMessage: 'Could not load section attendance. Check your connection and try again.',
      );
    }
  }

  /// Switches the viewed attendance date cleanly (clears prior date drafts).
  Future<void> changeDate(String newDateIso) async {
    state = state.copyWith(
      draftStatuses: const {},
      draftRemarks: const {},
      pendingConflicts: const [],
      clearClientRequestId: true,
      canRetrySameRequest: false,
      selectedDateIso: newDateIso,
    );
    await loadAttendance(dateIso: newDateIso);
  }

  /// Updates an unmarked student's draft status, rotating client_request_id for altered payloads.
  void setDraftStatus(String studentId, AttendanceStatus? status) {
    if (state.isReadOnly) {
      return;
    }
    final activeSheet = state.sheet;
    if (activeSheet != null) {
      final existing = activeSheet.entries.where((e) => e.studentId == studentId).firstOrNull;
      if (existing != null && existing.isMarked) {
        // Server-marked records must use the audited correction modal (`PATCH`), never roster overwrite.
        return;
      }
    }

    final nextDrafts = Map<String, AttendanceStatus>.from(state.draftStatuses);
    if (status == null) {
      nextDrafts.remove(studentId);
    } else {
      nextDrafts[studentId] = status;
    }
    final nextConflicts =
        state.pendingConflicts.where((c) => c.studentId != studentId).toList();

    // Clearing pendingClientRequestId guarantees edited payloads do not reuse an old ID and trigger 409.
    state = state.copyWith(
      draftStatuses: nextDrafts,
      pendingConflicts: nextConflicts,
      clearClientRequestId: true,
      canRetrySameRequest: false,
      clearBanner: true,
    );
  }

  /// Marks all currently `NOT_MARKED` students without drafts as `PRESENT`, preserving existing marks.
  void markRemainingPresent() {
    if (state.isReadOnly || state.sheet == null) {
      return;
    }
    final nextDrafts = Map<String, AttendanceStatus>.from(state.draftStatuses);
    for (final entry in state.sheet!.entries) {
      if (!entry.isMarked && !nextDrafts.containsKey(entry.studentId)) {
        nextDrafts[entry.studentId] = AttendanceStatus.present;
      }
    }
    state = state.copyWith(
      draftStatuses: nextDrafts,
      clearClientRequestId: true,
      canRetrySameRequest: false,
      clearBanner: true,
    );
  }

  /// Saves partial roster progress (`submit: false`) or submits complete attendance (`submit: true`).
  Future<bool> saveRoster({required bool submit}) async {
    final activeSheet = state.sheet;
    if (activeSheet == null || state.isReadOnly || state.isSubmitting) {
      return false;
    }

    if (submit && state.unmarkedAfterDraftCount > 0) {
      state = state.copyWith(
        bannerVariant: VidyaAlertVariant.warning,
        bannerMessage:
            'Mark every student or use Save Progress before submitting the section.',
      );
      return false;
    }

    if (!submit && state.draftStatuses.isEmpty) {
      return false;
    }

    final entriesPayload = <RosterEntryPayload>[];
    for (final entry in activeSheet.entries) {
      final draftStatus = state.draftStatuses[entry.studentId];
      if (!entry.isMarked && draftStatus != null) {
        entriesPayload.add(
          RosterEntryPayload(
            studentId: entry.studentId,
            status: draftStatus,
            remarks: state.draftRemarks[entry.studentId],
          ),
        );
      }
    }

    // Reuse the previous client_request_id only when retrying the exact same submit flag and entries.
    final samePayload =
        state.pendingClientRequestId != null && state.pendingSubmitFlag == submit;
    final requestId = samePayload ? state.pendingClientRequestId! : _newIdempotencyKey();

    state = state.copyWith(
      isSubmitting: true,
      pendingClientRequestId: requestId,
      pendingSubmitFlag: submit,
      canRetrySameRequest: false,
      clearBanner: true,
    );

    try {
      final updatedSheet = await _repository.saveRosterAttendance(
        sectionId: arg,
        payload: RosterSavePayload(
          attendanceDate: activeSheet.attendanceDate,
          submit: submit,
          clientRequestId: requestId,
          entries: entriesPayload,
        ),
      );
      state = state.copyWith(
        isSubmitting: false,
        sheet: updatedSheet,
        draftStatuses: const {},
        draftRemarks: const {},
        pendingConflicts: const [],
        clearClientRequestId: true,
        canRetrySameRequest: false,
        bannerVariant: VidyaAlertVariant.success,
        bannerMessage: submit ? 'Attendance submitted for this date.' : 'Draft progress saved.',
      );
      return true;
    } on ApiError catch (err) {
      if (err.code == 'ATTENDANCE_CONFLICT') {
        final conflicts = AttendanceConflictItem.listFromErrorDetails(err.details);
        await _reloadAfterConflict(
          conflicts: conflicts,
          bannerMessage: formatFriendlyApiError(err),
        );
        return false;
      }

      if (err.code == 'IDEMPOTENCY_CONFLICT') {
        state = state.copyWith(
          isSubmitting: false,
          clearClientRequestId: true,
          canRetrySameRequest: false,
          bannerVariant: VidyaAlertVariant.warning,
          bannerMessage: formatFriendlyApiError(err),
        );
        await loadAttendance(dateIso: activeSheet.attendanceDate, preserveDraft: true);
        return false;
      }

      if (err.code == 'ATTENDANCE_LOCKED' || err.code == 'CORRECTION_WINDOW_CLOSED') {
        state = state.copyWith(
          isSubmitting: false,
          clearClientRequestId: true,
          canRetrySameRequest: false,
          bannerVariant: VidyaAlertVariant.warning,
          bannerMessage: formatFriendlyApiError(err),
        );
        await loadAttendance(dateIso: activeSheet.attendanceDate);
        return false;
      }

      // Network timeout or transient 5xx: preserve drafts AND identical client_request_id for safe retry.
      final transient = err.statusCode == 0 || err.statusCode >= 500;
      state = state.copyWith(
        isSubmitting: false,
        clearClientRequestId: !transient,
        canRetrySameRequest: transient,
        bannerVariant: VidyaAlertVariant.error,
        bannerMessage: transient
            ? 'Connection dropped before save was confirmed. Tap Retry Save to resend safely.'
            : formatFriendlyApiError(err),
      );
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        canRetrySameRequest: true,
        bannerVariant: VidyaAlertVariant.error,
        bannerMessage:
            'Connection error while saving attendance. Tap Retry Save to resend safely.',
      );
      return false;
    }
  }

  Future<void> _reloadAfterConflict({
    required List<AttendanceConflictItem> conflicts,
    required String bannerMessage,
  }) async {
    final activeDate = state.selectedDateIso;
    try {
      final latestSheet = await _repository.fetchSectionAttendance(
        sectionId: arg,
        attendanceDate: activeDate,
      );
      // Keep non-conflicting draft selections intact while isolating conflicting rows cleanly.
      final conflictIds = conflicts.map((c) => c.studentId).toSet();
      final nextDrafts = <String, AttendanceStatus>{};
      for (final entry in latestSheet.entries) {
        final draft = state.draftStatuses[entry.studentId];
        if (draft == null) {
          continue;
        }
        if (conflictIds.contains(entry.studentId) || !entry.isMarked) {
          nextDrafts[entry.studentId] = draft;
        }
      }
      state = state.copyWith(
        isSubmitting: false,
        sheet: latestSheet,
        draftStatuses: nextDrafts,
        pendingConflicts: conflicts,
        clearClientRequestId: true,
        canRetrySameRequest: false,
        bannerVariant: VidyaAlertVariant.warning,
        bannerMessage: bannerMessage,
      );
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        pendingConflicts: conflicts,
        clearClientRequestId: true,
        canRetrySameRequest: false,
        bannerVariant: VidyaAlertVariant.warning,
        bannerMessage: bannerMessage,
      );
    }
  }

  /// Resolves one conflict by adopting the server's saved mark cleanly.
  void resolveConflictKeepServer(String studentId) {
    final nextDrafts = Map<String, AttendanceStatus>.from(state.draftStatuses)..remove(studentId);
    final nextConflicts =
        state.pendingConflicts.where((c) => c.studentId != studentId).toList();
    state = state.copyWith(
      draftStatuses: nextDrafts,
      pendingConflicts: nextConflicts,
      clearClientRequestId: true,
      bannerVariant: nextConflicts.isEmpty ? VidyaAlertVariant.info : state.bannerVariant,
      bannerMessage: nextConflicts.isEmpty
          ? 'Conflicting rows aligned to saved server marks. Review and save remaining drafts.'
          : state.bannerMessage,
    );
  }

  /// Resolves all remaining conflicts in favor of existing server marks without overwriting them.
  void resolveAllConflictsKeepServer() {
    final conflictIds = state.pendingConflicts.map((c) => c.studentId).toSet();
    final nextDrafts = Map<String, AttendanceStatus>.from(state.draftStatuses)
      ..removeWhere((key, _) => conflictIds.contains(key));
    state = state.copyWith(
      draftStatuses: nextDrafts,
      pendingConflicts: const [],
      clearClientRequestId: true,
      bannerVariant: VidyaAlertVariant.info,
      bannerMessage:
          'Conflicting entries kept as saved on server. Remaining drafts are ready to save.',
    );
  }

  /// Applies an explicit audited correction on an unlocked pre-cutoff record.
  Future<String?> correctRecord({
    required String recordId,
    required AttendanceStatus status,
    String? remarks,
    required String correctionReason,
    int? expectedVersion,
  }) async {
    try {
      await _repository.correctRecord(
        recordId: recordId,
        payload: CorrectAttendancePayload(
          status: status,
          remarks: remarks,
          correctionReason: correctionReason,
          expectedVersion: expectedVersion,
        ),
      );
      final targetStudentId = state.sheet?.entries
          .where((e) => e.recordId == recordId)
          .map((e) => e.studentId)
          .firstOrNull;
      final nextDrafts = Map<String, AttendanceStatus>.from(state.draftStatuses);
      if (targetStudentId != null) {
        nextDrafts.remove(targetStudentId);
      }
      final nextConflicts = state.pendingConflicts
          .where((c) => c.existingRecordId != recordId)
          .toList();

      state = state.copyWith(
        draftStatuses: nextDrafts,
        pendingConflicts: nextConflicts,
        clearClientRequestId: true,
        bannerVariant: VidyaAlertVariant.success,
        bannerMessage: 'Attendance correction recorded.',
      );
      await loadAttendance(dateIso: state.selectedDateIso, preserveDraft: true);
      return null;
    } on ApiError catch (err) {
      if (err.code == 'ATTENDANCE_VERSION_CONFLICT') {
        await loadAttendance(dateIso: state.selectedDateIso, preserveDraft: true);
      }
      return formatFriendlyApiError(err);
    } catch (_) {
      return 'Could not apply correction right now. Try again shortly.';
    }
  }

  /// Resolves a roster `409 ATTENDANCE_CONFLICT` row via explicit audited `PATCH`.
  Future<String?> resolveConflictWithCorrection({
    required AttendanceConflictItem conflict,
    required String correctionReason,
  }) async {
    final targetStatus = state.draftStatuses[conflict.studentId] ?? conflict.requestedStatus;
    return correctRecord(
      recordId: conflict.existingRecordId,
      status: targetStatus,
      correctionReason: correctionReason,
      expectedVersion: conflict.existingVersion,
    );
  }

  String _studentNameForId(String studentId) {
    final match = state.sheet?.entries.where((e) => e.studentId == studentId).firstOrNull;
    return match?.fullName ?? 'Student';
  }

  /// Records PRESENT or LATE via student attendance card code without wiping drafts on unrelated rows.
  Future<CardScanOutcome> scanCard({
    required String cardCode,
    required AttendanceStatus status,
  }) async {
    final trimmed = cardCode.trim().toUpperCase();
    if (trimmed.length < 3) {
      return const CardScanFailure('Enter at least 3 characters of the student card code.');
    }

    try {
      final result = await _repository.scanCard(
        sectionId: arg,
        payload: CardScanPayload(
          studentCardCode: trimmed,
          attendanceDate: state.selectedDateIso ?? state.sheet?.attendanceDate,
          status: status,
        ),
      );
      final studentName = _studentNameForId(result.studentId);
      await loadAttendance(dateIso: state.selectedDateIso, preserveDraft: true);
      return CardScanSuccess(
        studentName: studentName,
        status: result.status,
        idempotentReplay: result.idempotentReplay,
      );
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        return const CardScanConsentBlocked(
          'Card scan requires parental consent for both data processing and attendance card scanning. Mark this student manually on the roster instead.',
        );
      }
      if (err.code == 'ATTENDANCE_CONFLICT') {
        final conflicts = AttendanceConflictItem.listFromErrorDetails(err.details);
        if (conflicts.isNotEmpty) {
          final first = conflicts.first;
          await loadAttendance(dateIso: state.selectedDateIso, preserveDraft: true);
          return CardScanConflict(
            message:
                '${_studentNameForId(first.studentId)} is already marked ${first.existingStatus.label} today.',
            conflict: first,
            studentName: _studentNameForId(first.studentId),
          );
        }
      }
      if (err.code == 'ATTENDANCE_LOCKED' || err.code == 'CORRECTION_WINDOW_CLOSED') {
        await loadAttendance(dateIso: state.selectedDateIso);
      }
      return CardScanFailure(formatFriendlyApiError(err));
    } catch (_) {
      return const CardScanFailure('Could not reach the server. Check your connection and try again.');
    }
  }
}

final markAttendanceControllerProvider = NotifierProvider.autoDispose
    .family<MarkAttendanceController, MarkAttendanceState, String>(
  MarkAttendanceController.new,
);
