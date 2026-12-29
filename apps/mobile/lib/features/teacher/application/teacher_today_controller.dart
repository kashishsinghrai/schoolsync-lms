// Riverpod state notifier loading assigned sections for Teacher Today and section picker views.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../data/teacher_repository.dart';
import '../domain/teacher_models.dart';

/// Immutable state for the teacher's assigned sections list.
class TeacherTodayState {
  const TeacherTodayState({
    this.isLoading = false,
    this.sections = const [],
    this.total = 0,
    this.errorMessage,
  });

  final bool isLoading;
  final List<TeacherSectionSummary> sections;
  final int total;
  final String? errorMessage;

  TeacherTodayState copyWith({
    bool? isLoading,
    List<TeacherSectionSummary>? sections,
    int? total,
    String? errorMessage,
    bool clearError = false,
  }) {
    return TeacherTodayState(
      isLoading: isLoading ?? this.isLoading,
      sections: sections ?? this.sections,
      total: total ?? this.total,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

/// Manages fetching and refreshing assigned sections for the signed-in teacher.
class TeacherTodayController extends AutoDisposeNotifier<TeacherTodayState> {
  TeacherRepository get _repository => ref.read(teacherRepositoryProvider);

  @override
  TeacherTodayState build() {
    Future.microtask(loadSections);
    return const TeacherTodayState(isLoading: true);
  }

  /// Loads active teacher section assignments across pagination boundaries cleanly.
  Future<void> loadSections() async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      const pageLimit = 100;
      final firstPage = await _repository.listSections(limit: pageLimit, offset: 0);
      final items = List<TeacherSectionSummary>.from(firstPage.items);
      var offset = items.length;
      while (offset < firstPage.total) {
        final nextPage = await _repository.listSections(limit: pageLimit, offset: offset);
        if (nextPage.items.isEmpty) {
          break;
        }
        items.addAll(nextPage.items);
        offset += nextPage.items.length;
      }
      state = TeacherTodayState(
        isLoading: false,
        sections: items,
        total: firstPage.total,
      );
    } on ApiError catch (err) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Could not load your assigned sections right now.',
      );
    }
  }
}

final teacherTodayControllerProvider =
    NotifierProvider.autoDispose<TeacherTodayController, TeacherTodayState>(
  TeacherTodayController.new,
);
