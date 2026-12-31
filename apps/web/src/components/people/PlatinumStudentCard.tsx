// Flagship Pan-India Platinum Student Identity & Pass Card reflecting live deterministic trust seals.

import { useState } from 'react'
import type { StudentDirectoryItem } from '../../types/people'
import { Icon } from '../ui'

interface PlatinumStudentCardProps {
  student: StudentDirectoryItem
  schoolName: string
  schoolCode?: string | null
  boardLabel?: string | null
}

function resolveAccountSeal(student: StudentDirectoryItem): {
  label: string
  tone: 'emerald' | 'amber' | 'crimson'
} {
  if (!student.is_active) {
    return { label: 'Access Paused', tone: 'crimson' }
  }
  if (student.activated) {
    return { label: 'Pass Activated', tone: 'emerald' }
  }
  return { label: 'Pending Activation', tone: 'amber' }
}

function resolveAttendancePassSeal(student: StudentDirectoryItem): {
  label: string
  tone: 'emerald' | 'amber' | 'crimson'
} {
  if (student.data_processing_revoked || student.attendance_card_revoked) {
    return { label: 'Consent Withdrawn', tone: 'crimson' }
  }
  if (student.data_processing_granted && student.attendance_card_granted) {
    return { label: 'Card Scan Ready', tone: 'emerald' }
  }
  return { label: 'Consent Needed', tone: 'amber' }
}

export function PlatinumStudentCard({
  student,
  schoolName,
  schoolCode,
  boardLabel,
}: PlatinumStudentCardProps) {
  const [shimmerTilted, setShimmerTilted] = useState(false)
  const accountSeal = resolveAccountSeal(student)
  const cardSeal = resolveAttendancePassSeal(student)

  const placementText = student.current_enrolment
    ? `${student.current_enrolment.class_name} — ${student.current_enrolment.section_name}${
        student.current_enrolment.roll_number !== null
          ? ` · Roll ${student.current_enrolment.roll_number}`
          : ''
      }`
    : student.grade_level !== null
      ? `Grade ${student.grade_level} · Section Pending`
      : 'Class Placement Pending'

  return (
    <div className="vs-platinum-wrap">
      <article
        className={`vs-platinum-card${shimmerTilted ? ' vs-platinum-card--tilted' : ''}`}
        aria-label={`Platinum student pass for ${student.full_name}`}
      >
        <div className="vs-platinum-card__sheen" aria-hidden="true" />
        <div className="vs-platinum-card__top">
          <div className="vs-platinum-card__school">
            <span className="vs-platinum-card__crest" aria-hidden="true">
              <Icon name="shield" size={18} />
            </span>
            <div>
              <p className="vs-platinum-card__school-name">{schoolName}</p>
              <p className="vs-platinum-card__school-meta">
                {schoolCode ? `${schoolCode} · ` : ''}
                {boardLabel || 'All-Board Accredited'}
              </p>
            </div>
          </div>

          <button
            type="button"
            className="vs-platinum-card__tilt-btn"
            aria-pressed={shimmerTilted}
            onClick={() => setShimmerTilted((prev) => !prev)}
          >
            {shimmerTilted ? 'Reset Tilt' : 'Inspect Pass'}
          </button>
        </div>

        <div className="vs-platinum-card__identity">
          <div>
            <p className="vs-platinum-card__eyebrow">PLATINUM STUDENT IDENTITY</p>
            <h3 className="vs-platinum-card__name">{student.full_name}</h3>
            <p className="vs-platinum-card__placement">{placementText}</p>
          </div>

          <div
            className="vs-platinum-card__matrix"
            aria-label={`Verification reference ${student.student_card_code}`}
          >
            <svg width="56" height="56" viewBox="0 0 56 56" fill="none" aria-hidden="true">
              <rect x="2" y="2" width="52" height="52" rx="10" stroke="currentColor" strokeOpacity="0.45" />
              <rect x="8" y="8" width="14" height="14" rx="2" stroke="currentColor" strokeWidth="2.5" />
              <rect x="13" y="13" width="4" height="4" fill="currentColor" />
              <rect x="34" y="8" width="14" height="14" rx="2" stroke="currentColor" strokeWidth="2.5" />
              <rect x="39" y="13" width="4" height="4" fill="currentColor" />
              <rect x="8" y="34" width="14" height="14" rx="2" stroke="currentColor" strokeWidth="2.5" />
              <rect x="13" y="39" width="4" height="4" fill="currentColor" />
              <rect x="26" y="26" width="6" height="6" rx="1" fill="currentColor" />
              <rect x="36" y="30" width="6" height="6" fill="currentColor" fillOpacity="0.85" />
              <rect x="28" y="40" width="8" height="6" fill="currentColor" fillOpacity="0.85" />
              <rect x="40" y="40" width="8" height="8" rx="1" stroke="currentColor" strokeWidth="2" />
            </svg>
          </div>
        </div>

        <dl className="vs-platinum-card__codes">
          <div>
            <dt>Admission Number</dt>
            <dd className="vs-platinum-card__mono tabular-nums">{student.admission_number}</dd>
          </div>
          <div>
            <dt>Attendance Card Code</dt>
            <dd className="vs-platinum-card__mono tabular-nums">{student.student_card_code}</dd>
          </div>
          <div>
            <dt>Linked Guardians</dt>
            <dd className="vs-platinum-card__mono tabular-nums">{student.active_parent_count}</dd>
          </div>
        </dl>

        <div className="vs-platinum-card__seals">
          <span className={`vs-platinum-seal vs-platinum-seal--${accountSeal.tone}`}>
            <Icon name="check" size={14} />
            <span>{accountSeal.label}</span>
          </span>
          <span className={`vs-platinum-seal vs-platinum-seal--${cardSeal.tone}`}>
            <Icon name="shield" size={14} />
            <span>{cardSeal.label}</span>
          </span>
        </div>
      </article>
      <p className="vs-muted">
        Displays live verified student identity and guardian consent state without storing pass
        secrets in the browser.
      </p>
    </div>
  )
}
