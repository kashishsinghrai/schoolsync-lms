// Student, Parent, Teacher, and Invitation profiles page matching Stitch Student & Teacher Profiles.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { ApiError } from '../api/client'
import {
  fetchPeopleDirectoryTabCounts,
  fetchSchoolInvites,
  fetchSchoolParents,
  fetchSchoolStudents,
  fetchSchoolTeachers,
} from '../api/schoolDirectoryApi'
import { reissueStudentActivationCode } from '../api/schoolPeopleApi'
import { useAuth } from '../auth/useAuth'
import {
  InvitePersonModal,
  ProvisionStudentModal,
  type InviteDraft,
} from '../components/people/OnboardingCreateModals'
import { OneTimeCodeModal, type OneTimeCodeSlip } from '../components/people/OneTimeCodeModal'
import { PlatinumStudentCard } from '../components/people/PlatinumStudentCard'
import {
  EditContactProfileModal,
  EditStudentProfileModal,
} from '../components/people/ProfileEditModals'
import { StudentParentsConsentModal } from '../components/people/StudentParentsConsentModal'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Icon,
  Modal,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type {
  InviteDirectoryItem,
  InviteRole,
  InviteStatus,
  ParentDirectoryItem,
  StudentDirectoryItem,
  TeacherDirectoryItem,
} from '../types/people'
import {
  formatAssignmentRoleLabel,
  formatCount,
  formatDateTime,
  formatInviteStatusLabel,
  formatRelationshipLabel,
  formatRoleLabel,
  formatSchoolStatusLabel,
} from '../utils/labels'
import { formatOnboardingErrorMessage } from '../utils/onboardingErrors'

type PeopleTab = 'STUDENTS' | 'PARENTS' | 'TEACHERS' | 'INVITES'

const PAGE_LIMIT = 20
const GRADE_OPTIONS = Array.from({ length: 12 }, (_, idx) => idx + 1)

