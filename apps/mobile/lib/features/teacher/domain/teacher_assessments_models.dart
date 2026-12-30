// Domain models for Teacher Question Paper Builder and Exam Marks Entry workflows.

enum QuizQuestionDifficulty {
  easy('EASY'),
  medium('MEDIUM'),
  hard('HARD');

  const QuizQuestionDifficulty(this.apiValue);
  final String apiValue;

  static QuizQuestionDifficulty fromApi(String raw) => switch (raw.toUpperCase()) {
        'EASY' => QuizQuestionDifficulty.easy,
        'HARD' => QuizQuestionDifficulty.hard,
        _ => QuizQuestionDifficulty.medium,
      };
}

enum AssessmentPublishStatus {
  draft('DRAFT'),
  published('PUBLISHED'),
  locked('LOCKED');

  const AssessmentPublishStatus(this.apiValue);
  final String apiValue;

  static AssessmentPublishStatus fromApi(String raw) => switch (raw.toUpperCase()) {
        'PUBLISHED' => AssessmentPublishStatus.published,
        'LOCKED' => AssessmentPublishStatus.locked,
        _ => AssessmentPublishStatus.draft,
      };
}

enum PaperApprovalState {
  draft('DRAFT'),
  submittedForApproval('SUBMITTED_FOR_APPROVAL'),
  approved('APPROVED'),
  archived('ARCHIVED');

  const PaperApprovalState(this.apiValue);
  final String apiValue;

  static PaperApprovalState fromApi(String raw) => switch (raw.toUpperCase()) {
        'SUBMITTED_FOR_APPROVAL' => PaperApprovalState.submittedForApproval,
        'APPROVED' => PaperApprovalState.approved,
        'ARCHIVED' => PaperApprovalState.archived,
        _ => PaperApprovalState.draft,
      };
}

enum ExamAssessmentType {
  unitTest('UNIT_TEST'),
  termExam('TERM_EXAM'),
  lab('LAB');

  const ExamAssessmentType(this.apiValue);
  final String apiValue;

  static ExamAssessmentType fromApi(String raw) => switch (raw.toUpperCase()) {
        'TERM_EXAM' => ExamAssessmentType.termExam,
        'LAB' => ExamAssessmentType.lab,
        _ => ExamAssessmentType.unitTest,
      };
}

enum StudentResultBand {
  pass('PASS'),
  needsHelp('NEEDS_HELP'),
  absent('ABSENT'),
  notEntered('NOT_ENTERED');

  const StudentResultBand(this.apiValue);
  final String apiValue;

  static StudentResultBand fromApi(String raw) => switch (raw.toUpperCase()) {
        'PASS' => StudentResultBand.pass,
        'NEEDS_HELP' => StudentResultBand.needsHelp,
        'ABSENT' => StudentResultBand.absent,
        _ => StudentResultBand.notEntered,
      };
}

class TeacherQuestionPaperItemView {
  const TeacherQuestionPaperItemView({
    required this.questionId,
    required this.sequenceNo,
    required this.marks,
    this.sectionLabel,
    required this.questionType,
    required this.difficulty,
    required this.promptText,
    required this.aiGenerated,
    required this.humanVerified,
  });

  final String questionId;
  final int sequenceNo;
  final int marks;
  final String? sectionLabel;
  final String questionType;
  final QuizQuestionDifficulty difficulty;
  final String promptText;
  final bool aiGenerated;
  final bool humanVerified;

  factory TeacherQuestionPaperItemView.fromJson(Map<String, dynamic> json) {
    return TeacherQuestionPaperItemView(
      questionId: json['question_id'] as String,
      sequenceNo: (json['sequence_no'] as num).toInt(),
      marks: (json['marks'] as num).toInt(),
      sectionLabel: json['section_label'] as String?,
      questionType: json['question_type'] as String? ?? 'MCQ',
      difficulty: QuizQuestionDifficulty.fromApi(json['difficulty'] as String? ?? 'MEDIUM'),
      promptText: json['prompt_text'] as String,
      aiGenerated: json['ai_generated'] as bool? ?? false,
      humanVerified: json['human_verified'] as bool? ?? false,
    );
  }
}

class TeacherQuestionPaper {
  const TeacherQuestionPaper({
    required this.id,
    required this.sectionId,
    required this.className,
    required this.sectionName,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.totalMarks,
    required this.easyMarks,
    required this.mediumMarks,
    required this.hardMarks,
    required this.status,
    required this.aiAssisted,
    required this.unverifiedCount,
    this.reviewNote,
    this.reviewedAt,
    required this.createdAt,
    required this.items,
  });

  final String id;
  final String sectionId;
  final String className;
  final String sectionName;
  final String subjectId;
  final String subjectName;
  final String title;
  final int totalMarks;
  final int easyMarks;
  final int mediumMarks;
  final int hardMarks;
  final PaperApprovalState status;
  final bool aiAssisted;
  final int unverifiedCount;
  final String? reviewNote;
  final DateTime? reviewedAt;
  final DateTime createdAt;
  final List<TeacherQuestionPaperItemView> items;

