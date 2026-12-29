// Riverpod state controller managing Student Learning Resources and Lesson Check submission.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../data/student_academics_repository.dart';
import '../domain/student_academics_models.dart';

const _unset = Object();

class StudentResourcesState {
  const StudentResourcesState({
    this.isLoading = false,
    this.isSubmittingCheck = false,
    this.feed,
    this.isConsentBlocked = false,
    this.errorMessage,
    this.savedFeedback,
  });

  final bool isLoading;
  final bool isSubmittingCheck;
  final StudentResourcesFeed? feed;
  final bool isConsentBlocked;
  final String? errorMessage;
  final String? savedFeedback;

  StudentResourcesState copyWith({
    bool? isLoading,
    bool? isSubmittingCheck,
    Object? feed = _unset,
    bool? isConsentBlocked,
    Object? errorMessage = _unset,
    Object? savedFeedback = _unset,
  }) {
    return StudentResourcesState(
      isLoading: isLoading ?? this.isLoading,
      isSubmittingCheck: isSubmittingCheck ?? this.isSubmittingCheck,
      feed: identical(feed, _unset) ? this.feed : feed as StudentResourcesFeed?,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      savedFeedback:
          identical(savedFeedback, _unset) ? this.savedFeedback : savedFeedback as String?,
    );
  }
}

class StudentResourcesController extends StateNotifier<StudentResourcesState> {
  StudentResourcesController(this._repo) : super(const StudentResourcesState());

  final StudentAcademicsRepository _repo;

  Future<void> loadFeed() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final feed = await _repo.fetchResourcesFeed();
      state = state.copyWith(
        isLoading: false,
        isConsentBlocked: false,
        feed: feed,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentResourcesState(
          isLoading: false,
          isConsentBlocked: true,
        );
        return;
      }
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load learning resources right now.',
      );
    }
  }

  Future<bool> submitLessonCheck({
    required String topicId,
    required UnderstandingLevel understandingLevel,
    String? trickyNote,
  }) async {
    state = state.copyWith(isSubmittingCheck: true, errorMessage: null, savedFeedback: null);
    try {
      await _repo.submitLessonCheck(
        topicId: topicId,
        understandingLevel: understandingLevel,
        trickyNote: trickyNote,
      );
      final refreshed = await _repo.fetchResourcesFeed();
      state = state.copyWith(
        isSubmittingCheck: false,
        feed: refreshed,
        savedFeedback: 'Saved',
      );
      return true;
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = const StudentResourcesState(
          isSubmittingCheck: false,
          isConsentBlocked: true,
        );
        return false;
      }
      state = state.copyWith(
        isSubmittingCheck: false,
        errorMessage: formatFriendlyApiError(err),
      );
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmittingCheck: false,
        errorMessage: 'Could not save lesson check right now.',
      );
      return false;
    }
  }
}

final studentResourcesControllerProvider =
    StateNotifierProvider<StudentResourcesController, StudentResourcesState>((ref) {
  final authState = ref.watch(authControllerProvider);
  final repo = ref.watch(studentAcademicsRepositoryProvider);
  final controller = StudentResourcesController(repo);
  if (authState.status == AuthStatus.authenticated) {
    Future.microtask(controller.loadFeed);
  }
  return controller;
});