export default function PeopleProfilesPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const statusMeta = formatSchoolStatusLabel(school?.status)

  const [activeTab, setActiveTab] = useState<PeopleTab>('STUDENTS')
  const [counts, setCounts] = useState<{
    students: number
    parents: number
    teachers: number
    invites: number
  } | null>(null)

  const [draftSearch, setDraftSearch] = useState('')
  const [committedSearch, setCommittedSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)

  // Tab-specific filters
  const [studentGradeFilter, setStudentGradeFilter] = useState('')
  const [studentStatusFilter, setStudentStatusFilter] = useState<
    'ALL' | 'ACTIVATED' | 'PENDING' | 'INACTIVE'
  >('ALL')
  const [parentStatusFilter, setParentStatusFilter] = useState<'ALL' | 'ACTIVE' | 'INACTIVE'>('ALL')
  const [parentLinkFilter, setParentLinkFilter] = useState<'ALL' | 'LINKED' | 'UNLINKED'>('ALL')
  const [teacherStatusFilter, setTeacherStatusFilter] = useState<'ALL' | 'ACTIVE' | 'INACTIVE'>(
    'ALL',
  )
  const [inviteStatusFilter, setInviteStatusFilter] = useState<InviteStatus | 'ALL'>('ALL')
  const [inviteRoleFilter, setInviteRoleFilter] = useState<InviteRole | 'ALL'>('ALL')

  // List state
  const [students, setStudents] = useState<StudentDirectoryItem[]>([])
  const [parents, setParents] = useState<ParentDirectoryItem[]>([])
  const [teachers, setTeachers] = useState<TeacherDirectoryItem[]>([])
  const [invites, setInvites] = useState<InviteDirectoryItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(Boolean(isApproved))
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [bannerMessage, setBannerMessage] = useState<string | null>(null)

  // Modal state
  const [provisionOpen, setProvisionOpen] = useState(false)
  const [inviteModalDraft, setInviteModalDraft] = useState<{
    draft: InviteDraft | null
    isResend: boolean
  } | null>(null)
  const [oneTimeSlip, setOneTimeSlip] = useState<OneTimeCodeSlip | null>(null)
  const [editStudentTarget, setEditStudentTarget] = useState<StudentDirectoryItem | null>(null)
  const [passStudentTarget, setPassStudentTarget] = useState<StudentDirectoryItem | null>(null)
  const [editContactTarget, setEditContactTarget] = useState<{
    role: 'TEACHER' | 'PARENT'
    person: TeacherDirectoryItem | ParentDirectoryItem
  } | null>(null)
  const [parentsConsentTarget, setParentsConsentTarget] =
    useState<StudentDirectoryItem | null>(null)
  const [confirmReissueInvite, setConfirmReissueInvite] =
    useState<InviteDirectoryItem | null>(null)
  const [reissuingFromInvite, setReissuingFromInvite] = useState(false)

  const searchInputId = useId()
  const filterOneId = useId()
  const filterTwoId = useId()

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchPeopleDirectoryTabCounts(controller.signal)
      .then((res) => {
        if (active) {
          setCounts(res)
        }
      })
      .catch(() => {
        // Primary tab list surfaces any fetch error directly.
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [isApproved, reloadTick])

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()

    async function loadTab() {
      if (activeTab === 'STUDENTS') {
        const res = await fetchSchoolStudents({
          q: committedSearch || null,
          gradeLevel: studentGradeFilter ? Number(studentGradeFilter) : null,
          activated:
            studentStatusFilter === 'ACTIVATED'
              ? true
              : studentStatusFilter === 'PENDING'
                ? false
                : null,
          isActive: studentStatusFilter === 'INACTIVE' ? false : null,
          limit: PAGE_LIMIT,
          offset,
          signal: controller.signal,
        })
        if (active) {
          setStudents(res.items)
          setTotal(res.total)
        }
      } else if (activeTab === 'PARENTS') {
        const res = await fetchSchoolParents({
          q: committedSearch || null,
          isActive:
            parentStatusFilter === 'ACTIVE'
              ? true
              : parentStatusFilter === 'INACTIVE'
                ? false
                : null,
          hasLinkedStudents:
            parentLinkFilter === 'LINKED'
              ? true
              : parentLinkFilter === 'UNLINKED'
                ? false
                : null,
          limit: PAGE_LIMIT,
          offset,
          signal: controller.signal,
        })
        if (active) {
          setParents(res.items)
          setTotal(res.total)
        }
      } else if (activeTab === 'TEACHERS') {
        const res = await fetchSchoolTeachers({
          q: committedSearch || null,
          isActive:
            teacherStatusFilter === 'ACTIVE'
              ? true
              : teacherStatusFilter === 'INACTIVE'
                ? false
                : null,
          limit: PAGE_LIMIT,
          offset,
          signal: controller.signal,
        })
        if (active) {
          setTeachers(res.items)
          setTotal(res.total)
        }
      } else {
        const res = await fetchSchoolInvites({
          q: committedSearch || null,
          status: inviteStatusFilter === 'ALL' ? null : inviteStatusFilter,
          role: inviteRoleFilter === 'ALL' ? null : inviteRoleFilter,
          limit: PAGE_LIMIT,
          offset,
          signal: controller.signal,
        })
        if (active) {
          setInvites(res.items)
          setTotal(res.total)
        }
      }
    }

    loadTab()
      .then(() => {
        if (!active) {
          return
        }
        setErrorMessage(null)
        setRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setErrorMessage(formatOnboardingErrorMessage(err, 'Could not load directory records.'))
        if (err instanceof ApiError) {
          setRequestId(err.requestId)
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [
    isApproved,
    activeTab,
    committedSearch,
    offset,
    reloadTick,
    studentGradeFilter,
    studentStatusFilter,
    parentStatusFilter,
    parentLinkFilter,
    teacherStatusFilter,
    inviteStatusFilter,
    inviteRoleFilter,
  ])

  function reloadDirectory() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleTabChange(nextTab: PeopleTab) {
    if (nextTab === activeTab) {
      return
    }
    setActiveTab(nextTab)
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCommittedSearch(draftSearch.trim())
    setOffset(0)
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
  }

  function handleClearSearch() {
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
  }

  function handlePageChange(nextOffset: number) {
    setOffset(nextOffset)
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
  }

  async function handleConfirmReissueFromInvite() {
    if (!confirmReissueInvite?.target_user_id || reissuingFromInvite) {
      return
    }
    setReissuingFromInvite(true)
    try {
      const res = await reissueStudentActivationCode(confirmReissueInvite.target_user_id)
      const recipientLabel =
        confirmReissueInvite.target_student_name ||
        confirmReissueInvite.email ||
        'Student Account'
      setConfirmReissueInvite(null)
      setOneTimeSlip({
        kind: 'activation',
        studentName: recipientLabel,
        admissionNumber:
          confirmReissueInvite.target_admission_number || 'See student directory',
        code: res.activation_code,
        expiresAt: res.activation_expires_at,
        revokedPreviousCount: res.revoked_previous_codes,
      })
      reloadDirectory()
    } catch (err) {
      setErrorMessage(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
      setConfirmReissueInvite(null)
    } finally {
      setReissuingFromInvite(false)
    }
  }

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${statusMeta.label.toLowerCase()}. Student provisioning, invitations, parent links, and consent management become available once approved.`}
      />
    )
  }

  const studentColumns: readonly TableColumn<StudentDirectoryItem>[] = [
    {
      key: 'student',
      header: 'Student & ID',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.full_name}</span>
          <span className="vs-cell-sub tabular-nums">
            Adm {row.admission_number} · Card {row.student_card_code}
          </span>
        </div>
      ),
    },
    {
      key: 'placement',
      header: 'Class Placement',
      render: (row) =>
        row.current_enrolment ? (
          <div className="vs-cell-stack">
            <span>
              {row.current_enrolment.class_name} — {row.current_enrolment.section_name}
            </span>
            <span className="vs-cell-sub tabular-nums">
              {row.current_enrolment.roll_number !== null
                ? `Roll ${row.current_enrolment.roll_number} · `
                : ''}
              {row.current_enrolment.academic_year_name}
            </span>
          </div>
        ) : (
          <div className="vs-cell-stack">
            <span>{row.grade_level !== null ? `Grade ${row.grade_level}` : 'Grade not set'}</span>
            <span className="vs-cell-sub">Not placed in a section</span>
          </div>
        ),
    },
    {
      key: 'account',
      header: 'Account Status',
      noWrap: true,
      render: (row) => (
        <div className="vs-tag-list">
          <Badge variant={row.activated ? 'success' : 'warning'}>
            {row.activated ? 'Activated' : 'Pending activation'}
          </Badge>
          {!row.is_active ? <Badge variant="error">Disabled</Badge> : null}
        </div>
      ),
    },
    {
      key: 'parents',
      header: 'Parents',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.active_parent_count > 0
            ? formatCount(row.active_parent_count, 'parent')
            : 'None linked'}
        </span>
      ),
    },
    {
      key: 'consent',
      header: 'Consent',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          <Badge
            variant={
              row.data_processing_revoked
                ? 'error'
                : row.data_processing_granted
                  ? 'success'
                  : 'warning'
            }
          >
            {row.data_processing_revoked
              ? 'Withdrawn'
              : row.data_processing_granted
                ? 'Granted'
                : 'Pending'}
          </Badge>
          <span className="vs-cell-sub">
            {row.attendance_card_revoked
              ? 'Card scan withdrawn'
              : row.attendance_card_granted
                ? 'Card scan ready'
                : 'Card scan blocked'}
          </span>
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <div className="vs-row-actions">
          <Button variant="outlinePrimary" onClick={() => setParentsConsentTarget(row)}>
            Parents &amp; Consent
          </Button>
          <Button variant="secondary" onClick={() => setPassStudentTarget(row)}>
            Pass
          </Button>
          <Button variant="secondary" onClick={() => setEditStudentTarget(row)}>
            Edit
          </Button>
        </div>
      ),
    },
  ]

  const parentColumns: readonly TableColumn<ParentDirectoryItem>[] = [
    {
      key: 'parent',
      header: 'Parent Name & Contact',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.full_name}</span>
          <span className="vs-cell-sub">
            {[row.email, row.phone].filter(Boolean).join(' · ') || 'No contact on file'}
          </span>
        </div>
      ),
    },
    {
      key: 'children',
      header: 'Linked Children',
      render: (row) =>
        row.linked_children.length === 0 ? (
          <span className="vs-cell-sub">No linked children</span>
        ) : (
          <div className="vs-cell-stack">
            {row.linked_children.map((child) => (
              <span key={child.link_id} className="vs-cell-sub">
                <strong>{child.full_name}</strong> ({child.admission_number} ·{' '}
                {formatRelationshipLabel(child.relationship_type)})
              </span>
            ))}
          </div>
        ),
    },
    {
      key: 'status',
      header: 'Account Status',
      noWrap: true,
      render: (row) => (
        <div className="vs-tag-list">
          <Badge variant={row.activated ? 'success' : 'warning'}>
            {row.activated ? 'Activated' : 'Pending'}
          </Badge>
          {!row.is_active ? <Badge variant="error">Disabled</Badge> : null}
        </div>
      ),
    },
    {
      key: 'last_login',
      header: 'Last Signed In',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.last_login_at ? formatDateTime(row.last_login_at) : 'Never'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Action',
      noWrap: true,
      render: (row) => (
        <Button
          variant="outlinePrimary"
          onClick={() => setEditContactTarget({ role: 'PARENT', person: row })}
        >
          Edit Profile
        </Button>
      ),
    },
  ]

  const teacherColumns: readonly TableColumn<TeacherDirectoryItem>[] = [
    {
      key: 'teacher',
      header: 'Teacher Name & Contact',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.full_name}</span>
          <span className="vs-cell-sub">
            {[row.email, row.phone].filter(Boolean).join(' · ') || 'No contact on file'}
          </span>
        </div>
      ),
    },
    {
      key: 'sections',
      header: 'Assigned Sections',
      render: (row) =>
        row.assigned_sections.length === 0 ? (
          <span className="vs-cell-sub">Unassigned</span>
        ) : (
          <div className="vs-cell-stack">
            {row.assigned_sections.map((sec) => (
              <span key={sec.assignment_id} className="vs-cell-sub">
                <strong>
                  {sec.class_name} — {sec.section_name}
                </strong>{' '}
                · {formatAssignmentRoleLabel(sec.assignment_role)}
              </span>
            ))}
          </div>
        ),
    },
    {
      key: 'status',
      header: 'Account Status',
      noWrap: true,
      render: (row) => (
        <div className="vs-tag-list">
          <Badge variant={row.activated ? 'success' : 'warning'}>
            {row.activated ? 'Activated' : 'Pending'}
          </Badge>
          {!row.is_active ? <Badge variant="error">Disabled</Badge> : null}
        </div>
      ),
    },
    {
      key: 'last_login',
      header: 'Last Signed In',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.last_login_at ? formatDateTime(row.last_login_at) : 'Never'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Action',
      noWrap: true,
      render: (row) => (
        <Button
          variant="outlinePrimary"
          onClick={() => setEditContactTarget({ role: 'TEACHER', person: row })}
        >
          Edit Profile
        </Button>
      ),
    },
  ]

  const inviteColumns: readonly TableColumn<InviteDirectoryItem>[] = [
    {
      key: 'contact',
      header: 'Invitee',
      render: (row) =>
        row.role === 'STUDENT' ? (
          <div className="vs-cell-stack">
            <span className="vs-cell-primary">
              {row.target_student_name ?? row.email ?? 'Student Account'}
            </span>
            <span className="vs-cell-sub tabular-nums">
              {row.target_admission_number
                ? `Adm ${row.target_admission_number}`
                : 'Admission number unavailable'}
              {' · '}
              {row.email ? row.email : 'Contact-less student'}
              {row.phone ? ` · ${row.phone}` : ''}
            </span>
          </div>
        ) : (
          <div className="vs-cell-stack">
            <span className="vs-cell-primary">{row.email || 'Pending invitation'}</span>
            <span className="vs-cell-sub">{row.phone ?? 'No phone listed'}</span>
          </div>
        ),
    },
    {
      key: 'role',
      header: 'Role',
      noWrap: true,
      render: (row) => <span>{formatRoleLabel(row.role)}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatInviteStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'invited_by',
      header: 'Sent By',
      render: (row) => <span>{row.invited_by_name ?? 'School Admin'}</span>,
    },
    {
      key: 'expires',
      header: 'Expires',
      noWrap: true,
      render: (row) => <span className="tabular-nums">{formatDateTime(row.expires_at)}</span>,
    },
    {
      key: 'actions',
      header: 'Action',
      noWrap: true,
      render: (row) => {
        const canReissueOrResend = row.status === 'PENDING' || row.status === 'EXPIRED'
        if (!canReissueOrResend) {
          return <span className="vs-cell-sub">—</span>
        }
        if (row.role === 'STUDENT' && row.target_user_id) {
          return (
            <Button variant="outlinePrimary" onClick={() => setConfirmReissueInvite(row)}>
              Reissue Code
            </Button>
          )
        }
        return (
          <Button
            variant="outlinePrimary"
            onClick={() =>
              setInviteModalDraft({
                isResend: true,
                draft: {
                  role: row.role,
                  email: row.email ?? '',
                  phone: row.phone ?? '',
                },
              })
            }
          >
            Resend
          </Button>
        )
      },
    },
  ]

  const activeRowsCount =
    activeTab === 'STUDENTS'
      ? students.length
      : activeTab === 'PARENTS'
        ? parents.length
        : activeTab === 'TEACHERS'
          ? teachers.length
          : invites.length
  const rangeStart = total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + activeRowsCount, total)
  const hasPrevious = offset > 0
  const hasNext = offset + PAGE_LIMIT < total

  const searchPlaceholder =
    activeTab === 'STUDENTS'
      ? 'Search name, admission, or card...'
      : activeTab === 'INVITES'
        ? 'Search student, admission, email, or phone'
        : 'Search name, email, or phone...'

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Updated" message={bannerMessage} />
      ) : null}

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load directory"
          message={errorMessage}
          requestId={requestId}
          onRetry={reloadDirectory}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Student & Teacher Profiles"
          subtitle="Manage student onboarding, parent links, parental consents, teachers, and invitations."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                onClick={() =>
                  setInviteModalDraft({
                    draft: null,
                    isResend: false,
                  })
                }
              >
                <Icon name="mail" size={16} />
                <span>Invite Person</span>
              </Button>
              <Button variant="primary" onClick={() => setProvisionOpen(true)}>
                <Icon name="plus" size={16} />
                <span>Add Student</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-bar">
              <div className="vs-filter-pills" role="tablist" aria-label="People directories">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'STUDENTS'}
                  className={`vs-tab-btn tabular-nums${
                    activeTab === 'STUDENTS' ? ' vs-tab-btn--active' : ''
                  }`}
                  onClick={() => handleTabChange('STUDENTS')}
                >
                  Students{counts ? ` (${counts.students})` : ''}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'PARENTS'}
                  className={`vs-tab-btn tabular-nums${
                    activeTab === 'PARENTS' ? ' vs-tab-btn--active' : ''
                  }`}
                  onClick={() => handleTabChange('PARENTS')}
                >
                  Parents{counts ? ` (${counts.parents})` : ''}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'TEACHERS'}
                  className={`vs-tab-btn tabular-nums${
                    activeTab === 'TEACHERS' ? ' vs-tab-btn--active' : ''
                  }`}
                  onClick={() => handleTabChange('TEACHERS')}
                >
                  Teachers{counts ? ` (${counts.teachers})` : ''}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'INVITES'}
                  className={`vs-tab-btn tabular-nums${
                    activeTab === 'INVITES' ? ' vs-tab-btn--active' : ''
                  }`}
                  onClick={() => handleTabChange('INVITES')}
                >
                  Invitations{counts ? ` (${counts.invites})` : ''}
                </button>
              </div>

              <Button
                variant="secondary"
                isLoading={loading}
                loadingLabel="Refreshing..."
                onClick={reloadDirectory}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
            </div>

            <div className="vs-filter-bar">
              <form className="vs-search-form" onSubmit={handleSearchSubmit}>
                <div className="vs-search-input-wrap">
                  <Icon name="search" size={16} className="vs-search-icon" />
                  <input
                    id={searchInputId}
                    type="search"
                    aria-label="Search directory"
                    className="vs-search-input"
                    placeholder={searchPlaceholder}
                    value={draftSearch}
                    onChange={(e) => setDraftSearch(e.target.value)}
                  />
                </div>
                <Button type="submit" variant="secondary">
                  Search
                </Button>
                {committedSearch ? (
                  <Button type="button" variant="ghost" onClick={handleClearSearch}>
                    Clear Search
                  </Button>
                ) : null}
              </form>

              <div className="vs-inline-field">
                {activeTab === 'STUDENTS' ? (
                  <>
                    <select
                      id={filterOneId}
                      aria-label="Filter students by grade"
                      className="vs-select"
                      value={studentGradeFilter}
                      onChange={(e) => {
                        setStudentGradeFilter(e.target.value)
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="">All Grades</option>
                      {GRADE_OPTIONS.map((grade) => (
                        <option key={grade} value={String(grade)}>
                          Grade {grade}
                        </option>
                      ))}
                    </select>

                    <select
                      id={filterTwoId}
                      aria-label="Filter students by account status"
                      className="vs-select"
                      value={studentStatusFilter}
                      onChange={(e) => {
                        setStudentStatusFilter(
                          e.target.value as 'ALL' | 'ACTIVATED' | 'PENDING' | 'INACTIVE',
                        )
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="ALL">All Accounts</option>
                      <option value="ACTIVATED">Activated</option>
                      <option value="PENDING">Pending activation</option>
                      <option value="INACTIVE">Disabled</option>
                    </select>
                  </>
                ) : null}

                {activeTab === 'PARENTS' ? (
                  <>
                    <select
                      id={filterOneId}
                      aria-label="Filter parents by account status"
                      className="vs-select"
                      value={parentStatusFilter}
                      onChange={(e) => {
                        setParentStatusFilter(e.target.value as 'ALL' | 'ACTIVE' | 'INACTIVE')
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="ALL">All Accounts</option>
                      <option value="ACTIVE">Active only</option>
                      <option value="INACTIVE">Disabled only</option>
                    </select>

                    <select
                      id={filterTwoId}
                      aria-label="Filter parents by linked students"
                      className="vs-select"
                      value={parentLinkFilter}
                      onChange={(e) => {
                        setParentLinkFilter(e.target.value as 'ALL' | 'LINKED' | 'UNLINKED')
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="ALL">All Links</option>
                      <option value="LINKED">Linked to child</option>
                      <option value="UNLINKED">No linked child</option>
                    </select>
                  </>
                ) : null}

                {activeTab === 'TEACHERS' ? (
                  <select
                    id={filterOneId}
                    aria-label="Filter teachers by account status"
                    className="vs-select"
                    value={teacherStatusFilter}
                    onChange={(e) => {
                      setTeacherStatusFilter(e.target.value as 'ALL' | 'ACTIVE' | 'INACTIVE')
                      setOffset(0)
                      setLoading(true)
                    }}
                  >
                    <option value="ALL">All Teachers</option>
                    <option value="ACTIVE">Active only</option>
                    <option value="INACTIVE">Disabled only</option>
                  </select>
                ) : null}

                {activeTab === 'INVITES' ? (
                  <>
                    <select
                      id={filterOneId}
                      aria-label="Filter invitations by status"
                      className="vs-select"
                      value={inviteStatusFilter}
                      onChange={(e) => {
                        setInviteStatusFilter(e.target.value as InviteStatus | 'ALL')
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="ALL">All Statuses</option>
                      <option value="PENDING">Pending</option>
                      <option value="ACCEPTED">Accepted</option>
                      <option value="EXPIRED">Expired</option>
                      <option value="REVOKED">Cancelled</option>
                    </select>

                    <select
                      id={filterTwoId}
                      aria-label="Filter invitations by role"
                      className="vs-select"
                      value={inviteRoleFilter}
                      onChange={(e) => {
                        setInviteRoleFilter(e.target.value as InviteRole | 'ALL')
                        setOffset(0)
                        setLoading(true)
                      }}
                    >
                      <option value="ALL">All Roles</option>
                      <option value="TEACHER">Teacher</option>
                      <option value="PARENT">Parent</option>
                      <option value="STUDENT">Student</option>
                      <option value="SCHOOL_ADMIN">School Admin</option>
                    </select>
                  </>
                ) : null}
              </div>
            </div>

            {loading ? (
              <Skeleton lines={5} label="Loading directory entries" />
            ) : errorMessage && activeRowsCount === 0 ? null : activeRowsCount === 0 ? (
              <EmptyState
                icon="users"
                title="No matching records found"
                description={
                  activeTab === 'STUDENTS'
                    ? 'Add a student profile or adjust your search and grade filters.'
                    : activeTab === 'INVITES'
                      ? 'Send an onboarding invitation or adjust your status filter.'
                      : 'Invite faculty or parents to build your school directory.'
                }
                action={
                  activeTab === 'STUDENTS' ? (
                    <Button variant="primary" onClick={() => setProvisionOpen(true)}>
                      Add Student
                    </Button>
                  ) : (
                    <Button
                      variant="primary"
                      onClick={() => setInviteModalDraft({ draft: null, isResend: false })}
                    >
                      Invite Person
                    </Button>
                  )
                }
              />
            ) : (
              <>
                {activeTab === 'STUDENTS' ? (
                  <Table
                    caption="School student directory"
                    columns={studentColumns}
                    rows={students}
                    getRowKey={(row) => row.id}
                  />
                ) : activeTab === 'PARENTS' ? (
                  <Table
                    caption="School parent directory"
                    columns={parentColumns}
                    rows={parents}
                    getRowKey={(row) => row.id}
                  />
                ) : activeTab === 'TEACHERS' ? (
                  <Table
                    caption="School teacher directory"
                    columns={teacherColumns}
                    rows={teachers}
                    getRowKey={(row) => row.id}
                  />
                ) : (
                  <Table
                    caption="School onboarding invitations"
                    columns={inviteColumns}
                    rows={invites}
                    getRowKey={(row) => row.id}
                  />
                )}

                <div className="vs-pagination">
                  <span className="vs-muted tabular-nums">
                    Showing {rangeStart}–{rangeEnd} of {total}
                  </span>
                  <div className="vs-row-actions">
                    <Button
                      variant="secondary"
                      disabled={!hasPrevious}
                      onClick={() => handlePageChange(Math.max(0, offset - PAGE_LIMIT))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={!hasNext}
                      onClick={() => handlePageChange(offset + PAGE_LIMIT)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </>
            )}
          </div>
        </CardBody>
      </Card>

      {provisionOpen ? (
        <ProvisionStudentModal
          onClose={() => setProvisionOpen(false)}
          onProvisioned={(created) => {
            setProvisionOpen(false)
            setBannerMessage(
              `${created.full_name} added with card ${created.student_card_code}.`,
            )
            setOneTimeSlip({
              kind: 'activation',
              studentName: created.full_name,
              admissionNumber: created.admission_number,
              cardCode: created.student_card_code,
              code: created.activation_code,
              expiresAt: created.activation_expires_at,
            })
            reloadDirectory()
          }}
        />
      ) : null}

      {inviteModalDraft ? (
        <InvitePersonModal
          initialDraft={inviteModalDraft.draft}
          isResend={inviteModalDraft.isResend}
          onClose={() => setInviteModalDraft(null)}
          onInvited={(created, recipientEmail, roleLabel) => {
            const dispatchedNote = created.email_dispatched
              ? `Email sent to ${recipientEmail}.`
              : `Invitation saved for ${recipientEmail}; email delivery could not be confirmed.`
            setInviteModalDraft(null)
            setBannerMessage(`${roleLabel} invitation created. ${dispatchedNote}`)
            reloadDirectory()
          }}
        />
      ) : null}

      {editStudentTarget ? (
        <EditStudentProfileModal
          student={editStudentTarget}
          onClose={() => setEditStudentTarget(null)}
          onUpdated={(updated) => {
            setEditStudentTarget(null)
            setBannerMessage(`Updated student profile for ${updated.full_name}.`)
            reloadDirectory()
          }}
          onOneTimeCodeIssued={(slip) => {
            setEditStudentTarget(null)
            setOneTimeSlip(slip)
            reloadDirectory()
          }}
        />
      ) : null}

      {editContactTarget ? (
        <EditContactProfileModal
          role={editContactTarget.role}
          person={editContactTarget.person}
          onClose={() => setEditContactTarget(null)}
          onUpdated={(updated) => {
            setEditContactTarget(null)
            setBannerMessage(`Updated profile for ${updated.full_name}.`)
            reloadDirectory()
          }}
        />
      ) : null}

      {parentsConsentTarget ? (
        <StudentParentsConsentModal
          student={parentsConsentTarget}
          onClose={() => setParentsConsentTarget(null)}
          onChanged={(notice) => {
            setBannerMessage(notice)
            reloadDirectory()
          }}
        />
      ) : null}

      {confirmReissueInvite ? (
        <Modal
          isOpen
          title="Reissue student activation code?"
          onClose={() => {
            if (!reissuingFromInvite) {
              setConfirmReissueInvite(null)
            }
          }}
          footer={
            <>
              <Button
                variant="secondary"
                disabled={reissuingFromInvite}
                onClick={() => setConfirmReissueInvite(null)}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                isLoading={reissuingFromInvite}
                loadingLabel="Reissuing..."
                onClick={() => void handleConfirmReissueFromInvite()}
              >
                Confirm Reissue Code
              </Button>
            </>
          }
        >
          <p className="vs-muted">
            Reissuing generates a fresh one-time activation code and immediately cancels earlier
            unused codes for{' '}
            {confirmReissueInvite.target_student_name ||
              confirmReissueInvite.email ||
              'this student'}
            {confirmReissueInvite.target_admission_number
              ? ` (Adm ${confirmReissueInvite.target_admission_number})`
              : ''}
            .
          </p>
        </Modal>
      ) : null}

      {passStudentTarget ? (
        <Modal
          isOpen
          title={`Student Identity Pass: ${passStudentTarget.full_name}`}
          onClose={() => setPassStudentTarget(null)}
          footer={
            <Button variant="primary" onClick={() => setPassStudentTarget(null)}>
              Close
            </Button>
          }
        >
          <PlatinumStudentCard
            student={passStudentTarget}
            schoolName={school?.name || 'VidyaSetu School'}
            schoolCode={school?.code}
          />
        </Modal>
      ) : null}

      <OneTimeCodeModal slip={oneTimeSlip} onClose={() => setOneTimeSlip(null)} />
    </div>
  )
}
