// Riverpod controllers for Teacher Question Paper Builder and Exam Marks Entry screens.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../data/syllabus_repository.dart';
import '../data/teacher_assessments_repository.dart';
import '../domain/syllabus_models.dart';
import '../domain/teacher_assessments_models.dart';

const _unset = Object();

class TeacherPaperBuilderState {
  const TeacherPaperBuilderState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.subjects = const [],
    this.chapters = const [],
    this.papers = const [],
    this.selectedPaperId,
    this.errorMessage,
    this.statusMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final List<TeacherSyllabusAssignment> subjects;
  final List<SyllabusChapterSummary> chapters;
  final List<TeacherQuestionPaper> papers;
  final String? selectedPaperId;
  final String? errorMessage;
  final String? statusMessage;

  TeacherQuestionPaper? get activePaper {
    if (papers.isEmpty) {
      return null;
    }
    if (selectedPaperId != null) {
      for (final paper in papers) {
        if (paper.id == selectedPaperId) {
          return paper;
        }
      }
    }
    return papers.first;
  }

  TeacherPaperBuilderState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    List<TeacherSyllabusAssignment>? subjects,
    List<SyllabusChapterSummary>? chapters,
    List<TeacherQuestionPaper>? papers,
    Object? selectedPaperId = _unset,
    Object? errorMessage = _unset,
    Object? statusMessage = _unset,
  }) {
    return TeacherPaperBuilderState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      subjects: subjects ?? this.subjects,
      chapters: chapters ?? this.chapters,
      papers: papers ?? this.papers,
      selectedPaperId: identical(selectedPaperId, _unset)
          ? this.selectedPaperId
          : selectedPaperId as String?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      statusMessage:
          identical(statusMessage, _unset) ? this.statusMessage : statusMessage as String?,
    );
  }
}

class TeacherPaperBuilderController extends StateNotifier<TeacherPaperBuilderState> {
  TeacherPaperBuilderController(
    this._repo,
    this._syllabusRepo,
    this.sectionId,
  ) : super(const TeacherPaperBuilderState()) {
    load();
  }

  final TeacherAssessmentsRepository _repo;
  final TeacherSyllabusRepository _syllabusRepo;
  final String sectionId;

  Future<void> load({String? selectPaperId}) async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final assignmentsFuture = _syllabusRepo.listAssignments();
      final syllabusFuture = _syllabusRepo.fetchSectionSyllabus(sectionId: sectionId);
      final papersFuture = _repo.listQuestionPapers(sectionId: sectionId);

      final assignments = (await assignmentsFuture)
          .where((a) => a.sectionId == sectionId)
          .toList(growable: false);
      final syllabus = await syllabusFuture;
      final papers = await papersFuture;

      state = state.copyWith(
        isLoading: false,
        subjects: assignments,
        chapters: syllabus.chapters,
        papers: papers,
        selectedPaperId: selectPaperId ?? state.selectedPaperId ?? papers.firstOrNull?.id,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load question papers right now.',
      );
    }
  }

  void selectPaper(String paperId) {
    state = state.copyWith(selectedPaperId: paperId, statusMessage: null, errorMessage: null);
  }

  Future<bool> draftAiPaper({
    required String subjectId,
    required String title,
    required List<String> chapterIds,
    required int easyMarks,
    required int mediumMarks,
    required int hardMarks,
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null, statusMessage: null);
    try {
      final created = await _repo.draftAiQuestionPaper(
        sectionId: sectionId,
        subjectId: subjectId,
        title: title,
        chapterIds: chapterIds,
        easyMarks: easyMarks,
        mediumMarks: mediumMarks,
        hardMarks: hardMarks,
      );
      await load(selectPaperId: created.id);
      state = state.copyWith(isSubmitting: false);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }

  Future<bool> verifyQuestion(String questionId) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null, statusMessage: null);
    try {
      await _repo.verifyQuestionBankItem(questionId: questionId);
      await load(selectPaperId: state.activePaper?.id);
      state = state.copyWith(isSubmitting: false);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }

  Future<bool> shuffleReversePaper(TeacherQuestionPaper paper) async {
    if (paper.items.length < 2) {
      return true;
    }
    state = state.copyWith(isSubmitting: true, errorMessage: null, statusMessage: null);
    try {
      final reorderedIds = paper.items.reversed.map((i) => i.questionId).toList(growable: false);
      final updated = await _repo.shuffleQuestionPaper(
        paperId: paper.id,
        questionIds: reorderedIds,
      );
      await load(selectPaperId: updated.id);
      state = state.copyWith(isSubmitting: false);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }

  Future<bool> submitPaper(String paperId, {required String successMessage}) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null, statusMessage: null);
    try {
      final updated = await _repo.submitQuestionPaper(paperId: paperId);
      await load(selectPaperId: updated.id);
      state = state.copyWith(isSubmitting: false, statusMessage: successMessage);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSubmitting: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }
}

