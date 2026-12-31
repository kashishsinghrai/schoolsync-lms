// TypeScript contracts matching PR 7C Mind Maps and Prediction Model Papers endpoints.

import type { QuestionOptionItem } from './assessments'

export interface MindMapNodeItem {
  id: string
  label: string
  summary: string
  parent_id: string | null
  level: number
}

export interface MindMapEdgeItem {
  id: string
  source_id: string
  target_id: string
  relation_label: string
}

export interface MindMapStaffItem {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  chapter_id: string
  chapter_title: string
  title: string
  nodes: MindMapNodeItem[]
  edges: MindMapEdgeItem[]
  ai_generated: boolean
  human_verified: boolean
  verified_at: string | null
  created_at: string
  updated_at: string
}

export interface MindMapStaffListResponse {
  items: MindMapStaffItem[]
  total: number
  limit: number
  offset: number
}

export interface GenerateMindMapPayload {
  chapter_id: string
  title?: string | null
  focus_notes?: string
}

export interface UpdateMindMapPayload {
  title?: string
  nodes?: MindMapNodeItem[]
  edges?: MindMapEdgeItem[]
  mark_verified?: boolean
}

export interface WeightageEntryItem {
  chapter_title: string
  weightage_percent: number
  predicted_marks: number
  trend_note: string
}

export interface ModelPaperQuestionItem {
  question_no: number
  prompt: string
  question_type: 'MCQ' | 'SHORT_ANSWER'
  difficulty: 'EASY' | 'MEDIUM' | 'HARD'
  marks: number
  options: QuestionOptionItem[]
  correct_key: string
  explanation: string
  chapter_title: string
}

export interface ModelPaperStaffItem {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  title: string
  board_name: string
  duration_minutes: number
  total_marks: number
  practice_label: string
  weightage: WeightageEntryItem[]
  instructions: string[]
  questions: ModelPaperQuestionItem[]
  ai_generated: boolean
  human_verified: boolean
  verified_at: string | null
  created_at: string
  updated_at: string
}

export interface ModelPaperStaffListResponse {
  items: ModelPaperStaffItem[]
  total: number
  limit: number
  offset: number
}

export interface GenerateModelPaperPayload {
  section_id: string
  subject_id: string
  title?: string | null
  board_name?: string | null
  duration_minutes: number
  total_marks: number
  chapter_titles?: string[] | null
  focus_notes?: string
}

export interface UpdateModelPaperPayload {
  title?: string
  board_name?: string
  duration_minutes?: number
  weightage?: WeightageEntryItem[]
  instructions?: string[]
  questions?: ModelPaperQuestionItem[]
  mark_verified?: boolean
}

export interface SchoolChapterChoiceItem {
  id: string
  section_id: string
  subject_id: string
  class_name: string
  section_name: string
  subject_name: string
  title: string
  sequence_no: number
}

export interface SchoolChapterChoiceListResponse {
  items: SchoolChapterChoiceItem[]
  total: number
  limit: number
  offset: number
}
