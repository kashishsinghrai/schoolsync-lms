// Immutable Student domain models for Daily Quiz, Results, and Study Mode.

class QuizQuestionOption {
  const QuizQuestionOption({
    required this.key,
    required this.text,
  });

  final String key;
  final String text;

  factory QuizQuestionOption.fromJson(Map<String, dynamic> json) {
    return QuizQuestionOption(
      key: json['key'] as String,
      text: json['text'] as String,
    );
  }
}

class StudentQuizSummary {
  const StudentQuizSummary({
    required this.id,
    required this.sectionId,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.quizType,
    required this.quizDate,
    required this.questionCount,
    required this.totalMarks,
    this.attemptStatus,
    this.autoScore,
    this.maxScore,
    this.submittedAt,
  });

  final String id;
  final String sectionId;
  final String subjectId;
  final String subjectName;
  final String title;
  final String quizType;
  final String quizDate;
  final int questionCount;
  final int totalMarks;
  final String? attemptStatus;
  final double? autoScore;
  final double? maxScore;
  final DateTime? submittedAt;

  bool get isSubmitted => attemptStatus == 'SUBMITTED';

  factory StudentQuizSummary.fromJson(Map<String, dynamic> json) {
    return StudentQuizSummary(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      quizType: json['quiz_type'] as String? ?? 'DAILY_QUIZ',
      quizDate: json['quiz_date'] as String,
      questionCount: (json['question_count'] as num).toInt(),
      totalMarks: (json['total_marks'] as num).toInt(),
      attemptStatus: json['attempt_status'] as String?,
      autoScore: json['auto_score'] != null
          ? double.tryParse(json['auto_score'].toString())
          : null,
      maxScore: json['max_score'] != null
          ? double.tryParse(json['max_score'].toString())
          : null,
      submittedAt: json['submitted_at'] != null
          ? DateTime.parse(json['submitted_at'] as String)
          : null,
    );
  }
}

class StudentQuizQuestionView {
  const StudentQuizQuestionView({
    required this.questionId,
    required this.sequenceNo,
    required this.questionType,
    required this.difficulty,
    required this.marks,
    required this.promptText,
    required this.options,
  });

  final String questionId;
  final int sequenceNo;
  final String questionType;
  final String difficulty;
  final int marks;
  final String promptText;
  final List<QuizQuestionOption> options;

