// Immutable Parent child Homework, Doubt, Daily Quiz trend, and Report Card read models.

import '../../student/domain/student_assessments_models.dart';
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

class ParentQuizTrendEntry {
  const ParentQuizTrendEntry({
    required this.quizId,
    required this.title,
    required this.subjectName,
    required this.quizDate,
    this.autoScore,
    this.maxScore,
    this.percentage,
    this.submittedAt,
  });

  final String quizId;
  final String title;
  final String subjectName;
  final String quizDate;
  final double? autoScore;
  final double? maxScore;
  final int? percentage;
  final DateTime? submittedAt;

  factory ParentQuizTrendEntry.fromJson(Map<String, dynamic> json) {
    return ParentQuizTrendEntry(
      quizId: json['quiz_id'] as String,
      title: json['title'] as String,
      subjectName: json['subject_name'] as String,
      quizDate: json['quiz_date'] as String,
      autoScore: json['auto_score'] != null
          ? double.tryParse(json['auto_score'].toString())
          : null,
      maxScore: json['max_score'] != null
          ? double.tryParse(json['max_score'].toString())
          : null,
      percentage: (json['percentage'] as num?)?.toInt(),
      submittedAt: json['submitted_at'] != null
          ? DateTime.parse(json['submitted_at'] as String)
          : null,
    );
  }
}

class ParentQuizOverview {
  const ParentQuizOverview({
    required this.attemptedCount,
    required this.totalPublished,
    this.weeklyAveragePercent,
    this.latestQuiz,
    required this.recentQuizzes,
  });

  final int attemptedCount;
  final int totalPublished;
  final int? weeklyAveragePercent;
  final ParentQuizTrendEntry? latestQuiz;
  final List<ParentQuizTrendEntry> recentQuizzes;

  factory ParentQuizOverview.fromJson(Map<String, dynamic> json) {
    final rawLatest = json['latest_quiz'] as Map<String, dynamic>?;
    final rawRecent = json['recent_quizzes'] as List<dynamic>? ?? const [];
    return ParentQuizOverview(
      attemptedCount: (json['attempted_count'] as num?)?.toInt() ?? 0,
      totalPublished: (json['total_published'] as num?)?.toInt() ?? 0,
      weeklyAveragePercent: (json['weekly_average_percent'] as num?)?.toInt(),
      latestQuiz: rawLatest != null ? ParentQuizTrendEntry.fromJson(rawLatest) : null,
      recentQuizzes: rawRecent
          .map((e) => ParentQuizTrendEntry.fromJson(e as Map<String, dynamic>))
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
    this.quizSummary,
  });

  final String studentId;
  final String fullName;
  final String? className;
  final String? sectionName;
  final List<StudentHomeworkTask> homeworkItems;
  final ParentDoubtOverview doubtSummary;
  final bool quizzesAvailable;
  final ParentQuizOverview? quizSummary;

  factory ParentChildAcademics.fromJson(Map<String, dynamic> json) {
    final rawHw = json['homework_items'] as List<dynamic>? ?? const [];
    final rawQuizSummary = json['quiz_summary'] as Map<String, dynamic>?;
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
      quizSummary:
          rawQuizSummary != null ? ParentQuizOverview.fromJson(rawQuizSummary) : null,
    );
  }
}

class ParentReportCard {
  const ParentReportCard({
    required this.studentId,
    required this.fullName,
    this.className,
    this.sectionName,
    required this.terms,
  });

  final String studentId;
  final String fullName;
  final String? className;
  final String? sectionName;
  final List<TermResultsGroup> terms;

  factory ParentReportCard.fromJson(Map<String, dynamic> json) {
    final rawTerms = json['terms'] as List<dynamic>? ?? const [];
    return ParentReportCard(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      className: json['class_name'] as String?,
      sectionName: json['section_name'] as String?,
      terms: rawTerms
          .map((e) => TermResultsGroup.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
