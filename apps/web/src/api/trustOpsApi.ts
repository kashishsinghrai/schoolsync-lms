// Typed School Admin API clients for Fees Management, Parent Concerns, and Trust SLAs.

import type {
  ConcernCategory,
  ConcernDetailResponse,
  ConcernListResponse,
  ConcernStatus,
  CreateFeeStructurePayload,
  FeePaymentReceiptDetail,
  FeeStructureItem,
  FeeStructureListResponse,
  GenerateInvoicesResponse,
  InvoiceStatus,
  RecordFeePaymentPayload,
  RecordFeePaymentResponse,
  SchoolFeeLedgerResponse,
  SchoolTrustScorecardResponse,
  StudentFeeInvoiceItem,
  TrustSlaConfigResponse,
  TrustSlaSettingItem,
  UpdateConcernPayload,
} from '../types/trustOps'
import { apiRequest } from './client'

export function fetchFeeStructures(params: {
  academicYearId?: string
  classId?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<FeeStructureListResponse> {
  const qs = new URLSearchParams()
  if (params.academicYearId) {
    qs.set('academic_year_id', params.academicYearId)
  }
  if (params.classId) {
    qs.set('class_id', params.classId)
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<FeeStructureListResponse>(
    `/api/v1/school/fee-structures?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function createFeeStructure(
  payload: CreateFeeStructurePayload,
): Promise<FeeStructureItem> {
  return apiRequest<FeeStructureItem>('/api/v1/school/fee-structures', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function generateFeeInvoices(
  structureId: string,
  sectionId?: string | null,
): Promise<GenerateInvoicesResponse> {
  return apiRequest<GenerateInvoicesResponse>(
    `/api/v1/school/fee-structures/${encodeURIComponent(structureId)}/generate-invoices`,
    {
      method: 'POST',
      auth: true,
      body: sectionId ? { section_id: sectionId } : {},
    },
  )
}

export function fetchSchoolFeeLedger(params: {
  status?: InvoiceStatus
  academicYearId?: string
  search?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<SchoolFeeLedgerResponse> {
  const qs = new URLSearchParams()
  if (params.status) {
    qs.set('status', params.status)
  }
  if (params.academicYearId) {
    qs.set('academic_year_id', params.academicYearId)
  }
  if (params.search && params.search.trim()) {
    qs.set('search', params.search.trim())
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<SchoolFeeLedgerResponse>(
    `/api/v1/school/fee-ledger?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function recordFeePayment(
  invoiceId: string,
  payload: RecordFeePaymentPayload,
): Promise<RecordFeePaymentResponse> {
  return apiRequest<RecordFeePaymentResponse>(
    `/api/v1/school/fee-invoices/${encodeURIComponent(invoiceId)}/payments`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function sendFeeReminder(invoiceId: string): Promise<StudentFeeInvoiceItem> {
  return apiRequest<StudentFeeInvoiceItem>(
    `/api/v1/school/fee-invoices/${encodeURIComponent(invoiceId)}/remind`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function fetchSchoolFeeReceipt(
  paymentId: string,
  signal?: AbortSignal,
): Promise<FeePaymentReceiptDetail> {
  return apiRequest<FeePaymentReceiptDetail>(
    `/api/v1/school/fee-payments/${encodeURIComponent(paymentId)}/receipt`,
    { method: 'GET', auth: true, signal },
  )
}

export function fetchSchoolConcerns(params: {
  status?: ConcernStatus
  category?: ConcernCategory
  search?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<ConcernListResponse> {
  const qs = new URLSearchParams()
  if (params.status) {
    qs.set('status', params.status)
  }
  if (params.category) {
    qs.set('category', params.category)
  }
  if (params.search && params.search.trim()) {
    qs.set('search', params.search.trim())
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<ConcernListResponse>(
    `/api/v1/school/concerns?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function fetchSchoolConcernDetail(
  concernId: string,
  signal?: AbortSignal,
): Promise<ConcernDetailResponse> {
  return apiRequest<ConcernDetailResponse>(
    `/api/v1/school/concerns/${encodeURIComponent(concernId)}`,
    { method: 'GET', auth: true, signal },
  )
}

export function updateSchoolConcern(
  concernId: string,
  payload: UpdateConcernPayload,
): Promise<ConcernDetailResponse> {
  return apiRequest<ConcernDetailResponse>(
    `/api/v1/school/concerns/${encodeURIComponent(concernId)}`,
    {
      method: 'PATCH',
      auth: true,
      body: payload,
    },
  )
}

export function fetchSchoolTrustSlas(
  academicYearId?: string,
  signal?: AbortSignal,
): Promise<TrustSlaConfigResponse> {
  const qs = new URLSearchParams()
  if (academicYearId) {
    qs.set('academic_year_id', academicYearId)
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return apiRequest<TrustSlaConfigResponse>(
    `/api/v1/school/trust-slas${suffix}`,
    { method: 'GET', auth: true, signal },
  )
}

export function updateSchoolTrustSlas(payload: {
  academic_year_id: string
  items: Pick<TrustSlaSettingItem, 'metric_key' | 'display_title' | 'target_value' | 'is_enabled'>[]
}): Promise<TrustSlaConfigResponse> {
  return apiRequest<TrustSlaConfigResponse>('/api/v1/school/trust-slas', {
    method: 'PUT',
    auth: true,
    body: payload,
  })
}

export function fetchSchoolTrustScorecard(
  academicYearId?: string,
  signal?: AbortSignal,
): Promise<SchoolTrustScorecardResponse> {
  const qs = new URLSearchParams()
  if (academicYearId) {
    qs.set('academic_year_id', academicYearId)
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return apiRequest<SchoolTrustScorecardResponse>(
    `/api/v1/school/trust-slas/scorecard${suffix}`,
    { method: 'GET', auth: true, signal },
  )
}
