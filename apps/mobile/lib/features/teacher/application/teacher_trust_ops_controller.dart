// Riverpod controller for assigned Teacher Concerns and personal Trust SLA status.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../parent/domain/trust_ops_models.dart';
import '../data/teacher_trust_ops_repository.dart';

const _unset = Object();

class TeacherTrustOpsState {
  const TeacherTrustOpsState({
    this.isLoading = false,
    this.isSaving = false,
    this.concerns,
    this.scorecard,
    this.selectedDetail,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSaving;
  final ConcernListResponse? concerns;
  final TrustDashboardScorecard? scorecard;
  final ConcernDetailResponse? selectedDetail;
  final String? errorMessage;

  TeacherTrustOpsState copyWith({
    bool? isLoading,
    bool? isSaving,
    Object? concerns = _unset,
    Object? scorecard = _unset,
    Object? selectedDetail = _unset,
    Object? errorMessage = _unset,
  }) {
    return TeacherTrustOpsState(
      isLoading: isLoading ?? this.isLoading,
      isSaving: isSaving ?? this.isSaving,
      concerns: identical(concerns, _unset)
          ? this.concerns
          : concerns as ConcernListResponse?,
      scorecard: identical(scorecard, _unset)
          ? this.scorecard
          : scorecard as TrustDashboardScorecard?,
      selectedDetail: identical(selectedDetail, _unset)
          ? this.selectedDetail
          : selectedDetail as ConcernDetailResponse?,
      errorMessage: identical(errorMessage, _unset)
          ? this.errorMessage
          : errorMessage as String?,
    );
  }
}

class TeacherTrustOpsController extends StateNotifier<TeacherTrustOpsState> {
  TeacherTrustOpsController(this._repo) : super(const TeacherTrustOpsState()) {
    load();
  }

  final TeacherTrustOpsRepository _repo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final results = await Future.wait<Object>([
        _repo.fetchAssignedConcerns(),
        _repo.fetchTeacherTrustSlas(),
      ]);
      state = state.copyWith(
        isLoading: false,
        concerns: results[0] as ConcernListResponse,
        scorecard: results[1] as TrustDashboardScorecard,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load assigned concerns and Trust SLAs right now.',
      );
    }
  }

  Future<ConcernDetailResponse?> openDetail(String concernId) async {
    try {
      final detail = await _repo.fetchConcernDetail(concernId: concernId);
      state = state.copyWith(selectedDetail: detail, errorMessage: null);
      return detail;
    } on ApiError catch (err) {
      state = state.copyWith(errorMessage: formatFriendlyApiError(err));
      return null;
    } catch (_) {
      state = state.copyWith(errorMessage: 'Unable to open concern ticket.');
      return null;
    }
  }

  Future<bool> respondToConcern({
    required ConcernDetailResponse current,
    ConcernStatus? status,
    String? noteText,
    String? resolutionSummary,
  }) async {
    state = state.copyWith(isSaving: true, errorMessage: null);
    try {
      final updated = await _repo.updateConcern(
        concernId: current.id,
        expectedVersion: current.version,
        status: status,
        noteText: noteText,
        resolutionSummary: resolutionSummary,
      );
      state = state.copyWith(isSaving: false, selectedDetail: updated);
      await load();
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(
        isSaving: false,
        errorMessage: formatFriendlyApiError(err),
      );
      return false;
    } catch (_) {
      state = state.copyWith(
        isSaving: false,
        errorMessage: 'Could not save concern update right now.',
      );
      return false;
    }
  }
}

final teacherTrustOpsControllerProvider = StateNotifierProvider.autoDispose<
    TeacherTrustOpsController, TeacherTrustOpsState>(
  (ref) => TeacherTrustOpsController(ref.watch(teacherTrustOpsRepositoryProvider)),
);
