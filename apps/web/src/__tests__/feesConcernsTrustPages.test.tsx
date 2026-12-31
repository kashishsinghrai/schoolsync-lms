// Tests for School Admin Fees, Offline Receipts, Parent Concerns, and Trust SLA console.

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type { AuthUser } from '../types/auth'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const YEAR_ID = '33333333-3333-3333-3333-333333333333'
const CLASS_ID = '44444444-4444-4444-4444-444444444444'
const SECTION_ID = '55555555-5555-5555-5555-555555555555'
const STRUCTURE_ID = '66666666-6666-6666-6666-666666666666'
const INVOICE_ID = '77777777-7777-7777-7777-777777777777'
const PAYMENT_ID = '88888888-8888-8888-8888-888888888888'
const CONCERN_ID = '99999999-9999-9999-9999-999999999999'
const TEACHER_ID = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
const STUDENT_ID = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'

const SCHOOL_ADMIN: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  school_id: SCHOOL_ID,
  role: 'SCHOOL_ADMIN',
  full_name: 'Meera Kulkarni',
  email: 'meera@svm.edu',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-12-20T09:00:00Z',
  activated_at: '2026-12-20T09:00:00Z',
  last_login_at: '2026-12-30T06:00:00Z',
}

const SCHOOL = {
  id: SCHOOL_ID,
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED' as const,
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function renderRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

function readRequestUrl(input: RequestInfo | URL): string {
  if (typeof input === 'string') {
    return input
  }
  if (input instanceof URL) {
    return input.toString()
  }
  return input.url
}

describe('School Admin Fees and Concerns Console UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-pr6d-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it(
    'manages fee structures, invoice generation, offline receipts, and reminders with INR formatting',
    async () => {
      const user = userEvent.setup({ delay: null })
      let recordedPaise: number | null = null
      let remindCount = 0

      vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
        const url = readRequestUrl(input)
        const method = (init?.method ?? 'GET').toUpperCase()

        if (url.endsWith('/api/v1/auth/refresh')) {
          return jsonResponse({
            access_token: 'mock-access-token',
            token_type: 'bearer',
            expires_in: 900,
            user: SCHOOL_ADMIN,
            school: SCHOOL,
          })
        }

        if (url.endsWith('/api/v1/auth/me')) {
          return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
        }

        if (url.includes('/api/v1/school/academic-years')) {
          return jsonResponse({
            items: [
              {
                id: YEAR_ID,
                name: '2026-2027',
                start_date: '2026-04-01',
                end_date: '2027-03-31',
                is_current: true,
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          })
        }

        if (url.includes('/api/v1/school/classes')) {
          return jsonResponse({
            items: [
              { id: CLASS_ID, name: 'Class 8', grade_level: 8, is_active: true },
            ],
            total: 1,
            limit: 100,
            offset: 0,
          })
        }

        if (url.includes('/api/v1/school/sections')) {
          return jsonResponse({
            items: [
              {
                id: SECTION_ID,
                academic_year_id: YEAR_ID,
                academic_year_name: '2026-2027',
                class_id: CLASS_ID,
                class_name: 'Class 8',
                name: 'A',
                is_active: true,
                student_count: 28,
                primary_teacher_name: 'Rohan Deshmukh',
              },
            ],
            total: 1,
            limit: 100,
            offset: 0,
          })
        }

        if (url.includes('/api/v1/school/fee-ledger')) {
          return jsonResponse({
            summary: {
              total_billed_paise: 1500000,
              total_collected_paise: recordedPaise ? 1500000 : 1000000,
              due_within_7_days_paise: recordedPaise ? 0 : 500000,
              overdue_balance_paise: 0,
              total_invoices: 1,
              overdue_count: 0,
              paid_count: recordedPaise ? 1 : 0,
            },
            items: [
              {
                id: INVOICE_ID,
                student_id: STUDENT_ID,
                student_name: 'Aarav Patil',
                admission_number: 'SVM-8A-01',
                class_name: 'Class 8',
                section_name: 'A',
                fee_structure_id: STRUCTURE_ID,
                title: 'Term 2 Tuition',
                category: 'TUITION',
                amount_paise: 1500000,
                paid_paise: recordedPaise ? 1500000 : 1000000,
                balance_paise: recordedPaise ? 0 : 500000,
                due_date: '2026-12-30',
                status: recordedPaise ? 'PAID' : 'DUE_SOON',
                last_reminded_at: remindCount > 0 ? '2026-12-30T10:00:00Z' : null,
                version: recordedPaise ? 2 : 1,
                payments: recordedPaise
                  ? [
                      {
                        id: PAYMENT_ID,
                        invoice_id: INVOICE_ID,
                        student_id: STUDENT_ID,
                        amount_paise: recordedPaise,
                        payment_mode: 'UPI',
                        receipt_number: 'REC-2026-0001',
                        external_reference: 'UTR-778899',
                        notes: 'Paid at counter',
                        recorded_by_name: 'Meera Kulkarni',
                        paid_at: '2026-12-30T09:15:00Z',
                        created_at: '2026-12-30T09:15:00Z',
                      },
                    ]
                  : [],
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          })
        }

        if (url.endsWith(`/api/v1/school/fee-invoices/${INVOICE_ID}/remind`) && method === 'POST') {
          remindCount += 1
          return jsonResponse({
            id: INVOICE_ID,
            student_id: STUDENT_ID,
            student_name: 'Aarav Patil',
            admission_number: 'SVM-8A-01',
            class_name: 'Class 8',
            section_name: 'A',
            fee_structure_id: STRUCTURE_ID,
            title: 'Term 2 Tuition',
            category: 'TUITION',
            amount_paise: 1500000,
            paid_paise: 1000000,
            balance_paise: 500000,
            due_date: '2026-12-30',
            status: 'DUE_SOON',
            last_reminded_at: '2026-12-30T10:00:00Z',
            version: 1,
            payments: [],
          })
        }

        if (url.endsWith(`/api/v1/school/fee-invoices/${INVOICE_ID}/payments`) && method === 'POST') {
          const parsed = JSON.parse(String(init?.body ?? '{}')) as { amount_paise: number }
          recordedPaise = parsed.amount_paise
          return jsonResponse(
            {
              invoice: {
                id: INVOICE_ID,
                student_id: STUDENT_ID,
                student_name: 'Aarav Patil',
                admission_number: 'SVM-8A-01',
                class_name: 'Class 8',
                section_name: 'A',
                fee_structure_id: STRUCTURE_ID,
                title: 'Term 2 Tuition',
                category: 'TUITION',
                amount_paise: 1500000,
                paid_paise: 1500000,
                balance_paise: 0,
                due_date: '2026-12-30',
                status: 'PAID',
                last_reminded_at: null,
                version: 2,
                payments: [],
              },
              payment: {
                id: PAYMENT_ID,
                invoice_id: INVOICE_ID,
                student_id: STUDENT_ID,
                amount_paise: parsed.amount_paise,
                payment_mode: 'UPI',
                receipt_number: 'REC-2026-0001',
                external_reference: 'UTR-778899',
                notes: null,
                recorded_by_name: 'Meera Kulkarni',
                paid_at: '2026-12-30T09:15:00Z',
                created_at: '2026-12-30T09:15:00Z',
              },
            },
            201,
          )
        }

        if (url.endsWith(`/api/v1/school/fee-payments/${PAYMENT_ID}/receipt`)) {
          return jsonResponse({
            id: PAYMENT_ID,
            receipt_number: 'REC-2026-0001',
            school_name: 'Saraswati Vidya Mandir',
            school_code: 'SVM-PUNE',
            invoice_id: INVOICE_ID,
            invoice_title: 'Term 2 Tuition',
            category: 'TUITION',
            student_id: STUDENT_ID,
            student_name: 'Aarav Patil',
            admission_number: 'SVM-8A-01',
            class_name: 'Class 8',
            section_name: 'A',
            amount_paise: 500000,
            invoice_total_paise: 1500000,
            invoice_paid_paise: 1500000,
            balance_paise: 0,
            payment_mode: 'UPI',
            external_reference: 'UTR-778899',
            notes: null,
            recorded_by_name: 'Meera Kulkarni',
            paid_at: '2026-12-30T09:15:00Z',
          })
        }

        if (url.includes('/api/v1/school/fee-structures')) {
          if (method === 'POST' && url.endsWith('/generate-invoices')) {
            return jsonResponse({
              structure_id: STRUCTURE_ID,
              created_count: 28,
              skipped_count: 1,
            })
          }
          if (method === 'POST') {
            return jsonResponse(
              {
                id: STRUCTURE_ID,
                academic_year_id: YEAR_ID,
                academic_year_name: '2026-2027',
                class_id: CLASS_ID,
                class_name: 'Class 8',
                title: 'Lab Fee',
                category: 'LAB',
                amount_paise: 150000,
                due_date: '2027-01-15',
                is_active: true,
                invoice_count: 0,
                created_at: '2026-12-30T08:00:00Z',
              },
              201,
            )
          }
          return jsonResponse({
            items: [
              {
                id: STRUCTURE_ID,
                academic_year_id: YEAR_ID,
                academic_year_name: '2026-2027',
                class_id: CLASS_ID,
                class_name: 'Class 8',
                title: 'Term 2 Tuition',
                category: 'TUITION',
                amount_paise: 1500000,
                due_date: '2026-12-30',
                is_active: true,
                invoice_count: 1,
                created_at: '2026-12-20T08:00:00Z',
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          })
        }

        throw new Error(`Unexpected fetch in test: ${method} ${url}`)
      })

      renderRoute('/fees')

      expect(await screen.findByText('Aarav Patil')).toBeInTheDocument()
      const ledgerTable = screen.getByRole('table', { name: 'School student fee ledger' })
      expect(within(ledgerTable).getByText('30 Dec 2026')).toBeInTheDocument()
      expect(within(ledgerTable).getByText('Due within 7 days')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Remind' }))
      expect(
        await screen.findByText(/Fee reminder logged for Aarav Patil/i),
      ).toBeInTheDocument()

      const recordBtn = await screen.findByRole('button', { name: 'Record Payment' })
      await user.click(recordBtn)
      const dialog = await screen.findByRole('dialog', { name: 'Record Offline Payment' })
      await user.click(within(dialog).getByRole('button', { name: 'Issue Receipt' }))

      const receiptDialog = await screen.findByRole('dialog', { name: /REC-2026-0001/ })
      expect(within(receiptDialog).getByText(/Saraswati Vidya Mandir/)).toBeInTheDocument()
      await user.click(within(receiptDialog).getByRole('button', { name: 'Done' }))

      await user.click(screen.getByRole('tab', { name: 'Fee Structures & Billing' }))
      expect(await screen.findByRole('button', { name: 'Generate Invoices' })).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Generate Invoices' }))
      const genDialog = await screen.findByRole('dialog', { name: 'Generate Student Invoices' })
      await user.click(within(genDialog).getByRole('button', { name: 'Generate Invoices' }))
      expect(await screen.findByText(/Generated 28 invoices/)).toBeInTheDocument()

      const bodyText = document.body.textContent ?? ''
      expect(bodyText).not.toContain('SCHOOL_ADMIN')
      expect(bodyText).not.toContain('/api/')
      expect(bodyText).not.toContain('PR 6D')
    },
  )

  it(
    'triages parent concerns with optimistic version and updates Trust SLA targets',
    async () => {
      const user = userEvent.setup({ delay: null })
      let concernStatus: 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' = 'OPEN'

      vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
        const url = readRequestUrl(input)
        const method = (init?.method ?? 'GET').toUpperCase()

        if (url.endsWith('/api/v1/auth/refresh')) {
          return jsonResponse({
            access_token: 'mock-access-token',
            token_type: 'bearer',
            expires_in: 900,
            user: SCHOOL_ADMIN,
            school: SCHOOL,
          })
        }

        if (url.endsWith('/api/v1/auth/me')) {
          return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
        }

        if (url.includes('/api/v1/school/academic-years')) {
          return jsonResponse({
            items: [
              {
                id: YEAR_ID,
                name: '2026-2027',
                start_date: '2026-04-01',
                end_date: '2027-03-31',
                is_current: true,
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          })
        }

        if (url.includes('/api/v1/school/teachers')) {
          return jsonResponse({
            items: [
              {
                id: TEACHER_ID,
                full_name: 'Rohan Deshmukh',
                email: 'rohan@svm.edu',
                phone: null,
                is_active: true,
                activated_at: '2026-06-01T00:00:00Z',
              },
            ],
            total: 1,
            limit: 100,
            offset: 0,
          })
        }

        if (url.includes(`/api/v1/school/concerns/${CONCERN_ID}`)) {
          if (method === 'PATCH') {
            concernStatus = 'RESOLVED'
          }
          return jsonResponse({
            id: CONCERN_ID,
            ticket_code: 'CON-2026-0001',
            student_id: STUDENT_ID,
            student_name: 'Aarav Patil',
            parent_name: 'Sunita Patil',
            category: 'BUS',
            subject: 'Bus 14 delayed at morning stop',
            status: concernStatus,
            assigned_to_user_id: TEACHER_ID,
            assigned_to_name: 'Rohan Deshmukh',
            sla_due_at: '2026-12-31T10:00:00Z',
            sla_breached: concernStatus === 'OPEN',
            first_responded_at: '2026-12-30T10:00:00Z',
            resolved_at: concernStatus === 'RESOLVED' ? '2026-12-30T11:00:00Z' : null,
            version: concernStatus === 'RESOLVED' ? 2 : 1,
            created_at: '2026-12-30T08:00:00Z',
            updated_at: '2026-12-30T11:00:00Z',
            message_text: 'Bus arrived 20 minutes late at Kothrud stop.',
            attachment_download_path: null,
            resolution_summary:
              concernStatus === 'RESOLVED' ? 'Route timing adjusted by 15 minutes.' : null,
            updates: [],
          })
        }

        if (url.includes('/api/v1/school/concerns')) {
          return jsonResponse({
            open_count: concernStatus === 'OPEN' ? 1 : 0,
            in_progress_count: 0,
            resolved_count: concernStatus === 'RESOLVED' ? 1 : 0,
            overdue_sla_count: concernStatus === 'OPEN' ? 1 : 0,
            items: [
              {
                id: CONCERN_ID,
                ticket_code: 'CON-2026-0001',
                student_id: STUDENT_ID,
                student_name: 'Aarav Patil',
                parent_name: 'Sunita Patil',
                category: 'BUS',
                subject: 'Bus 14 delayed at morning stop',
                status: concernStatus,
                assigned_to_user_id: TEACHER_ID,
                assigned_to_name: 'Rohan Deshmukh',
                sla_due_at: '2026-12-31T10:00:00Z',
                sla_breached: concernStatus === 'OPEN',
                first_responded_at: null,
                resolved_at: null,
                version: concernStatus === 'RESOLVED' ? 2 : 1,
                created_at: '2026-12-30T08:00:00Z',
                updated_at: '2026-12-30T08:00:00Z',
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          })
        }

        if (url.includes('/api/v1/school/trust-slas/scorecard')) {
          return jsonResponse({
            academic_year_id: YEAR_ID,
            academic_year_name: '2026-2027',
            met_count: 1,
            evaluated_count: 2,
            metrics: [
              {
                metric_key: 'doubt_turnaround',
                display_title: 'Student Doubts Answered Within 24h',
                target_label: '24h',
                actual_label: '1/2 answered within 24h (50%)',
                compliance_percent: 50,
                sample_count: 2,
                met: false,
                status_tag: 'DELAYED',
              },
              {
                metric_key: 'attendance_sla',
                display_title: 'Daily Attendance Submitted',
                target_label: '90%',
                actual_label: '9/9 days on time (100%)',
                compliance_percent: 100,
                sample_count: 9,
                met: true,
                status_tag: 'MET',
              },
            ],
          })
        }

        if (url.includes('/api/v1/school/trust-slas')) {
          return jsonResponse({
            academic_year_id: YEAR_ID,
            academic_year_name: '2026-2027',
            items: [
              {
                metric_key: 'attendance_sla',
                display_title: 'Daily Attendance Submitted',
                target_value: '90%',
                is_enabled: true,
                updated_at: '2026-12-30T08:00:00Z',
              },
            ],
          })
        }

        throw new Error(`Unexpected fetch in test: ${method} ${url}`)
      })

      renderRoute('/concerns')

      expect(await screen.findByText('Bus 14 delayed at morning stop')).toBeInTheDocument()
      expect(screen.getByText('1 of 2 met')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Review Ticket' }))
      const modal = await screen.findByRole('dialog', {
        name: /CON-2026-0001/,
      })
      await user.selectOptions(within(modal).getByLabelText('Ticket Status'), 'RESOLVED')
      await user.type(
        within(modal).getByLabelText(/Resolution Summary/i),
        'Route timing adjusted by 15 minutes.',
      )
      await user.click(within(modal).getByRole('button', { name: 'Save Update' }))
      expect(await screen.findByText(/Concern CON-2026-0001 updated/i)).toBeInTheDocument()

      await user.click(screen.getByRole('tab', { name: 'Trust SLA Scorecard' }))
      expect(
        await screen.findByText('Student Doubts Answered Within 24h'),
      ).toBeInTheDocument()
      expect(screen.getByText('Delayed')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Edit SLA Targets' }))
      const slaModal = await screen.findByRole('dialog', {
        name: /Trust SLA Commitments/,
      })
      await user.click(within(slaModal).getByRole('button', { name: 'Save Commitments' }))
      expect(
        await screen.findByText('School Trust SLA commitments updated.'),
      ).toBeInTheDocument()
    },
  )
})