final teacherPaperBuilderControllerProvider = StateNotifierProvider.autoDispose
    .family<TeacherPaperBuilderController, TeacherPaperBuilderState, String>(
  (ref, sectionId) => TeacherPaperBuilderController(
    ref.watch(teacherAssessmentsRepositoryProvider),
    ref.watch(teacherSyllabusRepositoryProvider),
    sectionId,
  ),
);

class TeacherEnterMarksState {
  const TeacherEnterMarksState({
    this.isLoading = false,
    this.isSaving = false,
    this.subjects = const [],
    this.assessments = const [],
    this.selectedAssessmentId,
    this.marksDetail,
    this.conflictDetected = false,
    this.errorMessage,
    this.statusMessage,
  });

  final bool isLoading;
  final bool isSaving;
  final List<TeacherSyllabusAssignment> subjects;
  final List<TeacherAssessmentSummary> assessments;
  final String? selectedAssessmentId;
  final AssessmentMarksDetail? marksDetail;
  final bool conflictDetected;
  final String? errorMessage;
  final String? statusMessage;

  TeacherEnterMarksState copyWith({
    bool? isLoading,
    bool? isSaving,
    List<TeacherSyllabusAssignment>? subjects,
    List<TeacherAssessmentSummary>? assessments,
    Object? selectedAssessmentId = _unset,
    Object? marksDetail = _unset,
    bool? conflictDetected,
    Object? errorMessage = _unset,
    Object? statusMessage = _unset,
  }) {
    return TeacherEnterMarksState(
      isLoading: isLoading ?? this.isLoading,
      isSaving: isSaving ?? this.isSaving,
      subjects: subjects ?? this.subjects,
      assessments: assessments ?? this.assessments,
      selectedAssessmentId: identical(selectedAssessmentId, _unset)
          ? this.selectedAssessmentId
          : selectedAssessmentId as String?,
      marksDetail: identical(marksDetail, _unset)
          ? this.marksDetail
          : marksDetail as AssessmentMarksDetail?,
      conflictDetected: conflictDetected ?? this.conflictDetected,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
      statusMessage:
          identical(statusMessage, _unset) ? this.statusMessage : statusMessage as String?,
    );
  }
}

class TeacherEnterMarksController extends StateNotifier<TeacherEnterMarksState> {
  TeacherEnterMarksController(
    this._repo,
    this._syllabusRepo,
    this.sectionId,
  ) : super(const TeacherEnterMarksState()) {
    load();
  }

  final TeacherAssessmentsRepository _repo;
  final TeacherSyllabusRepository _syllabusRepo;
  final String sectionId;

  Future<void> load({String? selectAssessmentId}) async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final assignmentsFuture = _syllabusRepo.listAssignments();
      final assessmentsFuture = _repo.listAssessments(sectionId: sectionId);
      final assignments = (await assignmentsFuture)
          .where((a) => a.sectionId == sectionId)
          .toList(growable: false);
      final assessments = await assessmentsFuture;
      final targetId = selectAssessmentId ??
          (assessments.any((a) => a.id == state.selectedAssessmentId)
              ? state.selectedAssessmentId
              : assessments.firstOrNull?.id);
      AssessmentMarksDetail? detail;
      if (targetId != null) {
        detail = await _repo.fetchAssessmentMarks(assessmentId: targetId);
      }