  factory TeacherQuestionPaper.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>? ?? const [];
    return TeacherQuestionPaper(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      sectionName: json['section_name'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      totalMarks: (json['total_marks'] as num).toInt(),
      easyMarks: (json['easy_marks'] as num).toInt(),
      mediumMarks: (json['medium_marks'] as num).toInt(),
      hardMarks: (json['hard_marks'] as num).toInt(),
      status: PaperApprovalState.fromApi(json['status'] as String),
      aiAssisted: json['ai_assisted'] as bool? ?? false,
      unverifiedCount: (json['unverified_count'] as num?)?.toInt() ?? 0,
      reviewNote: json['review_note'] as String?,
      reviewedAt: json['reviewed_at'] != null
          ? DateTime.parse(json['reviewed_at'] as String)
          : null,
      createdAt: DateTime.parse(json['created_at'] as String),
      items: rawItems
          .map((e) => TeacherQuestionPaperItemView.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class TeacherAssessmentSummary {
  const TeacherAssessmentSummary({
    required this.id,
    required this.sectionId,
    required this.className,
    required this.sectionName,
    required this.subjectId,
    required this.subjectName,
    required this.termLabel,
    required this.name,
    required this.assessmentType,
    required this.assessmentDate,
    required this.maxMarks,
    required this.passMarks,
    required this.status,
    required this.version,
    required this.enteredCount,
    required this.enrolledCount,
    this.publishedAt,
  });

  final String id;
  final String sectionId;
  final String className;
  final String sectionName;
  final String subjectId;
  final String subjectName;
  final String termLabel;
  final String name;
  final ExamAssessmentType assessmentType;
  final String assessmentDate;
  final double maxMarks;
  final double passMarks;
  final AssessmentPublishStatus status;
  final int version;
  final int enteredCount;
  final int enrolledCount;
  final DateTime? publishedAt;

  factory TeacherAssessmentSummary.fromJson(Map<String, dynamic> json) {
    return TeacherAssessmentSummary(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      sectionName: json['section_name'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      termLabel: json['term_label'] as String,
      name: json['name'] as String,
      assessmentType: ExamAssessmentType.fromApi(json['assessment_type'] as String),
      assessmentDate: json['assessment_date'] as String,
      maxMarks: double.tryParse(json['max_marks'].toString()) ?? 0,
      passMarks: double.tryParse(json['pass_marks'].toString()) ?? 0,
      status: AssessmentPublishStatus.fromApi(json['status'] as String),
      version: (json['version'] as num).toInt(),
      enteredCount: (json['entered_count'] as num?)?.toInt() ?? 0,
      enrolledCount: (json['enrolled_count'] as num?)?.toInt() ?? 0,
      publishedAt: json['published_at'] != null
          ? DateTime.parse(json['published_at'] as String)
          : null,
    );
  }
}

class StudentMarkRosterEntry {
  const StudentMarkRosterEntry({
    required this.studentId,
    required this.fullName,
    this.admissionNumber,
    this.rollNumber,
    this.marksObtained,
    required this.isAbsent,
    required this.resultBand,
    this.remarks,
    required this.version,
  });

  final String studentId;
  final String fullName;
  final String? admissionNumber;
  final int? rollNumber;
  final double? marksObtained;
  final bool isAbsent;
  final StudentResultBand resultBand;
  final String? remarks;
  final int version;

  factory StudentMarkRosterEntry.fromJson(Map<String, dynamic> json) {
    return StudentMarkRosterEntry(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      admissionNumber: json['admission_number'] as String?,
      rollNumber: (json['roll_number'] as num?)?.toInt(),
      marksObtained: json['marks_obtained'] != null
          ? double.tryParse(json['marks_obtained'].toString())
          : null,
      isAbsent: json['is_absent'] as bool? ?? false,
      resultBand: StudentResultBand.fromApi(json['result_band'] as String? ?? 'NOT_ENTERED'),
      remarks: json['remarks'] as String?,
      version: (json['version'] as num?)?.toInt() ?? 1,
    );
  }
}

class AssessmentMarksDetail {
  const AssessmentMarksDetail({
    required this.assessment,
    required this.roster,
  });

  final TeacherAssessmentSummary assessment;
  final List<StudentMarkRosterEntry> roster;

  factory AssessmentMarksDetail.fromJson(Map<String, dynamic> json) {
    final rawRoster = json['roster'] as List<dynamic>? ?? const [];
    return AssessmentMarksDetail(
      assessment: TeacherAssessmentSummary.fromJson(
        json['assessment'] as Map<String, dynamic>,
      ),
      roster: rawRoster
          .map((e) => StudentMarkRosterEntry.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class MarkEntrySubmission {
  const MarkEntrySubmission({
    required this.studentId,
    required this.isAbsent,
    this.marksObtained,
    this.remarks,
  });

  final String studentId;
  final bool isAbsent;
  final double? marksObtained;
  final String? remarks;

  Map<String, dynamic> toJson() => {
        'student_id': studentId,
        'is_absent': isAbsent,
        'marks_obtained': isAbsent ? null : marksObtained,
        if (remarks != null && remarks!.trim().isNotEmpty) 'remarks': remarks!.trim(),
      };
}
