// Riverpod controllers managing consent-gated Student Homework submissions and Ask-a-Doubt threads.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../../shared/attachments/attachment_models.dart';
import '../data/student_homework_doubts_repository.dart';
import '../domain/student_homework_doubts_models.dart';

const _unset = Object();

class StudentHomeworkState {
  const StudentHomeworkState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.isConsentBlocked = false,
    this.items = const [],
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final bool isConsentBlocked;
  final List<StudentHomeworkTask> items;
  final String? errorMessage;

  StudentHomeworkState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    bool? isConsentBlocked,
    List<StudentHomeworkTask>? items,
    Object? errorMessage = _unset,
  }) {
    return StudentHomeworkState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      items: items ?? this.items,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentHomeworkController extends StateNotifier<StudentHomeworkState> {
  StudentHomeworkController(this._repo, this._attachmentRepo)
      : super(const StudentHomeworkState()) {
    load();
  }

  final StudentHomeworkDoubtsRepository _repo;
  final AttachmentRepository _attachmentRepo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final items = await _repo.fetchHomework();
      state = state.copyWith(isLoading: false, isConsentBlocked: false, items: items);
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentHomeworkState(isConsentBlocked: true);
        return;
      }
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(isLoading: false, errorMessage: 'Unable to load homework.');
    }
  }

  Future<bool> submit({
    required String homeworkId,
    String? submissionText,
    List<PickedAttachmentBytes> files = const [],
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final uploadedKeys = <String>[];
      for (final file in files) {
        final uploaded = await _attachmentRepo.uploadAttachment(file);
        uploadedKeys.add(uploaded.storageKey);
      }
      await _repo.submitHomework(
        homeworkId: homeworkId,
        submissionText: submissionText,
        attachmentKeys: uploadedKeys,
      );
      final refreshed = await _repo.fetchHomework();
      state = state.copyWith(isSubmitting: false, items: refreshed);
      return true;
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentHomeworkState(isConsentBlocked: true);
        return false;
      }
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: 'Unable to submit homework right now.',
      );
      return false;
    }
  }
}

final studentHomeworkControllerProvider =
    StateNotifierProvider.autoDispose<StudentHomeworkController, StudentHomeworkState>(
  (ref) => StudentHomeworkController(
    ref.watch(studentHomeworkDoubtsRepositoryProvider),
    ref.watch(attachmentRepositoryProvider),
  ),
);

class StudentDoubtsState {
  const StudentDoubtsState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.isConsentBlocked = false,
    this.subjects = const [],
    this.threads = const [],
    this.selectedDetail,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final bool isConsentBlocked;
  final List<StudentSectionSubject> subjects;
  final List<StudentDoubtSummary> threads;
  final StudentDoubtDetail? selectedDetail;
  final String? errorMessage;

  StudentDoubtsState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    bool? isConsentBlocked,
    List<StudentSectionSubject>? subjects,
    List<StudentDoubtSummary>? threads,
    Object? selectedDetail = _unset,
    Object? errorMessage = _unset,
  }) {
    return StudentDoubtsState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      subjects: subjects ?? this.subjects,
      threads: threads ?? this.threads,
      selectedDetail: identical(selectedDetail, _unset)
          ? this.selectedDetail
          : selectedDetail as StudentDoubtDetail?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class StudentDoubtsController extends StateNotifier<StudentDoubtsState> {
  StudentDoubtsController(this._repo, this._attachmentRepo)
      : super(const StudentDoubtsState()) {
    load();
  }

  final StudentHomeworkDoubtsRepository _repo;
  final AttachmentRepository _attachmentRepo;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final results = await Future.wait([
        _repo.fetchSubjects(),
        _repo.listDoubts(),
      ]);
      state = state.copyWith(
        isLoading: false,
        isConsentBlocked: false,
        subjects: results[0] as List<StudentSectionSubject>,
        threads: results[1] as List<StudentDoubtSummary>,
      );
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentDoubtsState(isConsentBlocked: true);
        return;
      }
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(isLoading: false, errorMessage: 'Unable to load doubts.');
    }
  }

  Future<void> openThread(String threadId) async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final detail = await _repo.fetchDoubtDetail(threadId: threadId);
      state = state.copyWith(isLoading: false, selectedDetail: detail);
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentDoubtsState(isConsentBlocked: true);
        return;
      }
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(isLoading: false, errorMessage: 'Unable to open doubt thread.');
    }
  }

  Future<StudentDoubtDetail?> createDoubt({
    required String subjectId,
    required String title,
    required String body,
    List<PickedAttachmentBytes> files = const [],
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final uploadedKeys = <String>[];
      for (final file in files) {
        final uploaded = await _attachmentRepo.uploadAttachment(file);
        uploadedKeys.add(uploaded.storageKey);
      }
      final detail = await _repo.createDoubt(
        subjectId: subjectId,
        title: title,
        body: body,
        attachmentKeys: uploadedKeys,
      );
      final refreshed = await _repo.listDoubts();
      state = state.copyWith(
        isSubmitting: false,
        threads: refreshed,
        selectedDetail: detail,
      );
      return detail;
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentDoubtsState(isConsentBlocked: true);
        return null;
      }
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return null;
    } catch (_) {
      state = state.copyWith(isSubmitting: false, errorMessage: 'Could not ask question.');
      return null;
    }
  }

  Future<bool> reply({
    required String threadId,
    required String body,
    List<PickedAttachmentBytes> files = const [],
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final uploadedKeys = <String>[];
      for (final file in files) {
        final uploaded = await _attachmentRepo.uploadAttachment(file);
        uploadedKeys.add(uploaded.storageKey);
      }
      final detail = await _repo.replyDoubt(
        threadId: threadId,
        body: body,
        attachmentKeys: uploadedKeys,
      );
      final refreshed = await _repo.listDoubts();
      state = state.copyWith(
        isSubmitting: false,
        threads: refreshed,
        selectedDetail: detail,
      );
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSubmitting: false, errorMessage: 'Could not send follow-up.');
      return false;
    }
  }

  Future<bool> resolve(String threadId) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      final detail = await _repo.resolveDoubt(threadId: threadId);
      final refreshed = await _repo.listDoubts();
      state = state.copyWith(
        isSubmitting: false,
        threads: refreshed,
        selectedDetail: detail,
      );
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(isSubmitting: false, errorMessage: 'Could not resolve thread.');
      return false;
    }
  }
}

final studentDoubtsControllerProvider =
    StateNotifierProvider.autoDispose<StudentDoubtsController, StudentDoubtsState>(
  (ref) => StudentDoubtsController(
    ref.watch(studentHomeworkDoubtsRepositoryProvider),
    ref.watch(attachmentRepositoryProvider),
  ),
);
