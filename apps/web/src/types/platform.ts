// TypeScript definitions matching FastAPI platform school and audit log schemas.

import type { SchoolStatus } from './auth'

export interface SchoolRoleCounts {
  admins: number
  teachers: number
  parents: number
  students: number
}

export interface PlatformSchoolSummary {
  id: string
  name: string
  code: string
  board: string | null
  city: string | null
  state: string | null
  status: SchoolStatus
  admin_email_verified: boolean
  verification_expires_at: string | null
  verification_expired: boolean
  approved_at: string | null
  rejection_reason: string | null
  identity_verified_note: string | null
  created_at: string
  counts: SchoolRoleCounts
}

export interface PlatformSchoolListResponse {
  items: PlatformSchoolSummary[]
  total: number
  limit: number
  offset: number
}

export interface ApproveSchoolPayload {
  identity_verified_note: string | null
}

export interface RejectSchoolPayload {
  rejection_reason: string
}

export interface SuspendSchoolPayload {
  reason: string
}

export interface ReactivateSchoolPayload {
  reason: string
}

export interface PlatformAuditLogItem {
  id: string
  school_id: string | null
  action: string
  entity_type: string
  school_entity_id: string | null
  actor_role: string | null
  request_id: string | null
  metadata: Record<string, unknown> | null
  created_at: string
}

export interface PlatformAuditLogListResponse {
  items: PlatformAuditLogItem[]
  total: number
  limit: number
  offset: number
}
