// Immutable domain models matching Phase 6A teacher syllabus, AI summary, and resources endpoints.

enum SyllabusProgressStatus {
  planned('PLANNED'),
  inProgress('IN_PROGRESS'),
  completed('COMPLETED'),
  shifted('SHIFTED');

  const SyllabusProgressStatus(this.apiValue);
  final String apiValue;

  static SyllabusProgressStatus fromApi(String raw) => switch (raw.toUpperCase()) {
        'IN_PROGRESS' => SyllabusProgressStatus.inProgress,
        'COMPLETED' => SyllabusProgressStatus.completed,
        'SHIFTED' => SyllabusProgressStatus.shifted,
        _ => SyllabusProgressStatus.planned,
      };
}

enum ResourceApprovalState {
  suggested('SUGGESTED'),
  approved('APPROVED'),
  skipped('SKIPPED');

  const ResourceApprovalState(this.apiValue);
  final String apiValue;

  static ResourceApprovalState fromApi(String raw) => switch (raw.toUpperCase()) {
        'APPROVED' => ResourceApprovalState.approved,
        'SKIPPED' => ResourceApprovalState.skipped,
        _ => ResourceApprovalState.suggested,
      };
}

class TeacherSyllabusAssignment {
  const TeacherSyllabusAssignment({
    required this.sectionId,
    required this.className,
    required this.gradeLevel,
    required this.sectionName,
    required this.academicYearId,
    required this.academicYearName,
    required this.subjectId,
    required this.subjectCode,
    required this.subjectName,
    required this.weeklyPeriods,
    required this.isClassTeacher,
  });

  final String sectionId;
  final String className;
  final int gradeLevel;
  final String sectionName;
  final String academicYearId;
  final String academicYearName;
  final String subjectId;
  final String subjectCode;
  final String subjectName;
  final int? weeklyPeriods;
  final bool isClassTeacher;

  factory TeacherSyllabusAssignment.fromJson(Map<String, dynamic> json) {
    return TeacherSyllabusAssignment(
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      sectionName: json['section_name'] as String,
      academicYearId: json['academic_year_id'] as String,
      academicYearName: json['academic_year_name'] as String,
      subjectId: json['subject_id'] as String,
      subjectCode: json['subject_code'] as String,
      subjectName: json['subject_name'] as String,
      weeklyPeriods: (json['weekly_periods'] as num?)?.toInt(),
      isClassTeacher: json['is_class_teacher'] as bool? ?? false,
    );
  }
}

class SyllabusTopicSummary {
  const SyllabusTopicSummary({
    required this.id,
    required this.chapterId,
    required this.sequenceNo,
    required this.title,
    required this.plannedDate,
    required this.shiftedDate,
    required this.taughtDate,
    required this.periodsSpent,
    required this.status,
    required this.summaryNotes,
    required this.summaryShared,
    required this.lessonCheckCounts,
  });

  final String id;
  final String chapterId;
  final int sequenceNo;
  final String title;
  final String plannedDate;
  final String? shiftedDate;
  final String? taughtDate;
  final int periodsSpent;
  final SyllabusProgressStatus status;
  final String? summaryNotes;
  final bool summaryShared;
  final Map<String, int> lessonCheckCounts;

  bool get isCompleted => status == SyllabusProgressStatus.completed;

  factory SyllabusTopicSummary.fromJson(Map<String, dynamic> json) {
    final rawCounts = json['lesson_check_counts'] as Map<String, dynamic>? ?? const {};
    return SyllabusTopicSummary(
      id: json['id'] as String,
      chapterId: json['chapter_id'] as String,
      sequenceNo: (json['sequence_no'] as num).toInt(),
      title: json['title'] as String,
      plannedDate: json['planned_date'] as String,
      shiftedDate: json['shifted_date'] as String?,
      taughtDate: json['taught_date'] as String?,
      periodsSpent: (json['periods_spent'] as num?)?.toInt() ?? 0,
      status: SyllabusProgressStatus.fromApi(json['status'] as String),
      summaryNotes: json['summary_notes'] as String?,
      summaryShared: json['summary_shared'] as bool? ?? false,
      lessonCheckCounts: rawCounts.map((k, v) => MapEntry(k, (v as num).toInt())),
    );
  }
}

class SyllabusChapterSummary {
  const SyllabusChapterSummary({
    required this.id,
    required this.subjectId,
    required this.subjectName,
    required this.termLabel,
    required this.sequenceNo,
    required this.title,
    required this.plannedPeriods,
    required this.plannedStartDate,
    required this.plannedEndDate,
    required this.shiftedEndDate,
    required this.pendingShiftDays,
    required this.approvedShiftDays,
    required this.status,
    required this.substituteRequested,
    required this.completedTopics,
    required this.totalTopics,
    required this.topics,
  });

  final String id;
  final String subjectId;
  final String subjectName;
  final String termLabel;
  final int sequenceNo;
  final String title;
  final int plannedPeriods;
  final String plannedStartDate;
  final String plannedEndDate;
  final String? shiftedEndDate;
  final int pendingShiftDays;
  final int approvedShiftDays;
  final SyllabusProgressStatus status;
  final bool substituteRequested;
  final int completedTopics;
  final int totalTopics;
  final List<SyllabusTopicSummary> topics;