      state = state.copyWith(
        isLoading: false,
        subjects: assignments,
        assessments: assessments,
        selectedAssessmentId: targetId,
        marksDetail: detail,
        conflictDetected: false,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load section assessments right now.',
      );
    }
  }

  Future<void> selectAssessment(String assessmentId) async {
    state = state.copyWith(
      isLoading: true,
      selectedAssessmentId: assessmentId,
      conflictDetected: false,
      errorMessage: null,
      statusMessage: null,
    );
    try {
      final detail = await _repo.fetchAssessmentMarks(assessmentId: assessmentId);
      state = state.copyWith(isLoading: false, marksDetail: detail);
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    }
  }

  Future<bool> createAssessment({
    required String subjectId,
    required String termLabel,
    required String name,
    required ExamAssessmentType assessmentType,
    required String assessmentDate,
    required double maxMarks,
    required double passMarks,
  }) async {
    state = state.copyWith(isSaving: true, errorMessage: null, statusMessage: null);
    try {
      final created = await _repo.createAssessment(
        sectionId: sectionId,
        subjectId: subjectId,
        termLabel: termLabel,
        name: name,
        assessmentType: assessmentType,
        assessmentDate: assessmentDate,
        maxMarks: maxMarks,
        passMarks: passMarks,
      );
      await load(selectAssessmentId: created.id);
      state = state.copyWith(isSaving: false);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSaving: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }

  Future<bool> saveMarks({
    required List<MarkEntrySubmission> entries,
    required String successMessage,
  }) async {
    final detail = state.marksDetail;
    if (detail == null || entries.isEmpty) {
      return false;
    }
    state = state.copyWith(
      isSaving: true,
      conflictDetected: false,
      errorMessage: null,
      statusMessage: null,
    );
    try {
      final updated = await _repo.saveAssessmentMarks(
        assessmentId: detail.assessment.id,
        expectedVersion: detail.assessment.version,
        entries: entries,
      );
      final refreshedList = await _repo.listAssessments(sectionId: sectionId);
      state = state.copyWith(
        isSaving: false,
        assessments: refreshedList,
        marksDetail: updated,
        statusMessage: successMessage,
      );
      return true;
    } on ApiError catch (err) {
      if (err.statusCode == 409) {
        // Re-fetch authoritative marks roster so teacher sees conflicting changes without overwriting blindly.
        final latest = await _repo.fetchAssessmentMarks(assessmentId: detail.assessment.id);
        state = state.copyWith(
          isSaving: false,
          marksDetail: latest,
          conflictDetected: true,
          errorMessage: formatFriendlyApiError(err),
        );
      } else {
        state = state.copyWith(isSaving: false, errorMessage: formatFriendlyApiError(err));
      }
      return false;
    }
  }

  Future<bool> publishMarks({required String successMessage}) async {
    final detail = state.marksDetail;
    if (detail == null) {
      return false;
    }
    state = state.copyWith(isSaving: true, errorMessage: null, statusMessage: null);
    try {
      await _repo.publishAssessment(assessmentId: detail.assessment.id);
      await load(selectAssessmentId: detail.assessment.id);
      state = state.copyWith(isSaving: false, statusMessage: successMessage);
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(isSaving: false, errorMessage: formatFriendlyApiError(err));
      return false;
    }
  }
}

final teacherEnterMarksControllerProvider = StateNotifierProvider.autoDispose
    .family<TeacherEnterMarksController, TeacherEnterMarksState, String>(
  (ref, sectionId) => TeacherEnterMarksController(
    ref.watch(teacherAssessmentsRepositoryProvider),
    ref.watch(teacherSyllabusRepositoryProvider),
    sectionId,
  ),
);
