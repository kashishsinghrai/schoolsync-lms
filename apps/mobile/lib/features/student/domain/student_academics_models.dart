// Domain models matching Student Learning Resources and Lesson Check endpoints.

enum UnderstandingLevel {
  understood('UNDERSTOOD'),
  partly('PARTLY'),
  needsHelp('NEEDS_HELP');

  const UnderstandingLevel(this.apiValue);
  final String apiValue;

  static UnderstandingLevel fromApi(String raw) => switch (raw.toUpperCase()) {
        'UNDERSTOOD' => UnderstandingLevel.understood,
        'NEEDS_HELP' => UnderstandingLevel.needsHelp,
        _ => UnderstandingLevel.partly,
      };
}

class StudentApprovedResource {
  const StudentApprovedResource({
    required this.id,
    required this.chapterId,
    required this.chapterTitle,
    required this.topicId,
    required this.topicTitle,
    required this.subjectId,
    required this.subjectName,
    required this.resourceType,
    required this.title,
    required this.providerLabel,
    required this.durationSeconds,
    required this.contentUrl,
    required this.contentMarkdown,
  });

  final String id;
  final String chapterId;
  final String chapterTitle;
  final String? topicId;
  final String? topicTitle;
  final String subjectId;
  final String subjectName;
  final String resourceType;
  final String title;
  final String? providerLabel;
  final int? durationSeconds;
  final String? contentUrl;
  final String? contentMarkdown;

  factory StudentApprovedResource.fromJson(Map<String, dynamic> json) {
    return StudentApprovedResource(
      id: json['id'] as String,
      chapterId: json['chapter_id'] as String,
      chapterTitle: json['chapter_title'] as String,
      topicId: json['topic_id'] as String?,
      topicTitle: json['topic_title'] as String?,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      resourceType: json['resource_type'] as String,
      title: json['title'] as String,
      providerLabel: json['provider_label'] as String?,
      durationSeconds: (json['duration_seconds'] as num?)?.toInt(),
      contentUrl: json['content_url'] as String?,
      contentMarkdown: json['content_markdown'] as String?,
    );
  }
}

class StudentSharedLesson {
  const StudentSharedLesson({
    required this.topicId,
    required this.chapterId,
    required this.chapterTitle,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.status,
    required this.taughtDate,
    required this.summaryNotes,
    required this.myUnderstandingLevel,
    required this.myTrickyNote,
  });

  final String topicId;
  final String chapterId;
  final String chapterTitle;
  final String subjectId;
  final String subjectName;
  final String title;
  final String status;
  final String? taughtDate;
  final String? summaryNotes;
  final UnderstandingLevel? myUnderstandingLevel;
  final String? myTrickyNote;

  factory StudentSharedLesson.fromJson(Map<String, dynamic> json) {
    final rawLevel = json['my_understanding_level'] as String?;
    return StudentSharedLesson(
      topicId: json['topic_id'] as String,
      chapterId: json['chapter_id'] as String,
      chapterTitle: json['chapter_title'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      status: json['status'] as String,
      taughtDate: json['taught_date'] as String?,
      summaryNotes: json['summary_notes'] as String?,
      myUnderstandingLevel: rawLevel != null ? UnderstandingLevel.fromApi(rawLevel) : null,
      myTrickyNote: json['my_tricky_note'] as String?,
    );
  }
}

class StudentResourcesFeed {
  const StudentResourcesFeed({
    required this.studentId,
    required this.sectionId,
    required this.className,
    required this.sectionName,
    required this.sharedLessons,
    required this.items,
    required this.total,
  });

  final String studentId;
  final String? sectionId;
  final String? className;
  final String? sectionName;
  final List<StudentSharedLesson> sharedLessons;
  final List<StudentApprovedResource> items;
  final int total;

  factory StudentResourcesFeed.fromJson(Map<String, dynamic> json) {
    final lessonList = json['shared_lessons'] as List<dynamic>? ?? const [];
    final resList = json['items'] as List<dynamic>? ?? const [];
    return StudentResourcesFeed(
      studentId: json['student_id'] as String,
      sectionId: json['section_id'] as String?,
      className: json['class_name'] as String?,
      sectionName: json['section_name'] as String?,
      sharedLessons: lessonList
          .map((item) => StudentSharedLesson.fromJson(item as Map<String, dynamic>))
          .toList(),
      items: resList
          .map((item) => StudentApprovedResource.fromJson(item as Map<String, dynamic>))
          .toList(),
      total: (json['total'] as num?)?.toInt() ?? 0,
    );
  }
}

class LessonCheckResult {
  const LessonCheckResult({
    required this.id,
    required this.topicId,
    required this.studentId,
    required this.understandingLevel,
    required this.trickyNote,
  });

  final String id;
  final String topicId;
  final String studentId;
  final UnderstandingLevel understandingLevel;
  final String? trickyNote;

  factory LessonCheckResult.fromJson(Map<String, dynamic> json) {
    return LessonCheckResult(
      id: json['id'] as String,
      topicId: json['topic_id'] as String,
      studentId: json['student_id'] as String,
      understandingLevel: UnderstandingLevel.fromApi(json['understanding_level'] as String),
      trickyNote: json['tricky_note'] as String?,
    );
  }
}
