// Domain models for Student Mind Maps and Prediction-Based Model Papers.

import 'student_assessments_models.dart';

class MindMapNode {
  const MindMapNode({
    required this.id,
    required this.label,
    required this.summary,
    this.parentId,
    required this.level,
  });

  final String id;
  final String label;
  final String summary;
  final String? parentId;
  final int level;

  factory MindMapNode.fromJson(Map<String, dynamic> json) {
    return MindMapNode(
      id: json['id'] as String,
      label: json['label'] as String,
      summary: json['summary'] as String,
      parentId: json['parent_id'] as String?,
      level: (json['level'] as num?)?.toInt() ?? 0,
    );
  }
}

class MindMapEdge {
  const MindMapEdge({
    required this.id,
    required this.sourceId,
    required this.targetId,
    required this.relationLabel,
  });

  final String id;
  final String sourceId;
  final String targetId;
  final String relationLabel;

  factory MindMapEdge.fromJson(Map<String, dynamic> json) {
    return MindMapEdge(
      id: json['id'] as String,
      sourceId: json['source_id'] as String,
      targetId: json['target_id'] as String,
      relationLabel: json['relation_label'] as String? ?? 'connects',
    );
  }
}

class StudentMindMapItem {
  const StudentMindMapItem({
    required this.id,
    required this.subjectId,
    required this.subjectName,
    required this.chapterId,
    required this.chapterTitle,
    required this.title,
    required this.nodes,
    required this.edges,
    this.verifiedAt,
  });

  final String id;
  final String subjectId;
  final String subjectName;
  final String chapterId;
  final String chapterTitle;
  final String title;
  final List<MindMapNode> nodes;
  final List<MindMapEdge> edges;
  final DateTime? verifiedAt;

