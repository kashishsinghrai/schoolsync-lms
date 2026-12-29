// Riverpod state controllers for Teacher Syllabus Plan and Teacher Lesson Page workflows.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../data/syllabus_repository.dart';
import '../domain/syllabus_models.dart';

const _unset = Object();

class TeacherSyllabusPlanState {
  const TeacherSyllabusPlanState({
    this.isLoading = false,
    this.isMutating = false,
    this.plan,
    this.selectedSubjectId,
    this.errorMessage,
    this.statusBanner,
  });

  final bool isLoading;
  final bool isMutating;
  final TeacherSyllabusPlan? plan;
  final String? selectedSubjectId;
  final String? errorMessage;
  final String? statusBanner;

  TeacherSyllabusPlanState copyWith({
    bool? isLoading,
    bool? isMutating,
    Object? plan = _unset,
    Object? selectedSubjectId = _unset,
    Object? errorMessage = _unset,
    Object? statusBanner = _unset,
  }) {
    return TeacherSyllabusPlanState(
      isLoading: isLoading ?? this.isLoading,
      isMutating: isMutating ?? this.isMutating,
      plan: identical(plan, _unset) ? this.plan : plan as TeacherSyllabusPlan?,
      selectedSubjectId: identical(selectedSubjectId, _unset)
          ? this.selectedSubjectId
          : selectedSubjectId as String?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      statusBanner:
          identical(statusBanner, _unset) ? this.statusBanner : statusBanner as String?,
    );
  }
}

class TeacherSyllabusPlanController
    extends AutoDisposeFamilyNotifier<TeacherSyllabusPlanState, String> {
  TeacherSyllabusRepository get _repo => ref.read(teacherSyllabusRepositoryProvider);

  @override
  TeacherSyllabusPlanState build(String sectionId) {
    Future.microtask(() => load(sectionId: sectionId));
    return const TeacherSyllabusPlanState(isLoading: true);
  }

  Future<void> load({String? sectionId, String? subjectId}) async {
    final targetSectionId = sectionId ?? arg;
    state = state.copyWith(
      isLoading: true,
      selectedSubjectId: subjectId,
      errorMessage: null,
    );
    try {
      final plan = await _repo.fetchSectionSyllabus(
        sectionId: targetSectionId,
        subjectId: subjectId,
      );
      state = state.copyWith(
        isLoading: false,
        plan: plan,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load syllabus plan right now.',
      );
    }
  }

  Future<bool> markTopicTaughtToday(String topicId) async {
    state = state.copyWith(isMutating: true, errorMessage: null, statusBanner: null);
    try {
      await _repo.markTopicTaught(topicId: topicId);
      final refreshed = await _repo.fetchSectionSyllabus(
        sectionId: arg,
        subjectId: state.selectedSubjectId,
      );
      state = state.copyWith(
        isMutating: false,
        plan: refreshed,
        statusBanner: 'Topic marked taught.',
      );
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isMutating: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(
        isMutating: false,
        errorMessage: 'Could not mark lesson taught right now.',
      );
      return false;
    }
  }
}

final teacherSyllabusPlanControllerProvider = AutoDisposeNotifierProviderFamily<
    TeacherSyllabusPlanController, TeacherSyllabusPlanState, String>(
  TeacherSyllabusPlanController.new,
);

typedef LessonRouteArgs = ({
  String topicId,
  String chapterId,
  String sectionId,
});

class TeacherLessonState {
  const TeacherLessonState({
    this.isLoading = false,
    this.isSavingNotes = false,
    this.isDraftingAi = false,
    this.topic,
    this.chapterTitle = '',
    this.resources = const [],
    this.checkSummary,
    this.aiDraft,
    this.errorMessage,
    this.feedbackMessage,
  });

  final bool isLoading;
  final bool isSavingNotes;
  final bool isDraftingAi;
  final SyllabusTopicSummary? topic;
  final String chapterTitle;
  final List<LearningResourceItem> resources;
  final LessonCheckSummary? checkSummary;
  final LessonAISummaryDraft? aiDraft;
  final String? errorMessage;
  final String? feedbackMessage;

