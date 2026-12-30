// Immutable Parent child Homework & Doubt read models strictly free of unverified AI drafts.

import '../../student/domain/student_homework_doubts_models.dart';

class ParentDoubtOverview {
  const ParentDoubtOverview({
    required this.totalThreads,
    required this.openCount,
    required this.answeredCount,
    required this.resolvedCount,
    required this.recentThreads,
  });

  final int totalThreads;
  final int openCount;
  final int answeredCount;
  final int resolvedCount;
  final List<StudentDoubtSummary> recentThreads;

  factory ParentDoubtOverview.fromJson(Map<String, dynamic> json) {
    final rawRecent = json['recent_threads'] as List<dynamic>? ?? const [];
    return ParentDoubtOverview(
      totalThreads: (json['total_threads'] as num?)?.toInt() ?? 0,
      openCount: (json['open_count'] as num?)?.toInt() ?? 0,
      answeredCount: (json['answered_count'] as num?)?.toInt() ?? 0,
      resolvedCount: (json['resolved_count'] as num?)?.toInt() ?? 0,
      recentThreads: rawRecent
          .map((e) => StudentDoubtSummary.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

class ParentChildAcademics {
  const ParentChildAcademics({
    required this.studentId,
    required this.fullName,
    this.className,
    this.sectionName,
    required this.homeworkItems,
    required this.doubtSummary,
    required this.quizzesAvailable,
  });

  final String studentId;
  final String fullName;
  final String? className;
  final String? sectionName;
  final List<StudentHomeworkTask> homeworkItems;
  final ParentDoubtOverview doubtSummary;
  final bool quizzesAvailable;

  factory ParentChildAcademics.fromJson(Map<String, dynamic> json) {
    final rawHw = json['homework_items'] as List<dynamic>? ?? const [];
    return ParentChildAcademics(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      className: json['class_name'] as String?,
      sectionName: json['section_name'] as String?,
      homeworkItems: rawHw
          .map((e) => StudentHomeworkTask.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      doubtSummary: ParentDoubtOverview.fromJson(
        json['doubt_summary'] as Map<String, dynamic>,
      ),
      quizzesAvailable: json['quizzes_available'] as bool? ?? false,
    );
  }
}