  factory StudentMindMapItem.fromJson(Map<String, dynamic> json) {
    return StudentMindMapItem(
      id: json['id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      chapterId: json['chapter_id'] as String,
      chapterTitle: json['chapter_title'] as String,
      title: json['title'] as String,
      nodes: (json['nodes'] as List<dynamic>? ?? const [])
          .map((e) => MindMapNode.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      edges: (json['edges'] as List<dynamic>? ?? const [])
          .map((e) => MindMapEdge.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      verifiedAt: json['verified_at'] != null
          ? DateTime.tryParse(json['verified_at'] as String)
          : null,
    );
  }
}

class ModelPaperWeightage {
  const ModelPaperWeightage({
    required this.chapterTitle,
    required this.weightagePercent,
    required this.predictedMarks,
    required this.trendNote,
  });

  final String chapterTitle;
  final int weightagePercent;
  final int predictedMarks;
  final String trendNote;

  factory ModelPaperWeightage.fromJson(Map<String, dynamic> json) {
    return ModelPaperWeightage(
      chapterTitle: json['chapter_title'] as String,
      weightagePercent: (json['weightage_percent'] as num).toInt(),
      predictedMarks: (json['predicted_marks'] as num).toInt(),
      trendNote: json['trend_note'] as String,
    );
  }
}

class ModelPaperQuestionView {
  const ModelPaperQuestionView({
    required this.questionNo,
    required this.prompt,
    required this.questionType,
    required this.difficulty,
    required this.marks,
    required this.options,
    required this.chapterTitle,
  });

  final int questionNo;
  final String prompt;
  final String questionType;
  final String difficulty;
  final int marks;
  final List<QuizQuestionOption> options;
  final String chapterTitle;

  factory ModelPaperQuestionView.fromJson(Map<String, dynamic> json) {
    return ModelPaperQuestionView(
      questionNo: (json['question_no'] as num).toInt(),
      prompt: json['prompt'] as String,
      questionType: json['question_type'] as String,
      difficulty: json['difficulty'] as String,
      marks: (json['marks'] as num).toInt(),
      options: (json['options'] as List<dynamic>? ?? const [])
          .map((e) => QuizQuestionOption.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      chapterTitle: json['chapter_title'] as String,
    );
  }
}

class StudentModelPaperSummary {
  const StudentModelPaperSummary({
    required this.id,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.boardName,
    required this.durationMinutes,
    required this.totalMarks,
    required this.questionCount,
    required this.practiceLabel,
    required this.weightage,
    this.verifiedAt,
  });

  final String id;
  final String subjectId;
  final String subjectName;
  final String title;
  final String boardName;
  final int durationMinutes;
  final int totalMarks;
  final int questionCount;
  final String practiceLabel;
  final List<ModelPaperWeightage> weightage;
  final DateTime? verifiedAt;

  factory StudentModelPaperSummary.fromJson(Map<String, dynamic> json) {
    return StudentModelPaperSummary(
      id: json['id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      boardName: json['board_name'] as String,
      durationMinutes: (json['duration_minutes'] as num).toInt(),
      totalMarks: (json['total_marks'] as num).toInt(),
      questionCount: (json['question_count'] as num?)?.toInt() ?? 0,
      practiceLabel: json['practice_label'] as String? ?? 'Practice Draft — Teacher Verified',
      weightage: (json['weightage'] as List<dynamic>? ?? const [])
          .map((e) => ModelPaperWeightage.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      verifiedAt: json['verified_at'] != null
          ? DateTime.tryParse(json['verified_at'] as String)
          : null,
    );
  }
}

class StudentModelPaperDetail {
  const StudentModelPaperDetail({
    required this.id,
    required this.subjectId,
    required this.subjectName,
    required this.title,
    required this.boardName,
    required this.durationMinutes,
    required this.totalMarks,
    required this.practiceLabel,
    required this.weightage,
    required this.instructions,
    required this.questions,
    this.verifiedAt,
  });

  final String id;
  final String subjectId;
  final String subjectName;
  final String title;
  final String boardName;
  final int durationMinutes;
  final int totalMarks;
  final String practiceLabel;
  final List<ModelPaperWeightage> weightage;
  final List<String> instructions;
  final List<ModelPaperQuestionView> questions;
  final DateTime? verifiedAt;

  factory StudentModelPaperDetail.fromJson(Map<String, dynamic> json) {
    return StudentModelPaperDetail(
      id: json['id'] as String,
      subjectId: json['subject_id'] as String,
      subjectName: json['subject_name'] as String,
      title: json['title'] as String,
      boardName: json['board_name'] as String,
      durationMinutes: (json['duration_minutes'] as num).toInt(),
      totalMarks: (json['total_marks'] as num).toInt(),
      practiceLabel: json['practice_label'] as String? ?? 'Practice Draft — Teacher Verified',
      weightage: (json['weightage'] as List<dynamic>? ?? const [])
          .map((e) => ModelPaperWeightage.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      instructions: (json['instructions'] as List<dynamic>? ?? const [])
          .map((e) => e.toString())
          .toList(growable: false),
      questions: (json['questions'] as List<dynamic>? ?? const [])
          .map((e) => ModelPaperQuestionView.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      verifiedAt: json['verified_at'] != null
          ? DateTime.tryParse(json['verified_at'] as String)
          : null,
    );
  }
}

class PracticeQuestionResult {
  const PracticeQuestionResult({
    required this.questionNo,
    required this.prompt,
    required this.questionType,
    this.submittedAnswer,
    required this.correctKey,
    required this.isCorrect,
    required this.marksAwarded,
    required this.maxMarks,
    required this.explanation,
  });

  final int questionNo;
  final String prompt;
  final String questionType;
  final String? submittedAnswer;
  final String correctKey;
  final bool isCorrect;
  final int marksAwarded;
  final int maxMarks;
  final String explanation;

  factory PracticeQuestionResult.fromJson(Map<String, dynamic> json) {
    return PracticeQuestionResult(
      questionNo: (json['question_no'] as num).toInt(),
      prompt: json['prompt'] as String,
      questionType: json['question_type'] as String,
      submittedAnswer: json['submitted_answer'] as String?,
      correctKey: json['correct_key'] as String,
      isCorrect: json['is_correct'] as bool? ?? false,
      marksAwarded: (json['marks_awarded'] as num).toInt(),
      maxMarks: (json['max_marks'] as num).toInt(),
      explanation: json['explanation'] as String,
    );
  }
}

class StudentModelPaperSubmitResult {
  const StudentModelPaperSubmitResult({
    required this.paperId,
    required this.title,
    required this.practiceLabel,
    required this.earnedMarks,
    required this.totalMarks,
    required this.percentage,
    required this.results,
  });

  final String paperId;
  final String title;
  final String practiceLabel;
  final int earnedMarks;
  final int totalMarks;
  final int percentage;
  final List<PracticeQuestionResult> results;

  factory StudentModelPaperSubmitResult.fromJson(Map<String, dynamic> json) {
    return StudentModelPaperSubmitResult(
      paperId: json['paper_id'] as String,
      title: json['title'] as String,
      practiceLabel: json['practice_label'] as String? ?? 'Practice Draft — Teacher Verified',
      earnedMarks: (json['earned_marks'] as num).toInt(),
      totalMarks: (json['total_marks'] as num).toInt(),
      percentage: (json['percentage'] as num).toInt(),
      results: (json['results'] as List<dynamic>? ?? const [])
          .map((e) => PracticeQuestionResult.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
