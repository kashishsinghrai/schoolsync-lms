// State controller coordinating Parent child switching, bounded attendance history, consents, and reset slips.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../auth/application/auth_controller.dart';
import '../data/parent_repository.dart';
import '../domain/parent_models.dart';

const _unset = Object();

/// Immutable view state for Parent Home, Attendance History, and Consents tabs.
class ParentPortalState {
  const ParentPortalState({
    this.children = const [],
    this.totalChildren = 0,
    this.selectedChildId,
    this.isLoadingChildren = false,
    this.childrenError,
    this.attendanceReport,
    this.attendanceItems = const [],
    this.isLoadingAttendance = false,
    this.isLoadingMoreAttendance = false,
    this.attendanceError,
    this.filterFromDate,
    this.filterToDate,
    this.consentHistory,
    this.isLoadingConsents = false,
    this.isSubmittingConsent = false,
    this.consentsError,
    this.consentBannerMessage,
    this.lastUpdatedConsentType,
    this.lastUpdatedConsentStatus,
    this.isIssuingReset = false,
    this.resetError,
  });

  final List<ParentChild> children;
  final int totalChildren;
  final String? selectedChildId;
  final bool isLoadingChildren;
  final String? childrenError;

  final ParentChildAttendanceReport? attendanceReport;
  final List<PersonalAttendanceEntry> attendanceItems;
  final bool isLoadingAttendance;
  final bool isLoadingMoreAttendance;
  final String? attendanceError;
  final String? filterFromDate;
  final String? filterToDate;

  final ConsentHistoryReport? consentHistory;
  final bool isLoadingConsents;
  final bool isSubmittingConsent;
  final String? consentsError;
  final String? consentBannerMessage;
  final ConsentType? lastUpdatedConsentType;
  final ConsentStatus? lastUpdatedConsentStatus;

  final bool isIssuingReset;
  final String? resetError;

  /// Currently selected child or `null` before children finish loading.
  ParentChild? get selectedChild {
    if (children.isEmpty) {
      return null;
    }
    if (selectedChildId != null) {
      for (final child in children) {
        if (child.studentId == selectedChildId) {
          return child;
        }
      }
    }
    return children.first;
  }

  /// Most accurate effective consent summary currently available for the selected child.
  ConsentSummary? get effectiveConsentSummary =>
      consentHistory?.summary ??
      attendanceReport?.consentSummary ??
      selectedChild?.consentSummary;

  /// True when server pagination still has older days in the selected window.
  bool get hasMoreAttendance {
    final report = attendanceReport;
    if (report == null) {
      return false;
    }
    return attendanceItems.length < report.total;
  }

  ParentPortalState copyWith({
    List<ParentChild>? children,
    int? totalChildren,
    Object? selectedChildId = _unset,
    bool? isLoadingChildren,
    Object? childrenError = _unset,
    Object? attendanceReport = _unset,
    List<PersonalAttendanceEntry>? attendanceItems,
    bool? isLoadingAttendance,
    bool? isLoadingMoreAttendance,
    Object? attendanceError = _unset,
    Object? filterFromDate = _unset,
    Object? filterToDate = _unset,
    Object? consentHistory = _unset,
    bool? isLoadingConsents,
    bool? isSubmittingConsent,
    Object? consentsError = _unset,
    Object? consentBannerMessage = _unset,
    Object? lastUpdatedConsentType = _unset,
    Object? lastUpdatedConsentStatus = _unset,
    bool? isIssuingReset,
    Object? resetError = _unset,
  }) {
    return ParentPortalState(
      children: children ?? this.children,
      totalChildren: totalChildren ?? this.totalChildren,
      selectedChildId: identical(selectedChildId, _unset)
          ? this.selectedChildId
          : selectedChildId as String?,
      isLoadingChildren: isLoadingChildren ?? this.isLoadingChildren,
      childrenError:
          identical(childrenError, _unset) ? this.childrenError : childrenError as String?,
      attendanceReport: identical(attendanceReport, _unset)
          ? this.attendanceReport
          : attendanceReport as ParentChildAttendanceReport?,
      attendanceItems: attendanceItems ?? this.attendanceItems,
      isLoadingAttendance: isLoadingAttendance ?? this.isLoadingAttendance,
      isLoadingMoreAttendance: isLoadingMoreAttendance ?? this.isLoadingMoreAttendance,
      attendanceError: identical(attendanceError, _unset)
          ? this.attendanceError
          : attendanceError as String?,
      filterFromDate: identical(filterFromDate, _unset)
          ? this.filterFromDate
          : filterFromDate as String?,
      filterToDate:
          identical(filterToDate, _unset) ? this.filterToDate : filterToDate as String?,
      consentHistory: identical(consentHistory, _unset)
          ? this.consentHistory
          : consentHistory as ConsentHistoryReport?,
      isLoadingConsents: isLoadingConsents ?? this.isLoadingConsents,
      isSubmittingConsent: isSubmittingConsent ?? this.isSubmittingConsent,
      consentsError:
          identical(consentsError, _unset) ? this.consentsError : consentsError as String?,
      consentBannerMessage: identical(consentBannerMessage, _unset)
          ? this.consentBannerMessage
          : consentBannerMessage as String?,
      lastUpdatedConsentType: identical(lastUpdatedConsentType, _unset)
          ? this.lastUpdatedConsentType
          : lastUpdatedConsentType as ConsentType?,
      lastUpdatedConsentStatus: identical(lastUpdatedConsentStatus, _unset)
          ? this.lastUpdatedConsentStatus
          : lastUpdatedConsentStatus as ConsentStatus?,
      isIssuingReset: isIssuingReset ?? this.isIssuingReset,
      resetError: identical(resetError, _unset) ? this.resetError : resetError as String?,
    );
  }
}

