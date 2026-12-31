// Riverpod controllers for Student Mind Maps and Prediction Model Paper practice.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../data/phase7c_study_repository.dart';
import '../domain/phase7c_study_models.dart';

const _unset = Object();

class StudentMindMapsState {
  const StudentMindMapsState({
    this.isLoading = false,
    this.items = const [],
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final List<StudentMindMapItem> items;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentMindMapsState copyWith({
    bool? isLoading,
    List<StudentMindMapItem>? items,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentMindMapsState(
      isLoading: isLoading ?? this.isLoading,
      items: items ?? this.items,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentMindMapsController extends StateNotifier<StudentMindMapsState> {
  StudentMindMapsController(this._repo) : super(const StudentMindMapsState()) {
    load();
  }

  final StudentPhase7CRepository _repo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final list = await _repo.listMindMaps();
      state = state.copyWith(isLoading: false, items: list);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true, items: const []);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load concept mind maps right now.',
      );
    }
  }
}

final studentMindMapsControllerProvider =
    StateNotifierProvider.autoDispose<StudentMindMapsController, StudentMindMapsState>(
  (ref) => StudentMindMapsController(ref.watch(studentPhase7CRepositoryProvider)),
);

class StudentModelPapersListState {
  const StudentModelPapersListState({
    this.isLoading = false,
    this.items = const [],
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final List<StudentModelPaperSummary> items;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentModelPapersListState copyWith({
    bool? isLoading,
    List<StudentModelPaperSummary>? items,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentModelPapersListState(
      isLoading: isLoading ?? this.isLoading,
      items: items ?? this.items,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentModelPapersListController
    extends StateNotifier<StudentModelPapersListState> {
  StudentModelPapersListController(this._repo)
      : super(const StudentModelPapersListState()) {
    load();
  }

  final StudentPhase7CRepository _repo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final list = await _repo.listModelPapers();
      state = state.copyWith(isLoading: false, items: list);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true, items: const []);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load practice model papers right now.',
      );
    }
  }
}

final studentModelPapersListControllerProvider = StateNotifierProvider.autoDispose<
    StudentModelPapersListController, StudentModelPapersListState>(
  (ref) =>
      StudentModelPapersListController(ref.watch(studentPhase7CRepositoryProvider)),
);

class StudentModelPaperPracticeState {
  const StudentModelPaperPracticeState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.detail,
    this.answers = const {},
    this.submitResult,
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final StudentModelPaperDetail? detail;
  final Map<int, String> answers;
  final StudentModelPaperSubmitResult? submitResult;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentModelPaperPracticeState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    Object? detail = _unset,
    Map<int, String>? answers,
    Object? submitResult = _unset,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentModelPaperPracticeState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      detail: identical(detail, _unset) ? this.detail : detail as StudentModelPaperDetail?,
      answers: answers ?? this.answers,
      submitResult: identical(submitResult, _unset)
          ? this.submitResult
          : submitResult as StudentModelPaperSubmitResult?,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentModelPaperPracticeController
    extends StateNotifier<StudentModelPaperPracticeState> {
  StudentModelPaperPracticeController(this._repo, this.paperId)
      : super(const StudentModelPaperPracticeState()) {
    load();
  }

  final StudentPhase7CRepository _repo;
  final String paperId;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final detail = await _repo.fetchModelPaperDetail(paperId: paperId);
      state = state.copyWith(isLoading: false, detail: detail);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to open this practice paper right now.',
      );
    }
  }

  void setAnswer(int questionNo, String value) {
    final updated = Map<int, String>.from(state.answers);
    if (value.isEmpty) {
      updated.remove(questionNo);
    } else {
      updated[questionNo] = value;
    }
    state = state.copyWith(answers: updated);
  }

  Future<bool> submit() async {
    if (state.isSubmitting) {
      return false;
    }
    if (state.answers.isEmpty) {
      state = state.copyWith(
        errorMessage: 'Answer at least one question before submitting.',
      );
      return false;
    }
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final result = await _repo.submitModelPaperPractice(
        paperId: paperId,
        answers: state.answers,
      );
      state = state.copyWith(isSubmitting: false, submitResult: result);
      return true;
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isSubmitting: false, isConsentBlocked: true);
      } else {
        state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      }
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: 'Could not check practice responses right now.',
      );
      return false;
    }
  }
}

final studentModelPaperPracticeControllerProvider = StateNotifierProvider.autoDispose
    .family<StudentModelPaperPracticeController, StudentModelPaperPracticeState, String>(
  (ref, paperId) => StudentModelPaperPracticeController(
    ref.watch(studentPhase7CRepositoryProvider),
    paperId,
  ),
);
