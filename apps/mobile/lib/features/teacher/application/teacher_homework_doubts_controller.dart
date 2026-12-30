// Riverpod controllers managing Teacher homework creation, submission grading, and doubts queue.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../data/syllabus_repository.dart';
import '../data/teacher_homework_doubts_repository.dart';
import '../domain/homework_doubts_models.dart';
import '../domain/syllabus_models.dart';

const _unset = Object();

class TeacherSectionHomeworkState {
  const TeacherSectionHomeworkState({
    this.isLoading = false,
    this.isCreating = false,
    this.items = const [],
    this.subjects = const [],
    this.errorMessage,
  });

  final bool isLoading;
  final bool isCreating;
  final List<TeacherHomeworkItem> items;
  final List<TeacherSyllabusAssignment> subjects;
  final String? errorMessage;

  TeacherSectionHomeworkState copyWith({
    bool? isLoading,
    bool? isCreating,
    List<TeacherHomeworkItem>? items,
    List<TeacherSyllabusAssignment>? subjects,
    Object? errorMessage = _unset,
  }) {
    return TeacherSectionHomeworkState(
      isLoading: isLoading ?? this.isLoading,
      isCreating: isCreating ?? this.isCreating,
      items: items ?? this.items,
      subjects: subjects ?? this.subjects,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class TeacherSectionHomeworkController
    extends StateNotifier<TeacherSectionHomeworkState> {
  TeacherSectionHomeworkController(this._repo, this._syllabusRepo, this.sectionId)
      : super(const TeacherSectionHomeworkState()) {
    load();
  }

  final TeacherHomeworkDoubtsRepository _repo;
  final TeacherSyllabusRepository _syllabusRepo;
  final String sectionId;

  Future<void> load({String? subjectId}) async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final results = await Future.wait([
        _repo.fetchSectionHomework(sectionId: sectionId, subjectId: subjectId),
        _syllabusRepo.listAssignments(),
      ]);
      final hw = results[0] as List<TeacherHomeworkItem>;
      final allAssign = results[1] as List<TeacherSyllabusAssignment>;
      final secSubjects = allAssign.where((a) => a.sectionId == sectionId).toList();
      state = state.copyWith(
        isLoading: false,
        items: hw,
        subjects: secSubjects,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load homework list.',
      );
    }
  }

  Future<bool> createHomework({
    required String subjectId,
    required String title,
    required String instructions,
    required DateTime dueAt,
    int? maxMarks,
    List<String> attachmentKeys = const [],
  }) async {
    state = state.copyWith(isCreating: true, errorMessage: null);
    try {
      await _repo.createHomework(
        sectionId: sectionId,
        subjectId: subjectId,
        title: title,
        instructions: instructions,
        dueAt: dueAt,
        maxMarks: maxMarks,
        attachmentKeys: attachmentKeys,
      );
      final refreshed = await _repo.fetchSectionHomework(sectionId: sectionId);
      state = state.copyWith(isCreating: false, items: refreshed);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isCreating: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(
        isCreating: false,
        errorMessage: 'Could not save homework task.',
      );
      return false;
    }
  }
}

final teacherSectionHomeworkControllerProvider = StateNotifierProvider.autoDispose
    .family<TeacherSectionHomeworkController, TeacherSectionHomeworkState, String>(
  (ref, sectionId) => TeacherSectionHomeworkController(
    ref.watch(teacherHomeworkDoubtsRepositoryProvider),
    ref.watch(teacherSyllabusRepositoryProvider),
    sectionId,
  ),
);

class TeacherHomeworkSubmissionsState {
  const TeacherHomeworkSubmissionsState({
    this.isLoading = false,
    this.isSaving = false,
    this.page,
    this.errorMessage,
    this.bannerMessage,
  });

  final bool isLoading;
  final bool isSaving;
  final TeacherHomeworkSubmissionsPage? page;
  final String? errorMessage;
  final String? bannerMessage;

  TeacherHomeworkSubmissionsState copyWith({
    bool? isLoading,
    bool? isSaving,
    Object? page = _unset,
    Object? errorMessage = _unset,
    Object? bannerMessage = _unset,
  }) {
    return TeacherHomeworkSubmissionsState(
      isLoading: isLoading ?? this.isLoading,
      isSaving: isSaving ?? this.isSaving,
      page: identical(page, _unset) ? this.page : page as TeacherHomeworkSubmissionsPage?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      bannerMessage:
          identical(bannerMessage, _unset) ? this.bannerMessage : bannerMessage as String?,
    );
  }
}

class TeacherHomeworkSubmissionsController
    extends StateNotifier<TeacherHomeworkSubmissionsState> {
  TeacherHomeworkSubmissionsController(this._repo, this.homeworkId)
      : super(const TeacherHomeworkSubmissionsState()) {
    load();
  }

  final TeacherHomeworkDoubtsRepository _repo;
  final String homeworkId;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final page = await _repo.fetchHomeworkSubmissions(homeworkId: homeworkId);
      state = state.copyWith(isLoading: false, page: page);
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(isLoading: false, errorMessage: 'Unable to load submissions.');
    }
  }

  Future<bool> grade({
    required String submissionId,
    required String status,
    int? score,
    String? feedback,
  }) async {
    state = state.copyWith(isSaving: true, errorMessage: null, bannerMessage: null);
    try {
      await _repo.gradeSubmission(
        submissionId: submissionId,
        status: status,
        score: score,
        teacherFeedback: feedback,
      );
      final page = await _repo.fetchHomeworkSubmissions(homeworkId: homeworkId);
      state = state.copyWith(isSaving: false, page: page);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSaving: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSaving: false, errorMessage: 'Could not save grade.');
      return false;
    }
  }

  Future<bool> sendReminder(String studentId, String successMessage) async {
    state = state.copyWith(isSaving: true, errorMessage: null, bannerMessage: null);
    try {
      await _repo.sendHomeworkReminder(homeworkId: homeworkId, studentId: studentId);
      final page = await _repo.fetchHomeworkSubmissions(homeworkId: homeworkId);
      state = state.copyWith(isSaving: false, page: page, bannerMessage: successMessage);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSaving: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSaving: false, errorMessage: 'Could not record reminder.');
      return false;
    }
  }
}

