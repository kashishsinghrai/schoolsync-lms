// School Admin Academic Years and School Timezone configuration screen.

import { useEffect, useId, useState, type FormEvent } from 'react'
import {
  fetchAcademicYears,
  fetchSchoolTimezone,
  updateSchoolTimezone,
} from '../api/academicApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import {
  ConfirmCurrentYearModal,
  CreateAcademicYearModal,
} from '../components/academic/AcademicYearModals'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Icon,
  Input,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { AcademicYear } from '../types/academic'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import { formatCalendarDate, formatCount, formatSchoolStatusLabel } from '../utils/labels'

const COMMON_TIMEZONES: readonly { value: string; label: string }[] = [
  { value: 'Asia/Kolkata', label: 'India Standard Time (Asia/Kolkata)' },
  { value: 'Asia/Dubai', label: 'Gulf Standard Time (Asia/Dubai)' },
  { value: 'Asia/Singapore', label: 'Singapore Time (Asia/Singapore)' },
  { value: 'Europe/London', label: 'United Kingdom (Europe/London)' },
  { value: 'UTC', label: 'Coordinated Universal Time (UTC)' },
  { value: 'America/New_York', label: 'US Eastern Time (America/New_York)' },
]

export default function AcademicYearsPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const [reloadTick, setReloadTick] = useState(0)
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [years, setYears] = useState<AcademicYear[]>([])
  const [yearsTotal, setYearsTotal] = useState(0)
  const [savedTimezone, setSavedTimezone] = useState('Asia/Kolkata')
  const [draftTimezoneChoice, setDraftTimezoneChoice] = useState('Asia/Kolkata')
  const [customTimezone, setCustomTimezone] = useState('')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadRequestId, setLoadRequestId] = useState<string | null>(null)

  const [savingTimezone, setSavingTimezone] = useState(false)
  const [tzSuccess, setTzSuccess] = useState<string | null>(null)
  const [tzError, setTzError] = useState<string | null>(null)
  const [tzRequestId, setTzRequestId] = useState<string | null>(null)

  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [confirmCurrentTarget, setConfirmCurrentTarget] = useState<AcademicYear | null>(null)

  const tzSelectId = useId()
  const fetchKey = isApproved ? `${school?.id ?? ''}:${reloadTick}` : null
  const loading = Boolean(fetchKey) && loadedKey !== fetchKey

  useEffect(() => {
    if (!fetchKey) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchSchoolTimezone(controller.signal),
      fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal }),
    ])
      .then(([tzRes, yearsRes]) => {
        if (!active) {
          return
        }
        setSavedTimezone(tzRes.timezone)
        if (COMMON_TIMEZONES.some((opt) => opt.value === tzRes.timezone)) {
          setDraftTimezoneChoice(tzRes.timezone)
          setCustomTimezone('')
        } else {
          setDraftTimezoneChoice('__CUSTOM__')
          setCustomTimezone(tzRes.timezone)
        }
        setYears(yearsRes.items)
        setYearsTotal(yearsRes.total)
        setLoadError(null)
        setLoadRequestId(null)
        setLoadedKey(fetchKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setLoadError(
          formatAcademicErrorMessage(err, 'Could not load school timezone and academic years.'),
        )
        if (err instanceof ApiError) {
          setLoadRequestId(err.requestId)
        }
        setLoadedKey(fetchKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [fetchKey])

  function triggerReload() {
    setLoadError(null)
    setLoadRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  async function handleSaveTimezone(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (savingTimezone) {
      return
    }
    setTzSuccess(null)
    setTzError(null)
    setTzRequestId(null)

    const targetTz =
      draftTimezoneChoice === '__CUSTOM__' ? customTimezone.trim() : draftTimezoneChoice
    if (targetTz.length < 2) {
      setTzError('Enter a valid timezone name such as Asia/Kolkata.')
      return
    }

    setSavingTimezone(true)
    try {
      const updated = await updateSchoolTimezone({ timezone: targetTz })
      setSavedTimezone(updated.timezone)
      setTzSuccess(`School timezone saved as ${updated.timezone}.`)
    } catch (err) {
      setTzError(formatAcademicErrorMessage(err, 'Could not update school timezone.'))
      if (err instanceof ApiError) {
        setTzRequestId(err.requestId)
      }
    } finally {
      setSavingTimezone(false)
    }
  }

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school registration is currently ${schoolStatusMeta.label.toLowerCase()}. Academic year and timezone settings unlock after approval.`}
      />
    )
  }

  const columns: readonly TableColumn<AcademicYear>[] = [
    {
      key: 'name',
      header: 'Academic Year',
      render: (row) => <span className="vs-cell-primary">{row.name}</span>,
    },
    {
      key: 'dates',
      header: 'Session Dates',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums vs-nowrap">
          {formatCalendarDate(row.start_date)} – {formatCalendarDate(row.end_date)}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) =>
        row.is_current ? (
          <Badge variant="success">Current Year</Badge>
        ) : (
          <Badge variant="neutral">Inactive</Badge>
        ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        row.is_current ? (
          <span className="vs-cell-sub">Active default</span>
        ) : (
          <Button
            variant="outlinePrimary"
            onClick={() => setConfirmCurrentTarget(row)}
          >
            Set as Current
          </Button>
        ),
    },
  ]

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Academic years updated" message={bannerMessage} />
      ) : null}

      {loadError ? (
        <Alert
          variant="error"
          title="Could not load academic setup"
          message={loadError}
          requestId={loadRequestId}
          onRetry={triggerReload}
        />
      ) : null}

      <Card>
        <CardHeader
          title="School Timezone"
          subtitle="Attendance dates and teacher edit windows follow this local timezone. Already closed dates never reopen when changed."
          actions={<Badge variant="accent">{savedTimezone}</Badge>}
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={2} label="Loading timezone settings" />
          ) : (
            <form className="vs-stack" onSubmit={(e) => void handleSaveTimezone(e)} noValidate>
              {tzSuccess ? (
                <Alert variant="success" title="Timezone saved" message={tzSuccess} />
              ) : null}
              {tzError ? (
                <Alert
                  variant="error"
                  title="Could not update timezone"
                  message={tzError}
                  requestId={tzRequestId}
                />
              ) : null}

              <div className="vs-tz-form">
                <div className="vs-field">
                  <label htmlFor={tzSelectId} className="vs-field__label">
                    <span>Timezone Region</span>
                  </label>
                  <select
                    id={tzSelectId}
                    className="vs-select"
                    value={draftTimezoneChoice}
                    onChange={(e) => setDraftTimezoneChoice(e.target.value)}
                  >
                    {COMMON_TIMEZONES.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                    <option value="__CUSTOM__">Other timezone identifier</option>
                  </select>
                </div>

                {draftTimezoneChoice === '__CUSTOM__' ? (
                  <Input
                    label="Timezone Identifier"
                    placeholder="Asia/Tokyo"
                    value={customTimezone}
                    onChange={(e) => setCustomTimezone(e.target.value)}
                  />
                ) : null}

                <Button
                  type="submit"
                  variant="secondary"
                  isLoading={savingTimezone}
                  loadingLabel="Saving..."
                >
                  Save Timezone
                </Button>
              </div>
            </form>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Academic Years"
          subtitle={
            yearsTotal > 0
              ? `${formatCount(yearsTotal, 'academic year')} configured for your school.`
              : 'Configure school session dates before creating class sections.'
          }
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                isLoading={loading}
                loadingLabel="Refreshing..."
                onClick={triggerReload}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              <Button
                variant="primary"
                onClick={() => setCreateModalOpen(true)}
              >
                <Icon name="plus" size={16} />
                <span>Add Academic Year</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading academic years" />
          ) : years.length === 0 ? (
            <EmptyState
              icon="calendar"
              title="No academic years yet"
              description="Add your school's current academic year before creating sections and enrolling students."
              action={
                <Button variant="primary" onClick={() => setCreateModalOpen(true)}>
                  Add Academic Year
                </Button>
              }
            />
          ) : (
            <Table
              caption="Configured academic years"
              columns={columns}
              rows={years}
              getRowKey={(row) => row.id}
            />
          )}
        </CardBody>
      </Card>

      {createModalOpen ? (
        <CreateAcademicYearModal
          key={`create-year-${reloadTick}`}
          isOpen
          onClose={() => setCreateModalOpen(false)}
          onCreated={(created) => {
            setCreateModalOpen(false)
            setBannerMessage(`Academic year ${created.name} created.`)
            triggerReload()
          }}
        />
      ) : null}

      <ConfirmCurrentYearModal
        key={confirmCurrentTarget?.id ?? 'none'}
        year={confirmCurrentTarget}
        onClose={() => setConfirmCurrentTarget(null)}
        onUpdated={(updated) => {
          setConfirmCurrentTarget(null)
          setBannerMessage(`${updated.name} is now set as your current academic year.`)
          triggerReload()
        }}
      />
    </div>
  )
}