  factory StudentQuizQuestionView.fromJson(Map<String, dynamic> json) {
    final rawOpts = json['options'] as List<dynamic>? ?? const [];
    return StudentQuizQuestionView(
      questionId: json['question_id'] as String,
      sequenceNo: (json['sequence_no'] as num).toInt(),
      questionType: json['question_type'] as String? ?? 'MCQ',
      difficulty: json['difficulty'] as String? ?? 'MEDIUM',
      marks: (json['marks'] as num).toInt(),
      promptText: json['prompt_text'] as String,
      options: rawOpts
          .map((e) => QuizQuestionOption.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class QuizAttemptQuestionFeedback {
  const QuizAttemptQuestionFeedback({
    required this.questionId,
    required this.sequenceNo,
    this.submittedAnswer,
    this.correctKey,
    this.isCorrect,
    required this.awardedMarks,
    required this.maxMarks,
    this.explanationText,
  });

  final String questionId;
  final int sequenceNo;
  final String? submittedAnswer;
  final String? correctKey;
  final bool? isCorrect;
  final double awardedMarks;
  final int maxMarks;
  final String? explanationText;

  factory QuizAttemptQuestionFeedback.fromJson(Map<String, dynamic> json) {
    return QuizAttemptQuestionFeedback(
      questionId: json['question_id'] as String,
      sequenceNo: (json['sequence_no'] as num).toInt(),
      submittedAnswer: json['submitted_answer'] as String?,
      correctKey: json['correct_key'] as String?,
      isCorrect: json['is_correct'] as bool?,
      awardedMarks: double.tryParse(json['awarded_marks'].toString()) ?? 0,
      maxMarks: (json['max_marks'] as num).toInt(),
      explanationText: json['explanation_text'] as String?,
    );
  }
}

class QuizAttemptResult {
  const QuizAttemptResult({
    required this.attemptId,
    required this.quizId,
    required this.status,
    required this.autoScore,
    required this.maxScore,
    required this.percentage,
    required this.submittedAt,
    required this.results,
  });

  final String attemptId;
  final String quizId;
  final String status;
  final double autoScore;
  final double maxScore;
  final int percentage;
  final DateTime submittedAt;
  final List<QuizAttemptQuestionFeedback> results;

  factory QuizAttemptResult.fromJson(Map<String, dynamic> json) {
    final rawResults = json['results'] as List<dynamic>? ?? const [];
    return QuizAttemptResult(
      attemptId: json['attempt_id'] as String,
      quizId: json['quiz_id'] as String,
      status: json['status'] as String,
      autoScore: double.tryParse(json['auto_score'].toString()) ?? 0,
      maxScore: double.tryParse(json['max_score'].toString()) ?? 0,
      percentage: (json['percentage'] as num).toInt(),
      submittedAt: DateTime.parse(json['submitted_at'] as String),
      results: rawResults
          .map((e) => QuizAttemptQuestionFeedback.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class StudentQuizDetail {
  const StudentQuizDetail({
    required this.id,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.quizType,
    required this.quizDate,
    required this.totalMarks,
    required this.questions,
    this.attempt,
  });

  final String id;
  final String subjectId;
  final String subjectName;
  final String title;
  final String quizType;
  final String quizDate;
  final int totalMarks;
  final List<StudentQuizQuestionView> questions;
  final QuizAttemptResult? attempt;

  factory StudentQuizDetail.fromJson(Map<String, dynamic> json) {
    final rawQs = json['questions'] as List<dynamic>? ?? const [];
    final rawAttempt = json['attempt'] as Map<String, dynamic>?;
    return StudentQuizDetail(
      id: json['id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      quizType: json['quiz_type'] as String? ?? 'DAILY_QUIZ',
      quizDate: json['quiz_date'] as String,
      totalMarks: (json['total_marks'] as num).toInt(),
      questions: rawQs
          .map((e) => StudentQuizQuestionView.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      attempt: rawAttempt != null ? QuizAttemptResult.fromJson(rawAttempt) : null,
    );
  }
}

class ReportCardGuidanceNote {
  const ReportCardGuidanceNote({
    required this.termLabel,
    required this.helpAtHomeTip,
    this.strengthLabel,
    required this.updatedAt,
  });

  final String termLabel;
  final String helpAtHomeTip;
  final String? strengthLabel;
  final DateTime updatedAt;

  factory ReportCardGuidanceNote.fromJson(Map<String, dynamic> json) {
    return ReportCardGuidanceNote(
      termLabel: json['term_label'] as String,
      helpAtHomeTip: json['help_at_home_tip'] as String,
      strengthLabel: json['strength_label'] as String?,
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

enum ResultPerformanceBand {
  strong('STRONG'),
  onTrack('ON_TRACK'),
  needsPractice('NEEDS_PRACTICE'),
  absent('ABSENT');

  const ResultPerformanceBand(this.apiValue);
  final String apiValue;

  static ResultPerformanceBand fromApi(String raw) => switch (raw.toUpperCase()) {
        'STRONG' => ResultPerformanceBand.strong,
        'NEEDS_PRACTICE' => ResultPerformanceBand.needsPractice,
        'ABSENT' => ResultPerformanceBand.absent,
        _ => ResultPerformanceBand.onTrack,
      };
}

class PublishedSubjectResultItem {
  const PublishedSubjectResultItem({
    required this.assessmentId,
    required this.subjectId,
    required this.subjectName,
    required this.termLabel,
    required this.assessmentName,
    required this.assessmentType,
    required this.assessmentDate,
    required this.maxMarks,
    required this.passMarks,
    this.marksObtained,
    required this.isAbsent,
    this.percentage,
    required this.performanceBand,
    this.remarks,
  });

  final String assessmentId;
  final String subjectId;
  final String subjectName;
  final String termLabel;
  final String assessmentName;
  final String assessmentType;
  final String assessmentDate;
  final double maxMarks;
  final double passMarks;
  final double? marksObtained;
  final bool isAbsent;
  final int? percentage;
  final ResultPerformanceBand performanceBand;
  final String? remarks;

  factory PublishedSubjectResultItem.fromJson(Map<String, dynamic> json) {
    return PublishedSubjectResultItem(
      assessmentId: json['assessment_id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      termLabel: json['term_label'] as String,
      assessmentName: json['assessment_name'] as String,
      assessmentType: json['assessment_type'] as String,
      assessmentDate: json['assessment_date'] as String,
      maxMarks: double.tryParse(json['max_marks'].toString()) ?? 0,
      passMarks: double.tryParse(json['pass_marks'].toString()) ?? 0,
      marksObtained: json['marks_obtained'] != null
          ? double.tryParse(json['marks_obtained'].toString())
          : null,
      isAbsent: json['is_absent'] as bool? ?? false,
      percentage: (json['percentage'] as num?)?.toInt(),
      performanceBand:
          ResultPerformanceBand.fromApi(json['performance_band'] as String? ?? 'ON_TRACK'),
      remarks: json['remarks'] as String?,
    );
  }
}

class TermResultsGroup {
  const TermResultsGroup({
    required this.termLabel,
    this.overallPercentage,
    required this.totalObtained,
    required this.totalMax,
    required this.items,
    this.note,
  });

  final String termLabel;
  final int? overallPercentage;
  final double totalObtained;
  final double totalMax;
  final List<PublishedSubjectResultItem> items;
  final ReportCardGuidanceNote? note;

  factory TermResultsGroup.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>? ?? const [];
    final rawNote = json['note'] as Map<String, dynamic>?;
    return TermResultsGroup(
      termLabel: json['term_label'] as String,
      overallPercentage: (json['overall_percentage'] as num?)?.toInt(),
      totalObtained: double.tryParse(json['total_obtained'].toString()) ?? 0,
      totalMax: double.tryParse(json['total_max'].toString()) ?? 0,
      items: rawItems
          .map((e) => PublishedSubjectResultItem.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      note: rawNote != null ? ReportCardGuidanceNote.fromJson(rawNote) : null,
    );
  }
}

class NextFocusResourceSuggestion {
  const NextFocusResourceSuggestion({
    required this.resourceId,
    required this.subjectId,
    required this.subjectName,
    required this.chapterTitle,
    required this.title,
    this.contentUrl,
  });

  final String resourceId;
  final String subjectId;
  final String subjectName;
  final String chapterTitle;
  final String title;
  final String? contentUrl;

  factory NextFocusResourceSuggestion.fromJson(Map<String, dynamic> json) {
    return NextFocusResourceSuggestion(
      resourceId: json['resource_id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      chapterTitle: json['chapter_title'] as String,
      title: json['title'] as String,
      contentUrl: json['content_url'] as String?,
    );
  }
}

class StudentResultsOverview {
  const StudentResultsOverview({
    required this.studentId,
    required this.fullName,
    required this.terms,
    required this.nextFocusResources,
  });

  final String studentId;
  final String fullName;
  final List<TermResultsGroup> terms;
  final List<NextFocusResourceSuggestion> nextFocusResources;

  factory StudentResultsOverview.fromJson(Map<String, dynamic> json) {
    final rawTerms = json['terms'] as List<dynamic>? ?? const [];
    final rawFocus = json['next_focus_resources'] as List<dynamic>? ?? const [];
    return StudentResultsOverview(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      terms: rawTerms
          .map((e) => TermResultsGroup.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      nextFocusResources: rawFocus
          .map((e) => NextFocusResourceSuggestion.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class StudyModeHint {
  const StudyModeHint({
    required this.socraticHint,
    required this.steps,
    required this.disclaimer,
  });

  final String socraticHint;
  final List<String> steps;
  final String disclaimer;

  factory StudyModeHint.fromJson(Map<String, dynamic> json) {
    final rawSteps = json['steps'] as List<dynamic>? ?? const [];
    return StudyModeHint(
      socraticHint: json['socratic_hint'] as String,
      steps: rawSteps.map((e) => e.toString()).toList(growable: false),
      disclaimer: json['disclaimer'] as String,
    );
  }
}