final teacherHomeworkSubmissionsControllerProvider = StateNotifierProvider.autoDispose
    .family<TeacherHomeworkSubmissionsController, TeacherHomeworkSubmissionsState, String>(
  (ref, homeworkId) => TeacherHomeworkSubmissionsController(
    ref.watch(teacherHomeworkDoubtsRepositoryProvider),
    homeworkId,
  ),
);

class TeacherDoubtsState {
  const TeacherDoubtsState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.statusFilter,
    this.threads = const [],
    this.activeAiDraft,
    this.draftingThreadId,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final DoubtThreadStatus? statusFilter;
  final List<TeacherDoubtItem> threads;
  final TeacherDoubtAiDraft? activeAiDraft;
  final String? draftingThreadId;
  final String? errorMessage;

  TeacherDoubtsState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    Object? statusFilter = _unset,
    List<TeacherDoubtItem>? threads,
    Object? activeAiDraft = _unset,
    Object? draftingThreadId = _unset,
    Object? errorMessage = _unset,
  }) {
    return TeacherDoubtsState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      statusFilter: identical(statusFilter, _unset)
          ? this.statusFilter
          : statusFilter as DoubtThreadStatus?,
      threads: threads ?? this.threads,
      activeAiDraft: identical(activeAiDraft, _unset)
          ? this.activeAiDraft
          : activeAiDraft as TeacherDoubtAiDraft?,
      draftingThreadId: identical(draftingThreadId, _unset)
          ? this.draftingThreadId
          : draftingThreadId as String?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class TeacherDoubtsController extends StateNotifier<TeacherDoubtsState> {
  TeacherDoubtsController(this._repo) : super(const TeacherDoubtsState()) {
    load();
  }

  final TeacherHomeworkDoubtsRepository _repo;

  Future<void> load({DoubtThreadStatus? statusFilter, bool clearFilter = false}) async {
    final nextFilter = clearFilter ? null : (statusFilter ?? state.statusFilter);
    state = state.copyWith(isLoading: true, statusFilter: nextFilter, errorMessage: null);
    try {
      final items = await _repo.listTeacherDoubts(status: nextFilter);
      state = state.copyWith(isLoading: false, threads: items, errorMessage: null);
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(isLoading: false, errorMessage: 'Unable to load doubts queue.');
    }
  }

  Future<TeacherDoubtAiDraft?> generateAiDraft(String threadId) async {
    state = state.copyWith(draftingThreadId: threadId, errorMessage: null);
    try {
      final draft = await _repo.generateDoubtAiDraft(threadId: threadId);
      final refreshed = await _repo.listTeacherDoubts(status: state.statusFilter);
      state = state.copyWith(
        draftingThreadId: null,
        activeAiDraft: draft,
        threads: refreshed,
      );
      return draft;
    } on ApiError catch (err) {
      state = state.copyWith(
        draftingThreadId: null,
        errorMessage: formatFriendlyApiError(err),
      );
      return null;
    } catch (_) {
      state = state.copyWith(
        draftingThreadId: null,
        errorMessage: 'Unable to generate reply draft.',
      );
      return null;
    }
  }

  Future<bool> sendReply({
    required String threadId,
    required String body,
    bool aiAssistedDraft = false,
    List<String> attachmentKeys = const [],
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      await _repo.replyToDoubt(
        threadId: threadId,
        body: body,
        attachmentKeys: attachmentKeys,
        aiAssistedDraft: aiAssistedDraft,
      );
      final refreshed = await _repo.listTeacherDoubts(status: state.statusFilter);
      state = state.copyWith(isSubmitting: false, threads: refreshed, activeAiDraft: null);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSubmitting: false, errorMessage: 'Could not send reply.');
      return false;
    }
  }

  Future<bool> resolve(String threadId) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      await _repo.resolveDoubt(threadId: threadId);
      final refreshed = await _repo.listTeacherDoubts(status: state.statusFilter);
      state = state.copyWith(isSubmitting: false, threads: refreshed);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSubmitting: false, errorMessage: 'Could not resolve doubt.');
      return false;
    }
  }
}

final teacherDoubtsControllerProvider =
    StateNotifierProvider.autoDispose<TeacherDoubtsController, TeacherDoubtsState>(
  (ref) => TeacherDoubtsController(ref.watch(teacherHomeworkDoubtsRepositoryProvider)),
);
