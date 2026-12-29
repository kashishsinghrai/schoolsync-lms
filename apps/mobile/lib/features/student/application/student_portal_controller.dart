// State controller managing Student self-attendance window, pagination, and consent gate recovery.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../../shared/models/personal_attendance.dart';
import '../../auth/application/auth_controller.dart';
import '../data/student_repository.dart';
import '../domain/student_models.dart';

const _unset = Object();

/// Immutable view state shared by Student Today and Student Attendance screens.
class StudentPortalState {
  const StudentPortalState({
    this.report,
    this.items = const [],
    this.isLoading = false,
    this.isLoadingMore = false,
    this.errorMessage,
    this.isConsentBlocked = false,
    this.filterFromDate,
    this.filterToDate,
  });

  final StudentSelfAttendanceReport? report;
  final List<PersonalAttendanceEntry> items;
  final bool isLoading;
  final bool isLoadingMore;
  final String? errorMessage;
  final bool isConsentBlocked;
  final String? filterFromDate;
  final String? filterToDate;

  bool get hasMore {
    final current = report;
    if (current == null) {
      return false;
    }
    return items.length < current.total;
  }

  StudentPortalState copyWith({
    Object? report = _unset,
    List<PersonalAttendanceEntry>? items,
    bool? isLoading,
    bool? isLoadingMore,
    Object? errorMessage = _unset,
    bool? isConsentBlocked,
    Object? filterFromDate = _unset,
    Object? filterToDate = _unset,
  }) {
    return StudentPortalState(
      report: identical(report, _unset)
          ? this.report
          : report as StudentSelfAttendanceReport?,
      items: items ?? this.items,
      isLoading: isLoading ?? this.isLoading,
      isLoadingMore: isLoadingMore ?? this.isLoadingMore,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      filterFromDate: identical(filterFromDate, _unset)
          ? this.filterFromDate
          : filterFromDate as String?,
      filterToDate:
          identical(filterToDate, _unset) ? this.filterToDate : filterToDate as String?,
    );
  }
}

/// Manages bounded paginated attendance queries and explicit `CONSENT_REQUIRED` detection.
class StudentPortalController extends StateNotifier<StudentPortalState> {
  StudentPortalController(this._repository) : super(const StudentPortalState());

  final StudentRepository _repository;

  /// Loads initial current-month attendance records for the authenticated student.
  Future<void> loadAttendance() async {
    await _fetchPage(
      fromDate: state.filterFromDate,
      toDate: state.filterToDate,
    );
  }

  /// Applies a validated bounded date window (`<= 93` days, non-future) and reloads from offset 0.
  Future<void> applyDateRange({
    DateTime? fromDate,
    DateTime? toDate,
  }) async {
    if (fromDate != null && toDate != null) {
      final serverMax = state.report != null ? parseIsoDate(state.report!.toDate) : null;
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
        state = state.copyWith(errorMessage: validationError);
        return;
      }
    }

    final isoFrom = fromDate != null ? formatIsoDate(fromDate) : null;
    final isoTo = toDate != null ? formatIsoDate(toDate) : null;
    state = state.copyWith(filterFromDate: isoFrom, filterToDate: isoTo);

    await _fetchPage(fromDate: isoFrom, toDate: isoTo);
  }

  /// Clears custom date bounds back to the server's default current month.
  Future<void> resetDateRange() {
    state = state.copyWith(filterFromDate: null, filterToDate: null, errorMessage: null);
    return _fetchPage();
  }

  /// Loads older paginated entries within the active date filter window.
  Future<void> loadMore() async {
    final current = state.report;
    if (current == null || state.isLoadingMore || !state.hasMore) {
      return;
    }

    state = state.copyWith(isLoadingMore: true, errorMessage: null);
    try {
      final nextPage = await _repository.fetchSelfAttendance(
        fromDate: state.filterFromDate ?? current.fromDate,
        toDate: state.filterToDate ?? current.toDate,
        limit: current.limit,
        offset: state.items.length,
      );
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoadingMore: false,
        isConsentBlocked: false,
        report: nextPage,
        items: [...state.items, ...nextPage.items],
      );
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoadingMore: false,
        isConsentBlocked: err.code == 'CONSENT_REQUIRED',
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoadingMore: false,
        errorMessage: 'Unable to load older attendance records.',
      );
    }
  }

  Future<void> _fetchPage({String? fromDate, String? toDate}) async {
    state = state.copyWith(
      isLoading: true,
      errorMessage: null,
      isConsentBlocked: false,
    );
    try {
      final report = await _repository.fetchSelfAttendance(
        fromDate: fromDate,
        toDate: toDate,
        limit: 31,
        offset: 0,
      );
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoading: false,
        isConsentBlocked: false,
        report: report,
        items: report.items,
      );
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoading: false,
        isConsentBlocked: err.code == 'CONSENT_REQUIRED',
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      if (!mounted) {
        return;
      }
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load attendance right now.',
      );
    }
  }
}

/// Provides the Student portal controller scoped cleanly to the authenticated user session.
final studentPortalControllerProvider =
    StateNotifierProvider<StudentPortalController, StudentPortalState>((ref) {
  final userId = ref.watch(authControllerProvider.select((s) => s.user?.id));
  final repo = ref.watch(studentRepositoryProvider);
  final controller = StudentPortalController(repo);
  if (userId != null) {
    Future.microtask(controller.loadAttendance);
  }
  return controller;
});
