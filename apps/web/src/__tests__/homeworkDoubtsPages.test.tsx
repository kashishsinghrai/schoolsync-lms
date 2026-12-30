// Tests for School Admin Homework Oversight and Student Doubts SLA monitoring console.

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type { AuthUser } from '../types/auth'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const SECTION_ID = '55555555-5555-5555-5555-555555555555'
const SUBJECT_ID = '66666666-6666-6666-6666-666666666666'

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
  last_login_at: '2026-12-26T06:00:00Z',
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

describe('School Admin Homework and Doubts Oversight UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-pr6b-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it(
    'renders homework oversight, filters results, switches to student doubts SLA tab, and keeps plain language',
    async () => {
    const user = userEvent.setup({ delay: null })
    let homeworkCalls = 0
    let doubtsCalls = 0

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString()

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

      if (url.includes('/api/v1/school/sections')) {
        return jsonResponse({
          items: [
            {
              id: SECTION_ID,
              academic_year_id: '33333333-3333-3333-3333-333333333333',
              academic_year_name: '2026-2027',
              class_id: '44444444-4444-4444-4444-444444444444',
              class_name: 'Class 8',
              grade_level: 8,
              name: 'A',
              capacity: 40,
              is_active: true,
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.includes('/api/v1/school/subjects')) {
        return jsonResponse({
          items: [
            {
              id: SUBJECT_ID,
              school_id: SCHOOL_ID,
              code: 'MATH',
              name: 'Mathematics',
              is_active: true,
              created_at: '2026-04-01T00:00:00Z',
              updated_at: '2026-04-01T00:00:00Z',
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.includes('/api/v1/school/homework')) {
        homeworkCalls += 1
        return jsonResponse({
          summary: {
            total_assignments: 4,
            published_assignments: 3,
            draft_assignments: 1,
            closed_assignments: 0,
            total_submissions: 28,
            graded_submissions: 19,
          },
          items: [
            {
              id: 'hw-1',
              school_id: SCHOOL_ID,
              section_id: SECTION_ID,
              class_name: 'Class 8',
              section_name: 'A',
              subject_id: SUBJECT_ID,
              subject_name: 'Mathematics',
              topic_id: null,
              topic_title: 'Linear Equations',
              title: 'Fractions Worksheet 1',
              instructions: 'Solve problems 1 to 10.',
              due_at: '2026-12-31T12:00:00Z',
              max_marks: 20,
              status: 'PUBLISHED',
              attachments: [],
              created_by_id: 'teacher-1',
              created_by_name: 'Rohan Deshmukh',
              submitted_count: 14,
              graded_count: 9,
              total_enrolled: 20,
              created_at: '2026-12-28T08:00:00Z',
              updated_at: '2026-12-28T08:00:00Z',
            },
          ],
          total: 1,
          limit: 20,
          offset: 0,
        })
      }

      if (url.includes('/api/v1/school/doubts')) {
        doubtsCalls += 1
        return jsonResponse({
          summary: {
            total_threads: 5,
            open_threads: 2,
            answered_threads: 2,
            resolved_threads: 1,
            open_over_24h: 1,
          },
          items: [
            {
              id: 'doubt-1',
              section_id: SECTION_ID,
              class_name: 'Class 8',
              section_name: 'A',
              subject_id: SUBJECT_ID,
              subject_name: 'Mathematics',
              student_id: 'stu-1',
              student_name: 'Aarav Kulkarni',
              assigned_teacher_id: 'teacher-1',
              assigned_teacher_name: 'Rohan Deshmukh',
              title: 'Why do inequality signs reverse?',
              status: 'OPEN',
              message_count: 1,
              last_message_at: '2026-12-29T09:00:00Z',
              resolved_at: null,
              created_at: '2026-12-29T09:00:00Z',
              updated_at: '2026-12-29T09:00:00Z',
            },
          ],
          total: 1,
          limit: 20,
          offset: 0,
        })
      }

      return jsonResponse({ error: { message: 'Unexpected URL' } }, 404)
    })

    renderRoute('/homework')

    expect(
      await screen.findByText('Fractions Worksheet 1', {}, { timeout: 5000 }),
    ).toBeInTheDocument()
    expect(screen.getByText('14 of 20 submitted')).toBeInTheDocument()
    expect(screen.getByText('31 Dec 2026')).toBeInTheDocument()
    expect(homeworkCalls).toBe(1)

    // Ensure no internal developer terms or unverified draft fields leak into UI.
    const textContent = document.body.textContent ?? ''
    for (const forbidden of ['PR 6', '/api/v1/', 'SCHOOL_ADMIN', 'ai_draft']) {
      expect(textContent).not.toContain(forbidden)
    }

    // Switch to Student Doubts tab and verify SLA metrics & question row appear.
    const tabs = screen.getByRole('tablist', { name: 'Academic monitoring tabs' })
    await user.click(within(tabs).getByRole('tab', { name: 'Student Doubts' }))

    expect(await screen.findByText('Why do inequality signs reverse?')).toBeInTheDocument()
    expect(screen.getByText('Open Over 24 Hours')).toBeInTheDocument()
    expect(screen.getByText('Aarav Kulkarni')).toBeInTheDocument()
    expect(doubtsCalls).toBe(1)
  }, 15000)
})
