// Riverpod controllers for Student Daily Quiz, Results, and Study Mode screens.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import '../../../core/network/api_error.dart';
import '../data/student_assessments_repository.dart';
import '../data/student_homework_doubts_repository.dart';
import '../domain/student_assessments_models.dart';
import '../domain/student_homework_doubts_models.dart';

const _unset = Object();
const _uuid = Uuid();

class StudentQuizzesListState {
  const StudentQuizzesListState({
    this.isLoading = false,
    this.quizzes = const [],
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final List<StudentQuizSummary> quizzes;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentQuizzesListState copyWith({
    bool? isLoading,
    List<StudentQuizSummary>? quizzes,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentQuizzesListState(
      isLoading: isLoading ?? this.isLoading,
      quizzes: quizzes ?? this.quizzes,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentQuizzesListController extends StateNotifier<StudentQuizzesListState> {
  StudentQuizzesListController(this._repo) : super(const StudentQuizzesListState()) {
    load();
  }

  final StudentAssessmentsRepository _repo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final list = await _repo.listQuizzes();
      state = state.copyWith(isLoading: false, quizzes: list);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true, quizzes: const []);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load published quizzes right now.',
      );
    }
  }
}

final studentQuizzesListControllerProvider = StateNotifierProvider.autoDispose<
    StudentQuizzesListController, StudentQuizzesListState>(
  (ref) => StudentQuizzesListController(ref.watch(studentAssessmentsRepositoryProvider)),
);

class StudentQuizPlayState {
  const StudentQuizPlayState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.detail,
    this.answers = const {},
    this.clientRequestId = '',
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final StudentQuizDetail? detail;
  final Map<String, String> answers;
  final String clientRequestId;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentQuizPlayState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    Object? detail = _unset,
    Map<String, String>? answers,
    String? clientRequestId,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentQuizPlayState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      detail: identical(detail, _unset) ? this.detail : detail as StudentQuizDetail?,
      answers: answers ?? this.answers,
      clientRequestId: clientRequestId ?? this.clientRequestId,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentQuizPlayController extends StateNotifier<StudentQuizPlayState> {
  StudentQuizPlayController(this._repo, this.quizId)
      : super(StudentQuizPlayState(clientRequestId: _uuid.v4())) {
    load();
  }

  final StudentAssessmentsRepository _repo;
  final String quizId;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final detail = await _repo.fetchQuizDetail(quizId: quizId);
      state = state.copyWith(isLoading: false, detail: detail);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true, detail: null);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load quiz questions right now.',
      );
    }
  }

  void setAnswer(String questionId, String value) {
    final next = Map<String, String>.from(state.answers);
    next[questionId] = value;
    state = state.copyWith(answers: next, errorMessage: null);
  }

  Future<bool> submit() async {
    final detail = state.detail;
    if (detail == null) {
      return false;
    }
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final result = await _repo.submitQuiz(
        quizId: quizId,
        answers: state.answers,
        clientRequestId: state.clientRequestId,
      );
      state = state.copyWith(
        isSubmitting: false,
        detail: StudentQuizDetail(
          id: detail.id,
          subjectId: detail.subjectId,
          subjectName: detail.subjectName,
          title: detail.title,
          quizType: detail.quizType,
          quizDate: detail.quizDate,
          totalMarks: detail.totalMarks,
          questions: detail.questions,
          attempt: result,
        ),
      );
      return true;
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isSubmitting: false, isConsentBlocked: true);
      } else {
        state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      }
      return false;
    }
  }
}

final studentQuizPlayControllerProvider = StateNotifierProvider.autoDispose
    .family<StudentQuizPlayController, StudentQuizPlayState, String>(
  (ref, quizId) =>
      StudentQuizPlayController(ref.watch(studentAssessmentsRepositoryProvider), quizId),
);

