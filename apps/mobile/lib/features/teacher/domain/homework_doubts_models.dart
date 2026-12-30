// Immutable Teacher domain models for homework assignments, submissions, reminders, and doubts.

import '../../../shared/attachments/attachment_models.dart';

enum HomeworkLifecycleStatus {
  draft('DRAFT'),
  published('PUBLISHED'),
  closed('CLOSED');

  const HomeworkLifecycleStatus(this.apiValue);
  final String apiValue;

  static HomeworkLifecycleStatus fromApi(String raw) => switch (raw.toUpperCase()) {
        'DRAFT' => HomeworkLifecycleStatus.draft,
        'CLOSED' => HomeworkLifecycleStatus.closed,
        _ => HomeworkLifecycleStatus.published,
      };
}

enum HomeworkSubmissionState {
  pending('PENDING'),
  submitted('SUBMITTED'),
  late('LATE'),
  graded('GRADED'),
  needsRedo('NEEDS_REDO');

  const HomeworkSubmissionState(this.apiValue);
  final String apiValue;

  static HomeworkSubmissionState fromApi(String raw) => switch (raw.toUpperCase()) {
        'SUBMITTED' => HomeworkSubmissionState.submitted,
        'LATE' => HomeworkSubmissionState.late,
        'GRADED' => HomeworkSubmissionState.graded,
        'NEEDS_REDO' => HomeworkSubmissionState.needsRedo,
        _ => HomeworkSubmissionState.pending,
      };
}

enum DoubtThreadStatus {
  open('OPEN'),
  answered('ANSWERED'),
  resolved('RESOLVED');

  const DoubtThreadStatus(this.apiValue);
  final String apiValue;

  static DoubtThreadStatus fromApi(String raw) => switch (raw.toUpperCase()) {
        'ANSWERED' => DoubtThreadStatus.answered,
        'RESOLVED' => DoubtThreadStatus.resolved,
        _ => DoubtThreadStatus.open,
      };
}

class TeacherHomeworkItem {
  const TeacherHomeworkItem({
    required this.id,
    required this.sectionId,
    required this.className,
    required this.sectionName,
    required this.subjectId,
    required this.subjectName,
    this.topicId,
    this.topicTitle,
    required this.title,
    required this.instructions,
    required this.dueAt,
    this.maxMarks,
    required this.status,
    required this.attachments,
    required this.submittedCount,
    required this.gradedCount,
    required this.totalEnrolled,
  });

  final String id;
  final String sectionId;
  final String className;
  final String sectionName;
  final String subjectId;
  final String subjectName;
  final String? topicId;
  final String? topicTitle;
  final String title;
  final String instructions;
  final DateTime dueAt;
  final int? maxMarks;
  final HomeworkLifecycleStatus status;
  final List<AttachmentDescriptor> attachments;
  final int submittedCount;
  final int gradedCount;
  final int totalEnrolled;