/// Manages Parent child list, switching isolation, attendance paging, consent updates, and resets.
class ParentPortalController extends StateNotifier<ParentPortalState> {
  ParentPortalController(this._repository) : super(const ParentPortalState());

  final ParentRepository _repository;

  // Monotonic token incremented whenever child selection changes so late responses for a previous
  // child cannot overwrite the newly chosen child's data.
  int _selectionEpoch = 0;

  /// Loads linked children first, then loads attendance and consent history for the active child.
  Future<void> loadInitial() async {
    state = state.copyWith(isLoadingChildren: true, childrenError: null);
    try {
      const pageLimit = 50;
      final firstPage = await _repository.listChildren(limit: pageLimit, offset: 0);
      final loadedChildren = List<ParentChild>.from(firstPage.children);
      var offset = loadedChildren.length;
      while (offset < firstPage.total) {
        final nextPage = await _repository.listChildren(limit: pageLimit, offset: offset);
        if (nextPage.children.isEmpty) {
          break;
        }
        loadedChildren.addAll(nextPage.children);
        offset += nextPage.children.length;
      }
      if (!mounted) {
        return;
      }

      if (loadedChildren.isEmpty) {
        state = state.copyWith(
          isLoadingChildren: false,
          children: const [],
          totalChildren: 0,
          selectedChildId: null,
          attendanceReport: null,
          attendanceItems: const [],
          consentHistory: null,
        );
        return;
      }

      final preservedId = state.selectedChildId;
      final activeId = preservedId != null &&
              loadedChildren.any((child) => child.studentId == preservedId)
          ? preservedId
          : loadedChildren.first.studentId;

      state = state.copyWith(
        isLoadingChildren: false,
        children: loadedChildren,
        totalChildren: firstPage.total,
        selectedChildId: activeId,
      );

      final epoch = ++_selectionEpoch;
      await Future.wait([
        _loadChildAttendanceInternal(
          studentId: activeId,
          epoch: epoch,
          fromDate: state.filterFromDate,
          toDate: state.filterToDate,
        ),
        _loadChildConsentsInternal(studentId: activeId, epoch: epoch),
      ]);
    } catch (err) {
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoadingChildren: false,
        childrenError:
            err is ApiError ? formatFriendlyApiError(err) : 'Unable to load children right now.',
      );
    }
  }

  /// Switches the active child cleanly, wiping stale child cards before fetching fresh records.
  Future<void> selectChild(String studentId) async {
    if (studentId == state.selectedChildId &&
        state.attendanceReport != null &&
        state.consentHistory != null) {
      return;
    }

    final epoch = ++_selectionEpoch;
    state = state.copyWith(
      selectedChildId: studentId,
      attendanceReport: null,
      attendanceItems: const [],
      attendanceError: null,
      filterFromDate: null,
      filterToDate: null,
      consentHistory: null,
      consentsError: null,
      consentBannerMessage: null,
      lastUpdatedConsentType: null,
      lastUpdatedConsentStatus: null,
      resetError: null,
    );

    await Future.wait([
      _loadChildAttendanceInternal(studentId: studentId, epoch: epoch),
      _loadChildConsentsInternal(studentId: studentId, epoch: epoch),
    ]);
  }

  /// Reloads attendance for an optional bounded date window (`fromDate`..`toDate`, max 93 days).
  Future<void> applyAttendanceDateRange({
    DateTime? fromDate,
    DateTime? toDate,
  }) async {
    final child = state.selectedChild;
    if (child == null) {
      return;
    }

    if (fromDate != null && toDate != null) {
      final serverMax =
          state.attendanceReport != null ? parseIsoDate(state.attendanceReport!.toDate) : null;
      final nowLocal = DateTime.now();
      final localDate = DateTime(nowLocal.year, nowLocal.month, nowLocal.day);
      final maxAllowed =
          serverMax != null && serverMax.isAfter(localDate) ? serverMax : localDate;

      final validationError = validateAttendanceDateWindow(
        fromDate: fromDate,
        toDate: toDate,
        maxAllowedDate: maxAllowed,
      );
      if (validationError != null) {
        state = state.copyWith(attendanceError: validationError);
        return;
      }
    }

    final isoFrom = fromDate != null ? formatIsoDate(fromDate) : null;
    final isoTo = toDate != null ? formatIsoDate(toDate) : null;
    state = state.copyWith(filterFromDate: isoFrom, filterToDate: isoTo);

    await _loadChildAttendanceInternal(
      studentId: child.studentId,
      epoch: _selectionEpoch,
      fromDate: isoFrom,
      toDate: isoTo,
    );
  }

  /// Clears custom dates and returns to the school's current month window.
  Future<void> resetAttendanceDateRange() {
    state = state.copyWith(filterFromDate: null, filterToDate: null, attendanceError: null);
    final child = state.selectedChild;
    if (child == null) {
      return Future<void>.value();
    }
    return _loadChildAttendanceInternal(
      studentId: child.studentId,
      epoch: _selectionEpoch,
    );
  }

  /// Loads the next page of child attendance items within the active date window.
  Future<void> loadMoreAttendance() async {
    final child = state.selectedChild;
    final current = state.attendanceReport;
    if (child == null ||
        current == null ||
        state.isLoadingMoreAttendance ||
        !state.hasMoreAttendance) {
      return;
    }

    final epoch = _selectionEpoch;
    state = state.copyWith(isLoadingMoreAttendance: true, attendanceError: null);
    try {
      final page = await _repository.fetchChildAttendance(
        studentId: child.studentId,
        fromDate: state.filterFromDate ?? current.fromDate,
        toDate: state.filterToDate ?? current.toDate,
        limit: current.limit,
        offset: state.attendanceItems.length,
      );
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingMoreAttendance: false,
        attendanceReport: page,
        attendanceItems: [...state.attendanceItems, ...page.items],
      );
    } catch (err) {
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingMoreAttendance: false,
        attendanceError: err is ApiError
            ? formatFriendlyApiError(err)
            : 'Unable to load older attendance records.',
      );
    }
  }

  /// Appends a parent consent decision (`captured_via: MOBILE_APP`) and syncs UI summaries.
  Future<bool> submitConsentDecision({
    required ConsentType consentType,
    required ConsentStatus status,
    String? notes,
  }) async {
    final child = state.selectedChild;
    if (child == null || state.isSubmittingConsent) {
      return false;
    }

    final epoch = _selectionEpoch;
    state = state.copyWith(
      isSubmittingConsent: true,
      consentsError: null,
      consentBannerMessage: null,
      lastUpdatedConsentType: null,
      lastUpdatedConsentStatus: null,
    );

    try {
      final writeResult = await _repository.recordChildConsent(
        studentId: child.studentId,
        payload: ParentConsentDecisionPayload(
          consentType: consentType,
          status: status,
          notes: notes?.trim().isNotEmpty == true ? notes!.trim() : null,
        ),
      );
      if (!mounted || epoch != _selectionEpoch) {
        return false;
      }

      // Update summary on the child switcher immediately and prepend the immutable ledger row.
      final updatedChildren = [
        for (final item in state.children)
          if (item.studentId == child.studentId)
            item.copyWith(consentSummary: writeResult.summary)
          else
            item,
      ];

      final existingRecords = state.consentHistory?.records ?? const <ConsentRecord>[];
      final updatedHistory = ConsentHistoryReport(
        studentId: child.studentId,
        summary: writeResult.summary,
        records: [writeResult.record, ...existingRecords],
      );

      final actionVerb = status == ConsentStatus.granted ? 'granted' : 'withdrawn';
      state = state.copyWith(
        isSubmittingConsent: false,
        children: updatedChildren,
        consentHistory: updatedHistory,
        consentBannerMessage: '${consentType.label} consent $actionVerb.',
        lastUpdatedConsentType: consentType,
        lastUpdatedConsentStatus: status,
      );

      // Refresh attendance report asynchronously so `consent_summary` stays consistent across tabs.
      await _loadChildAttendanceInternal(
        studentId: child.studentId,
        epoch: epoch,
        fromDate: state.filterFromDate,
        toDate: state.filterToDate,
      );
      return true;
    } catch (err) {
      if (!mounted || epoch != _selectionEpoch) {
        return false;
      }
      state = state.copyWith(
        isSubmittingConsent: false,
        consentsError: err is ApiError
            ? formatFriendlyApiError(err)
            : 'Unable to save consent update.',
      );
      return false;
    }
  }

  /// Issues a one-time assisted password reset slip without caching the secret in controller state.
  Future<AssistedResetIssueResult?> issueChildResetCode() async {
    final child = state.selectedChild;
    if (child == null || state.isIssuingReset) {
      return null;
    }

    state = state.copyWith(isIssuingReset: true, resetError: null);
    try {
      final result = await _repository.issueAssistedReset(studentId: child.studentId);
      if (!mounted) {
        return null;
      }
      state = state.copyWith(isIssuingReset: false);
      return result;
    } catch (err) {
      if (!mounted) {
        return null;
      }
      state = state.copyWith(
        isIssuingReset: false,
        resetError: err is ApiError
            ? formatFriendlyApiError(err)
            : 'Unable to generate reset code right now.',
      );
      return null;
    }
  }

  Future<void> _loadChildAttendanceInternal({
    required String studentId,
    required int epoch,
    String? fromDate,
    String? toDate,
  }) async {
    state = state.copyWith(isLoadingAttendance: true, attendanceError: null);
    try {
      final report = await _repository.fetchChildAttendance(
        studentId: studentId,
        fromDate: fromDate,
        toDate: toDate,
        limit: 31,
        offset: 0,
      );
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingAttendance: false,
        attendanceReport: report,
        attendanceItems: report.items,
      );
    } catch (err) {
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingAttendance: false,
        attendanceError: err is ApiError
            ? formatFriendlyApiError(err)
            : 'Unable to load child attendance.',
      );
    }
  }

  Future<void> _loadChildConsentsInternal({
    required String studentId,
    required int epoch,
  }) async {
    state = state.copyWith(isLoadingConsents: true, consentsError: null);
    try {
      final history = await _repository.fetchChildConsents(studentId: studentId);
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingConsents: false,
        consentHistory: history,
      );
    } catch (err) {
      if (!mounted || epoch != _selectionEpoch) {
        return;
      }
      state = state.copyWith(
        isLoadingConsents: false,
        consentsError: err is ApiError
            ? formatFriendlyApiError(err)
            : 'Unable to load consent records.',
      );
    }
  }
}

/// Provides the Parent portal state controller scoped cleanly to the authenticated user session.
final parentPortalControllerProvider =
    StateNotifierProvider<ParentPortalController, ParentPortalState>((ref) {
  final userId = ref.watch(authControllerProvider.select((s) => s.user?.id));
  final repo = ref.watch(parentRepositoryProvider);
  final controller = ParentPortalController(repo);
  if (userId != null) {
    Future.microtask(controller.loadInitial);
  }
  return controller;
});
