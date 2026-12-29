// Audited correction and override modal requiring a reason and optimistic expected_version check.

import { useId, useState, type FormEvent } from 'react'
import { correctAttendanceRecord } from '../../api/attendanceApi'
import { ApiError } from '../../api/client'
import type {
  AttendanceEntryItem,
  AttendanceRecordResponse,
  AttendanceSessionStatus,
  AttendanceStatus,
} from '../../types/attendance'
import { formatAttendanceErrorMessage } from '../../utils/attendanceErrors'
import { formatAttendanceStatusLabel, formatCalendarDate } from '../../utils/labels'
import { Alert, Badge, Button, Modal } from '../ui'

interface CorrectAttendanceModalProps {
  entry: AttendanceEntryItem
  attendanceDate: string
  sessionStatus: AttendanceSessionStatus
  pastTeacherCutoff: boolean
  onClose: () => void
  onSaved: (updated: AttendanceRecordResponse) => void
  onReloadSection: () => void
}

const STATUS_OPTIONS: readonly { value: AttendanceStatus; label: string }[] = [
  { value: 'PRESENT', label: 'Present' },
  { value: 'ABSENT', label: 'Absent' },
  { value: 'LATE', label: 'Late' },
  { value: 'HALF_DAY', label: 'Half day' },
  { value: 'EXCUSED', label: 'Excused' },
]

export function CorrectAttendanceModal({
  entry,
  attendanceDate,
  sessionStatus,
  pastTeacherCutoff,
  onClose,
  onSaved,
  onReloadSection,
}: CorrectAttendanceModalProps) {
  const [status, setStatus] = useState<AttendanceStatus>(entry.status ?? 'PRESENT')
  const [remarks, setRemarks] = useState(entry.remarks ?? '')
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitErrorCode, setSubmitErrorCode] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const statusSelectId = useId()
  const remarksInputId = useId()
  const reasonInputId = useId()

  const requiresOverrideNotice = pastTeacherCutoff || sessionStatus === 'LOCKED'
  const currentMeta = formatAttendanceStatusLabel(entry.status, entry.marking_status)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving || !entry.record_id) {
      return
    }
    const cleanedReason = reason.trim()
    if (cleanedReason.length < 3) {
      setReasonError('Enter a correction reason of at least 3 characters.')
      return
    }

    setReasonError(null)
    setSubmitError(null)
    setSubmitErrorCode(null)
    setRequestId(null)
    setSaving(true)

    try {
      const updated = await correctAttendanceRecord(entry.record_id, {
        status,
        remarks: remarks.trim() || null,
        correction_reason: cleanedReason,
        expected_version: entry.version ?? undefined,
      })
      onSaved(updated)
    } catch (err) {
      setSubmitError(formatAttendanceErrorMessage(err))
      if (err instanceof ApiError) {
        setSubmitErrorCode(err.code)
        setRequestId(err.requestId)
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen
      title={`Correct Attendance: ${entry.full_name}`}
      onClose={() => {
        if (!saving) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="correct-attendance-form" variant="primary" isLoading={saving} loadingLabel="Saving correction...">
            {requiresOverrideNotice ? 'Save Admin Override' : 'Save Correction'}
          </Button>
        </>
      }
    >
      <form id="correct-attendance-form" className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
        {requiresOverrideNotice ? (
          <Alert
            variant="warning"
            title={
              sessionStatus === 'LOCKED'
                ? 'Locked session override'
                : 'Teacher edit window closed'
            }
            message="This update is recorded permanently as an administrative override in the school audit log."
          />
        ) : null}

        {submitError ? (
          <Alert
            variant="error"
            title="Could not save correction"
            message={submitError}
            requestId={requestId}
            onRetry={
              submitErrorCode === 'ATTENDANCE_VERSION_CONFLICT'
                ? () => {
                    onReloadSection()
                    onClose()
                  }
                : undefined
            }
          />
        ) : null}

        <ul className="vs-kv-list">
          <li className="vs-kv-row">
            <span>Student</span>
            <span className="vs-cell-primary">
              {entry.full_name} (Adm {entry.admission_number})
            </span>
          </li>
          <li className="vs-kv-row">
            <span>Attendance Date</span>
            <span className="tabular-nums">{formatCalendarDate(attendanceDate)}</span>
          </li>
          <li className="vs-kv-row">
            <span>Current Mark</span>
            <Badge variant={currentMeta.variant}>{currentMeta.label}</Badge>
          </li>
        </ul>

        <div className="vs-field">
          <label htmlFor={statusSelectId} className="vs-field__label">
            Updated Status
          </label>
          <select
            id={statusSelectId}
            className="vs-select"
            value={status}
            disabled={saving}
            onChange={(e) => setStatus(e.target.value as AttendanceStatus)}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="vs-field">
          <label htmlFor={remarksInputId} className="vs-field__label">
            Attendance Remarks (Optional)
          </label>
          <input
            id={remarksInputId}
            type="text"
            className="vs-input"
            maxLength={255}
            value={remarks}
            disabled={saving}
            placeholder="e.g. Gate pass verified, fever note on file"
            onChange={(e) => setRemarks(e.target.value)}
          />
        </div>

        <div className="vs-field">
          <label htmlFor={reasonInputId} className="vs-field__label">
            <span>{requiresOverrideNotice ? 'Override Reason' : 'Correction Reason'}</span>
            <span className="vs-field__required" aria-hidden="true">
              {' '}
              *
            </span>
          </label>
          <textarea
            id={reasonInputId}
            rows={2}
            className={`vs-textarea${reasonError ? ' vs-input--error' : ''}`}
            maxLength={500}
            required
            aria-invalid={reasonError ? 'true' : undefined}
            value={reason}
            disabled={saving}
            placeholder="Enter why this mark is being corrected (recorded in audit history)"
            onChange={(e) => {
              setReason(e.target.value)
              setReasonError(null)
            }}
          />
          {reasonError ? (
            <p className="vs-field__error" role="alert">
              {reasonError}
            </p>
          ) : null}
        </div>
      </form>
    </Modal>
  )
}
