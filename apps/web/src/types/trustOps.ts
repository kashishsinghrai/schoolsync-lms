// TypeScript contracts matching FastAPI Phase 6D fees, concerns, and Trust SLA schemas.

export type FeeCategory = 'TUITION' | 'LAB' | 'BUS' | 'EXAM' | 'OTHER'
export type InvoiceStatus = 'PENDING' | 'DUE_SOON' | 'PARTIAL' | 'PAID' | 'OVERDUE' | 'WAIVED'
export type PaymentMode = 'CASH' | 'UPI' | 'CARD' | 'BANK_TRANSFER'
export type ConcernCategory = 'BUS' | 'STUDIES' | 'FEES' | 'OTHER'
export type ConcernStatus = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED'
export type TrustSlaStatusTag = 'MET' | 'DELAYED' | 'NO_DATA'

export interface FeeStructureItem {
  id: string
  academic_year_id: string
  academic_year_name: string
  class_id: string | null
  class_name: string | null
  title: string
  category: FeeCategory
  amount_paise: number
  due_date: string
  is_active: boolean
  invoice_count: number
  created_at: string
}

export interface FeeStructureListResponse {
  items: FeeStructureItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateFeeStructurePayload {
  academic_year_id: string
  class_id?: string | null
  title: string
  category: FeeCategory
  amount_paise: number
  due_date: string
}

export interface GenerateInvoicesResponse {
  structure_id: string
  created_count: number
  skipped_count: number
}

export interface FeePaymentReceiptItem {
  id: string
  invoice_id: string
  student_id: string
  amount_paise: number
  payment_mode: PaymentMode
  receipt_number: string
  external_reference: string | null
  notes: string | null
  recorded_by_name: string
  paid_at: string
  created_at: string
}

export interface FeePaymentReceiptDetail {
  id: string
  receipt_number: string
  school_name: string
  school_code: string
  invoice_id: string
  invoice_title: string
  category: FeeCategory
  student_id: string
  student_name: string
  admission_number: string | null
  class_name: string | null
  section_name: string | null
  amount_paise: number
  invoice_total_paise: number
  invoice_paid_paise: number
  balance_paise: number
  payment_mode: PaymentMode
  external_reference: string | null
  notes: string | null
  recorded_by_name: string
  paid_at: string
}

export interface StudentFeeInvoiceItem {
  id: string
  student_id: string
  student_name: string
  admission_number: string | null
  class_name: string | null
  section_name: string | null
  fee_structure_id: string
  title: string
  category: FeeCategory
  amount_paise: number
  paid_paise: number
  balance_paise: number
  due_date: string
  status: InvoiceStatus
  last_reminded_at: string | null
  version: number
  payments: FeePaymentReceiptItem[]
}

export interface FeeLedgerSummary {
  total_billed_paise: number
  total_collected_paise: number
  due_within_7_days_paise: number
  overdue_balance_paise: number
  total_invoices: number
  overdue_count: number
  paid_count: number
}

export interface SchoolFeeLedgerResponse {
  summary: FeeLedgerSummary
  items: StudentFeeInvoiceItem[]
  total: number
  limit: number
  offset: number
}

export interface RecordFeePaymentPayload {
  amount_paise: number
  payment_mode: PaymentMode
  external_reference?: string | null
  notes?: string | null
  expected_version?: number
  client_request_id?: string | null
}

export interface RecordFeePaymentResponse {
  invoice: StudentFeeInvoiceItem
  payment: FeePaymentReceiptItem
}

export interface ConcernTimelineEntry {
  id: string
  actor_name: string
  actor_role: string
  status_snapshot: ConcernStatus
  note_text: string
  attachment_download_path: string | null
  created_at: string
}

export interface ConcernSummaryItem {
  id: string
  ticket_code: string
  student_id: string
  student_name: string
  parent_name: string
  category: ConcernCategory
  subject: string
  status: ConcernStatus
  assigned_to_user_id: string | null
  assigned_to_name: string | null
  sla_due_at: string
  sla_breached: boolean
  first_responded_at: string | null
  resolved_at: string | null
  version: number
  created_at: string
  updated_at: string
}

export interface ConcernDetailResponse extends ConcernSummaryItem {
  message_text: string
  attachment_download_path: string | null
  resolution_summary: string | null
  updates: ConcernTimelineEntry[]
}

export interface ConcernListResponse {
  open_count: number
  in_progress_count: number
  resolved_count: number
  overdue_sla_count: number
  items: ConcernSummaryItem[]
  total: number
  limit: number
  offset: number
}

export interface UpdateConcernPayload {
  expected_version: number
  status?: ConcernStatus
  assigned_to_user_id?: string | null
  note_text?: string | null
  resolution_summary?: string | null
  attachment_key?: string | null
}

export interface TrustSlaSettingItem {
  metric_key:
    | 'attendance_sla'
    | 'syllabus_pace'
    | 'homework_turnaround'
    | 'doubt_turnaround'
    | 'concern_sla'
  display_title: string
  target_value: string
  is_enabled: boolean
  updated_at: string | null
}

export interface TrustSlaConfigResponse {
  academic_year_id: string
  academic_year_name: string
  items: TrustSlaSettingItem[]
}

export interface TrustSlaMetricEvaluation {
  metric_key: string
  display_title: string
  target_label: string
  actual_label: string
  compliance_percent: number | null
  sample_count: number
  met: boolean
  status_tag: TrustSlaStatusTag
}

export interface SchoolTrustScorecardResponse {
  academic_year_id: string
  academic_year_name: string
  met_count: number
  evaluated_count: number
  metrics: TrustSlaMetricEvaluation[]
}