  factory TeacherHomeworkItem.fromJson(Map<String, dynamic> json) {
    final rawAttachments = json['attachments'] as List<dynamic>? ?? const [];
    return TeacherHomeworkItem(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      sectionName: json['section_name'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      topicId: json['topic_id'] as String?,
      topicTitle: json['topic_title'] as String?,
      title: json['title'] as String,
      instructions: json['instructions'] as String,
      dueAt: DateTime.parse(json['due_at'] as String),
      maxMarks: (json['max_marks'] as num?)?.toInt(),
      status: HomeworkLifecycleStatus.fromApi(json['status'] as String),
      attachments: rawAttachments
          .map((e) => AttachmentDescriptor.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      submittedCount: (json['submitted_count'] as num?)?.toInt() ?? 0,
      gradedCount: (json['graded_count'] as num?)?.toInt() ?? 0,
      totalEnrolled: (json['total_enrolled'] as num?)?.toInt() ?? 0,
    );
  }
}

class TeacherHomeworkRosterStudent {
  const TeacherHomeworkRosterStudent({
    this.submissionId,
    required this.studentId,
    required this.studentName,
    this.rollNumber,
    required this.admissionNumber,
    required this.status,
    this.submissionText,
    required this.attachments,
    this.submittedAt,
    this.score,
    this.teacherFeedback,
    this.gradedAt,
    this.reminderSentAt,
  });

  final String? submissionId;
  final String studentId;
  final String studentName;
  final int? rollNumber;
  final String admissionNumber;
  final HomeworkSubmissionState status;
  final String? submissionText;
  final List<AttachmentDescriptor> attachments;
  final DateTime? submittedAt;
  final int? score;
  final String? teacherFeedback;
  final DateTime? gradedAt;
  final DateTime? reminderSentAt;

  factory TeacherHomeworkRosterStudent.fromJson(Map<String, dynamic> json) {
    final rawAttachments = json['attachments'] as List<dynamic>? ?? const [];
    return TeacherHomeworkRosterStudent(
      submissionId: json['submission_id'] as String?,
      studentId: json['student_id'] as String,
      studentName: json['student_name'] as String,
      rollNumber: (json['roll_number'] as num?)?.toInt(),
      admissionNumber: json['admission_number'] as String,
      status: HomeworkSubmissionState.fromApi(json['status'] as String),
      submissionText: json['submission_text'] as String?,
      attachments: rawAttachments
          .map((e) => AttachmentDescriptor.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      submittedAt: json['submitted_at'] != null
          ? DateTime.parse(json['submitted_at'] as String)
          : null,
      score: (json['score'] as num?)?.toInt(),
      teacherFeedback: json['teacher_feedback'] as String?,
      gradedAt:
          json['graded_at'] != null ? DateTime.parse(json['graded_at'] as String) : null,
      reminderSentAt: json['reminder_sent_at'] != null
          ? DateTime.parse(json['reminder_sent_at'] as String)
          : null,
    );
  }
}

class TeacherHomeworkSubmissionsPage {
  const TeacherHomeworkSubmissionsPage({
    required this.homework,
    required this.items,
    required this.total,
  });

  final TeacherHomeworkItem homework;
  final List<TeacherHomeworkRosterStudent> items;
  final int total;

  factory TeacherHomeworkSubmissionsPage.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>? ?? const [];
    return TeacherHomeworkSubmissionsPage(
      homework: TeacherHomeworkItem.fromJson(json['homework'] as Map<String, dynamic>),
      items: rawItems
          .map((e) => TeacherHomeworkRosterStudent.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      total: (json['total'] as num?)?.toInt() ?? 0,
    );
  }
}

class PublicDoubtMessage {
  const PublicDoubtMessage({
    required this.id,
    required this.threadId,
    required this.senderUserId,
    required this.senderName,
    required this.senderRole,
    required this.body,
    required this.attachments,
    required this.aiAssistedDraft,
    required this.humanVerified,
    required this.createdAt,
  });

  final String id;
  final String threadId;
  final String senderUserId;
  final String senderName;
  final String senderRole;
  final String body;
  final List<AttachmentDescriptor> attachments;
  final bool aiAssistedDraft;
  final bool humanVerified;
  final DateTime createdAt;

  factory PublicDoubtMessage.fromJson(Map<String, dynamic> json) {
    final rawAttachments = json['attachments'] as List<dynamic>? ?? const [];
    return PublicDoubtMessage(
      id: json['id'] as String,
      threadId: json['thread_id'] as String,
      senderUserId: json['sender_user_id'] as String,
      senderName: json['sender_name'] as String,
      senderRole: json['sender_role'] as String,
      body: json['body'] as String,
      attachments: rawAttachments
          .map((e) => AttachmentDescriptor.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      aiAssistedDraft: json['ai_assisted_draft'] as bool? ?? false,
      humanVerified: json['human_verified'] as bool? ?? true,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class TeacherDoubtItem {
  const TeacherDoubtItem({
    required this.id,
    required this.sectionId,
    required this.className,
    required this.sectionName,
    required this.subjectId,
    required this.subjectName,
    required this.studentId,
    required this.studentName,
    required this.title,
    required this.status,
    this.aiDraftSuggestion,
    this.aiDraftGeneratedAt,
    required this.messageCount,
    required this.messages,
    this.resolvedAt,
    required this.createdAt,
    required this.updatedAt,
  });

  final String id;
  final String sectionId;
  final String className;
  final String sectionName;
  final String subjectId;
  final String subjectName;
  final String studentId;
  final String studentName;
  final String title;
  final DoubtThreadStatus status;
  final String? aiDraftSuggestion;
  final DateTime? aiDraftGeneratedAt;
  final int messageCount;
  final List<PublicDoubtMessage> messages;
  final DateTime? resolvedAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  factory TeacherDoubtItem.fromJson(Map<String, dynamic> json) {
    final rawMsgs = json['messages'] as List<dynamic>? ?? const [];
    return TeacherDoubtItem(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      sectionName: json['section_name'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      studentId: json['student_id'] as String,
      studentName: json['student_name'] as String,
      title: json['title'] as String,
      status: DoubtThreadStatus.fromApi(json['status'] as String),
      aiDraftSuggestion: json['ai_draft_suggestion'] as String?,
      aiDraftGeneratedAt: json['ai_draft_generated_at'] != null
          ? DateTime.parse(json['ai_draft_generated_at'] as String)
          : null,
      messageCount: (json['message_count'] as num?)?.toInt() ?? 0,
      messages: rawMsgs
          .map((e) => PublicDoubtMessage.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      resolvedAt: json['resolved_at'] != null
          ? DateTime.parse(json['resolved_at'] as String)
          : null,
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

class TeacherDoubtAiDraft {
  const TeacherDoubtAiDraft({
    required this.threadId,
    required this.draftAnswer,
    required this.explanationSteps,
    required this.combinedDraftText,
    required this.piiStrippedFields,
    required this.generatedAt,
  });

  final String threadId;
  final String draftAnswer;
  final List<String> explanationSteps;
  final String combinedDraftText;
  final int piiStrippedFields;
  final DateTime generatedAt;

  factory TeacherDoubtAiDraft.fromJson(Map<String, dynamic> json) {
    final steps = json['explanation_steps'] as List<dynamic>? ?? const [];
    return TeacherDoubtAiDraft(
      threadId: json['thread_id'] as String,
      draftAnswer: json['draft_answer'] as String,
      explanationSteps: steps.map((e) => e.toString()).toList(growable: false),
      combinedDraftText: json['combined_draft_text'] as String,
      piiStrippedFields: (json['pii_stripped_fields'] as num?)?.toInt() ?? 0,
      generatedAt: DateTime.parse(json['generated_at'] as String),
    );
  }
}