  TeacherLessonState copyWith({
    bool? isLoading,
    bool? isSavingNotes,
    bool? isDraftingAi,
    Object? topic = _unset,
    String? chapterTitle,
    List<LearningResourceItem>? resources,
    Object? checkSummary = _unset,
    Object? aiDraft = _unset,
    Object? errorMessage = _unset,
    Object? feedbackMessage = _unset,
  }) {
    return TeacherLessonState(
      isLoading: isLoading ?? this.isLoading,
      isSavingNotes: isSavingNotes ?? this.isSavingNotes,
      isDraftingAi: isDraftingAi ?? this.isDraftingAi,
      topic: identical(topic, _unset) ? this.topic : topic as SyllabusTopicSummary?,
      chapterTitle: chapterTitle ?? this.chapterTitle,
      resources: resources ?? this.resources,
      checkSummary: identical(checkSummary, _unset)
          ? this.checkSummary
          : checkSummary as LessonCheckSummary?,
      aiDraft: identical(aiDraft, _unset) ? this.aiDraft : aiDraft as LessonAISummaryDraft?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      feedbackMessage: identical(feedbackMessage, _unset)
          ? this.feedbackMessage
          : feedbackMessage as String?,
    );
  }
}

class TeacherLessonController
    extends AutoDisposeFamilyNotifier<TeacherLessonState, LessonRouteArgs> {
  TeacherSyllabusRepository get _repo => ref.read(teacherSyllabusRepositoryProvider);

  @override
  TeacherLessonState build(LessonRouteArgs args) {
    Future.microtask(load);
    return const TeacherLessonState(isLoading: true);
  }

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final results = await Future.wait([
        _repo.fetchSectionSyllabus(sectionId: arg.sectionId),
        _repo.fetchChapterResources(chapterId: arg.chapterId),
        _repo.fetchTopicLessonChecks(topicId: arg.topicId),
      ]);
      final plan = results[0] as TeacherSyllabusPlan;
      final resources = results[1] as List<LearningResourceItem>;
      final checkSummary = results[2] as LessonCheckSummary;

      SyllabusTopicSummary? matchedTopic;
      var matchedChapterTitle = '';
      for (final chap in plan.chapters) {
        if (chap.id == arg.chapterId) {
          matchedChapterTitle = chap.title;
        }
        for (final t in chap.topics) {
          if (t.id == arg.topicId) {
            matchedTopic = t;
            matchedChapterTitle = chap.title;
            break;
          }
        }
      }

      state = state.copyWith(
        isLoading: false,
        topic: matchedTopic,
        chapterTitle: matchedChapterTitle,
        resources: resources,
        checkSummary: checkSummary,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load lesson details right now.',
      );
    }
  }

  Future<bool> saveNotes({
    required String summaryNotes,
    required bool summaryShared,
  }) async {
    state = state.copyWith(isSavingNotes: true, errorMessage: null, feedbackMessage: null);
    try {
      final updated = await _repo.updateTopicNotes(
        topicId: arg.topicId,
        summaryNotes: summaryNotes,
        summaryShared: summaryShared,
      );
      state = state.copyWith(
        isSavingNotes: false,
        topic: updated,
        feedbackMessage: 'Notes saved.',
      );
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSavingNotes: false, errorMessage: formatFriendlyApiError(err));
      return false;
    } catch (_) {
      state = state.copyWith(
        isSavingNotes: false,
        errorMessage: 'Unable to save lesson notes right now.',
      );
      return false;
    }
  }

  Future<void> generateAiDraft({required String rawOutline}) async {
    state = state.copyWith(isDraftingAi: true, errorMessage: null, feedbackMessage: null);
    try {
      final draft = await _repo.draftAiSummary(
        topicId: arg.topicId,
        rawOutline: rawOutline,
      );
      state = state.copyWith(
        isDraftingAi: false,
        aiDraft: draft,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isDraftingAi: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isDraftingAi: false,
        errorMessage: 'Assistant summary is unavailable right now. Continue editing manually.',
      );
    }
  }

  Future<void> setResourceApproval({
    required String resourceId,
    required ResourceApprovalState status,
  }) async {
    state = state.copyWith(errorMessage: null, feedbackMessage: null);
    try {
      final updated = await _repo.updateResourceStatus(
        resourceId: resourceId,
        status: status,
      );
      final updatedList = state.resources
          .map((item) => item.id == updated.id ? updated : item)
          .toList();
      state = state.copyWith(resources: updatedList);
    } on ApiError catch (err) {
      state = state.copyWith(errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(errorMessage: 'Could not update resource approval status.');
    }
  }
}

final teacherLessonControllerProvider = AutoDisposeNotifierProviderFamily<
    TeacherLessonController, TeacherLessonState, LessonRouteArgs>(
  TeacherLessonController.new,
);
