// Immutable Student domain models for Homework submission and human-first Ask-a-Doubt flows.

import '../../../shared/attachments/attachment_models.dart';
import '../../teacher/domain/homework_doubts_models.dart';

class StudentSectionSubject {
  const StudentSectionSubject({
    required this.subjectId,
    required this.subjectCode,
    required this.subjectName,
    this.teacherName,
  });

  final String subjectId;
  final String subjectCode;
  final String subjectName;
  final String? teacherName;

  factory StudentSectionSubject.fromJson(Map<String, dynamic> json) {
    return StudentSectionSubject(
      subjectId: json['subject_id'] as String,
      subjectCode: json['subject_code'] as String,
      subjectName: json['subject_name'] as String,
      teacherName: json['teacher_name'] as String?,
    );
  }
}

class StudentHomeworkSubmissionView {
  const StudentHomeworkSubmissionView({
    required this.submissionId,
    required this.status,
    this.submissionText,
    required this.attachments,
    required this.submittedAt,
    this.score,
    this.teacherFeedback,
    this.gradedAt,
  });

  final String submissionId;
  final HomeworkSubmissionState status;
  final String? submissionText;
  final List<AttachmentDescriptor> attachments;
  final DateTime submittedAt;
  final int? score;
  final String? teacherFeedback;
  final DateTime? gradedAt;

  factory StudentHomeworkSubmissionView.fromJson(Map<String, dynamic> json) {
    final rawAtt = json['attachments'] as List<dynamic>? ?? const [];
    return StudentHomeworkSubmissionView(
      submissionId: json['submission_id'] as String,
      status: HomeworkSubmissionState.fromApi(json['status'] as String),
      submissionText: json['submission_text'] as String?,
      attachments: rawAtt
          .map((e) => AttachmentDescriptor.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      submittedAt: DateTime.parse(json['submitted_at'] as String),
      score: (json['score'] as num?)?.toInt(),
      teacherFeedback: json['teacher_feedback'] as String?,
      gradedAt:
          json['graded_at'] != null ? DateTime.parse(json['graded_at'] as String) : null,
    );
  }
}

class StudentHomeworkTask {
  const StudentHomeworkTask({
    required this.homeworkId,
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
    this.mySubmission,
    required this.isOverdue,
  });

  final String homeworkId;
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
  final StudentHomeworkSubmissionView? mySubmission;
  final bool isOverdue;

  factory StudentHomeworkTask.fromJson(Map<String, dynamic> json) {
    final rawAtt = json['attachments'] as List<dynamic>? ?? const [];
    final rawSub = json['my_submission'] as Map<String, dynamic>?;
    return StudentHomeworkTask(
      homeworkId: json['homework_id'] as String,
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
      attachments: rawAtt
          .map((e) => AttachmentDescriptor.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      mySubmission:
          rawSub != null ? StudentHomeworkSubmissionView.fromJson(rawSub) : null,
      isOverdue: json['is_overdue'] as bool? ?? false,
    );
  }
}

/// Student and Parent doubt thread summary strictly omitting unverified AI draft fields.
class StudentDoubtSummary {
  const StudentDoubtSummary({
    required this.id,
    required this.sectionId,
    required this.subjectId,
    required this.subjectName,
    this.chapterTitle,
    this.topicTitle,
    required this.title,
    required this.status,
    required this.messageCount,
    this.lastMessageAt,
    this.resolvedAt,
    required this.createdAt,
    required this.updatedAt,
  });

  final String id;
  final String sectionId;
  final String subjectId;
  final String subjectName;
  final String? chapterTitle;
  final String? topicTitle;
  final String title;
  final DoubtThreadStatus status;
  final int messageCount;
  final DateTime? lastMessageAt;
  final DateTime? resolvedAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  factory StudentDoubtSummary.fromJson(Map<String, dynamic> json) {
    return StudentDoubtSummary(
      id: json['id'] as String,
      sectionId: json['section_id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      chapterTitle: json['chapter_title'] as String?,
      topicTitle: json['topic_title'] as String?,
      title: json['title'] as String,
      status: DoubtThreadStatus.fromApi(json['status'] as String),
      messageCount: (json['message_count'] as num?)?.toInt() ?? 0,
      lastMessageAt: json['last_message_at'] != null
          ? DateTime.parse(json['last_message_at'] as String)
          : null,
      resolvedAt: json['resolved_at'] != null
          ? DateTime.parse(json['resolved_at'] as String)
          : null,
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

class StudentDoubtDetail {
  const StudentDoubtDetail({
    required this.thread,
    required this.messages,
  });

  final StudentDoubtSummary thread;
  final List<PublicDoubtMessage> messages;

  factory StudentDoubtDetail.fromJson(Map<String, dynamic> json) {
    final rawMsgs = json['messages'] as List<dynamic>? ?? const [];
    return StudentDoubtDetail(
      thread: StudentDoubtSummary.fromJson(json['thread'] as Map<String, dynamic>),
      messages: rawMsgs
          .map((e) => PublicDoubtMessage.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