  factory SyllabusChapterSummary.fromJson(Map<String, dynamic> json) {
    final topicList = json['topics'] as List<dynamic>? ?? const [];
    return SyllabusChapterSummary(
      id: json['id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      termLabel: json['term_label'] as String,
      sequenceNo: (json['sequence_no'] as num).toInt(),
      title: json['title'] as String,
      plannedPeriods: (json['planned_periods'] as num).toInt(),
      plannedStartDate: json['planned_start_date'] as String,
      plannedEndDate: json['planned_end_date'] as String,
      shiftedEndDate: json['shifted_end_date'] as String?,
      pendingShiftDays: (json['pending_shift_days'] as num?)?.toInt() ?? 0,
      approvedShiftDays: (json['approved_shift_days'] as num?)?.toInt() ?? 0,
      status: SyllabusProgressStatus.fromApi(json['status'] as String),
      substituteRequested: json['substitute_requested'] as bool? ?? false,
      completedTopics: (json['completed_topics'] as num?)?.toInt() ?? 0,
      totalTopics: (json['total_topics'] as num?)?.toInt() ?? 0,
      topics: topicList
          .map((item) => SyllabusTopicSummary.fromJson(item as Map<String, dynamic>))
          .toList(),
    );
  }
}

class TeacherSyllabusPlan {
  const TeacherSyllabusPlan({
    required this.sectionId,
    required this.className,
    required this.gradeLevel,
    required this.sectionName,
    required this.academicYearId,
    required this.academicYearName,
    required this.schoolTimezone,
    required this.completionPercent,
    required this.chapters,
  });

  final String sectionId;
  final String className;
  final int gradeLevel;
  final String sectionName;
  final String academicYearId;
  final String academicYearName;
  final String schoolTimezone;
  final int completionPercent;
  final List<SyllabusChapterSummary> chapters;

  String get sectionDisplayName => '$className — Section $sectionName';

  factory TeacherSyllabusPlan.fromJson(Map<String, dynamic> json) {
    final chapterList = json['chapters'] as List<dynamic>? ?? const [];
    return TeacherSyllabusPlan(
      sectionId: json['section_id'] as String,
      className: json['class_name'] as String,
      gradeLevel: (json['grade_level'] as num).toInt(),
      sectionName: json['section_name'] as String,
      academicYearId: json['academic_year_id'] as String,
      academicYearName: json['academic_year_name'] as String,
      schoolTimezone: json['school_timezone'] as String,
      completionPercent: (json['completion_percent'] as num?)?.toInt() ?? 0,
      chapters: chapterList
          .map((item) => SyllabusChapterSummary.fromJson(item as Map<String, dynamic>))
          .toList(),
    );
  }
}

class LessonAISummaryDraft {
  const LessonAISummaryDraft({
    required this.topicId,
    required this.providerName,
    required this.modelName,
    required this.keyConcepts,
    required this.simpleSummary,
    required this.realWorldExample,
    required this.checkPrompt,
  });

  final String topicId;
  final String providerName;
  final String modelName;
  final List<String> keyConcepts;
  final String simpleSummary;
  final String realWorldExample;
  final String checkPrompt;

  factory LessonAISummaryDraft.fromJson(Map<String, dynamic> json) {
    final draft = json['draft'] as Map<String, dynamic>;
    final concepts = draft['key_concepts'] as List<dynamic>? ?? const [];
    return LessonAISummaryDraft(
      topicId: json['topic_id'] as String,
      providerName: json['provider_name'] as String,
      modelName: json['model_name'] as String,
      keyConcepts: concepts.map((e) => e.toString()).toList(),
      simpleSummary: draft['simple_summary'] as String,
      realWorldExample: draft['real_world_example'] as String,
      checkPrompt: draft['check_prompt'] as String,
    );
  }
}

class LearningResourceItem {
  const LearningResourceItem({
    required this.id,
    required this.chapterId,
    required this.topicId,
    required this.resourceType,
    required this.title,
    required this.providerLabel,
    required this.durationSeconds,
    required this.contentUrl,
    required this.contentMarkdown,
    required this.approvalStatus,
    required this.aiGenerated,
  });

  final String id;
  final String chapterId;
  final String? topicId;
  final String resourceType;
  final String title;
  final String? providerLabel;
  final int? durationSeconds;
  final String? contentUrl;
  final String? contentMarkdown;
  final ResourceApprovalState approvalStatus;
  final bool aiGenerated;

  factory LearningResourceItem.fromJson(Map<String, dynamic> json) {
    return LearningResourceItem(
      id: json['id'] as String,
      chapterId: json['chapter_id'] as String,
      topicId: json['topic_id'] as String?,
      resourceType: json['resource_type'] as String,
      title: json['title'] as String,
      providerLabel: json['provider_label'] as String?,
      durationSeconds: (json['duration_seconds'] as num?)?.toInt(),
      contentUrl: json['content_url'] as String?,
      contentMarkdown: json['content_markdown'] as String?,
      approvalStatus: ResourceApprovalState.fromApi(json['approval_status'] as String),
      aiGenerated: json['ai_generated'] as bool? ?? false,
    );
  }
}

class LessonCheckSummary {
  const LessonCheckSummary({
    required this.topicId,
    required this.totalResponses,
    required this.understoodCount,
    required this.partlyCount,
    required this.needsHelpCount,
    required this.trickyNotes,
  });

  final String topicId;
  final int totalResponses;
  final int understoodCount;
  final int partlyCount;
  final int needsHelpCount;
  final List<String> trickyNotes;

  factory LessonCheckSummary.fromJson(Map<String, dynamic> json) {
    final notes = json['tricky_notes'] as List<dynamic>? ?? const [];
    return LessonCheckSummary(
      topicId: json['topic_id'] as String,
      totalResponses: (json['total_responses'] as num?)?.toInt() ?? 0,
      understoodCount: (json['understood_count'] as num?)?.toInt() ?? 0,
      partlyCount: (json['partly_count'] as num?)?.toInt() ?? 0,
      needsHelpCount: (json['needs_help_count'] as num?)?.toInt() ?? 0,
      trickyNotes: notes.map((e) => e.toString()).toList(),
    );
  }
}