class StudentResultsState {
  const StudentResultsState({
    this.isLoading = false,
    this.overview,
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoading;
  final StudentResultsOverview? overview;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentResultsState copyWith({
    bool? isLoading,
    Object? overview = _unset,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentResultsState(
      isLoading: isLoading ?? this.isLoading,
      overview:
          identical(overview, _unset) ? this.overview : overview as StudentResultsOverview?,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentResultsController extends StateNotifier<StudentResultsState> {
  StudentResultsController(this._repo) : super(const StudentResultsState()) {
    load();
  }

  final StudentAssessmentsRepository _repo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, isConsentBlocked: false, errorMessage: null);
    try {
      final res = await _repo.fetchResults();
      state = state.copyWith(isLoading: false, overview: res);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoading: false, isConsentBlocked: true, overview: null);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
      }
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load published results right now.',
      );
    }
  }
}

final studentResultsControllerProvider =
    StateNotifierProvider.autoDispose<StudentResultsController, StudentResultsState>(
  (ref) => StudentResultsController(ref.watch(studentAssessmentsRepositoryProvider)),
);

class StudentStudyModeState {
  const StudentStudyModeState({
    this.isLoadingSubjects = false,
    this.isRequestingHint = false,
    this.subjects = const [],
    this.hint,
    this.hintsDisabledBySchool = false,
    this.isConsentBlocked = false,
    this.errorMessage,
  });

  final bool isLoadingSubjects;
  final bool isRequestingHint;
  final List<StudentSectionSubject> subjects;
  final StudyModeHint? hint;
  final bool hintsDisabledBySchool;
  final bool isConsentBlocked;
  final String? errorMessage;

  StudentStudyModeState copyWith({
    bool? isLoadingSubjects,
    bool? isRequestingHint,
    List<StudentSectionSubject>? subjects,
    Object? hint = _unset,
    bool? hintsDisabledBySchool,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
  }) {
    return StudentStudyModeState(
      isLoadingSubjects: isLoadingSubjects ?? this.isLoadingSubjects,
      isRequestingHint: isRequestingHint ?? this.isRequestingHint,
      subjects: subjects ?? this.subjects,
      hint: identical(hint, _unset) ? this.hint : hint as StudyModeHint?,
      hintsDisabledBySchool: hintsDisabledBySchool ?? this.hintsDisabledBySchool,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentStudyModeController extends StateNotifier<StudentStudyModeState> {
  StudentStudyModeController(this._repo, this._hwRepo)
      : super(const StudentStudyModeState()) {
    loadSubjects();
  }

  final StudentAssessmentsRepository _repo;
  final StudentHomeworkDoubtsRepository _hwRepo;

  Future<void> loadSubjects() async {
    state = state.copyWith(isLoadingSubjects: true, isConsentBlocked: false, errorMessage: null);
    try {
      final list = await _hwRepo.fetchSubjects();
      state = state.copyWith(isLoadingSubjects: false, subjects: list);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isLoadingSubjects: false, isConsentBlocked: true);
      } else {
        state = state.copyWith(
          isLoadingSubjects: false,
          errorMessage: formatFriendlyApiError(err),
        );
      }
    } catch (_) {
      state = state.copyWith(
        isLoadingSubjects: false,
        errorMessage: 'Unable to load subjects for Study Mode right now.',
      );
    }
  }

  Future<void> askHint({
    required String subjectId,
    required String taskTitle,
    String? chapterTitle,
  }) async {
    state = state.copyWith(
      isRequestingHint: true,
      hintsDisabledBySchool: false,
      isConsentBlocked: false,
      errorMessage: null,
    );
    try {
      final hint = await _repo.requestStudyHint(
        subjectId: subjectId,
        taskTitle: taskTitle,
        chapterTitle: chapterTitle,
      );
      state = state.copyWith(isRequestingHint: false, hint: hint);
    } on ApiError catch (err) {
      if (err.statusCode == 403 && err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(isRequestingHint: false, isConsentBlocked: true, hint: null);
      } else if (err.statusCode == 403 && err.code == 'AI_STUDY_HINTS_DISABLED') {
        state = state.copyWith(
          isRequestingHint: false,
          hintsDisabledBySchool: true,
          hint: null,
        );
      } else {
        state = state.copyWith(
          isRequestingHint: false,
          errorMessage: formatFriendlyApiError(err),
        );
      }
    }
  }
}

final studentStudyModeControllerProvider =
    StateNotifierProvider.autoDispose<StudentStudyModeController, StudentStudyModeState>(
  (ref) => StudentStudyModeController(
    ref.watch(studentAssessmentsRepositoryProvider),
    ref.watch(studentHomeworkDoubtsRepositoryProvider),
  ),
);
