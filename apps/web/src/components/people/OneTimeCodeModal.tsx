// Ephemeral modal displaying one-time student activation or reset codes without persistence.

import { useState } from 'react'
import { formatDateTime } from '../../utils/labels'
import { Alert, Button, Icon, Modal } from '../ui'

export interface OneTimeCodeSlip {
  kind: 'activation' | 'reset'
  studentName: string
  admissionNumber: string
  cardCode?: string | null
  code: string
  expiresAt: string
  revokedPreviousCount?: number
  revokedSessionsCount?: number
}

interface OneTimeCodeModalProps {
  slip: OneTimeCodeSlip | null
  onClose: () => void
}

export function OneTimeCodeModal({ slip, onClose }: OneTimeCodeModalProps) {
  const [copied, setCopied] = useState(false)

  if (!slip) {
    return null
  }

  const isActivation = slip.kind === 'activation'
  const title = isActivation
    ? `One-Time Activation Code for ${slip.studentName}`
    : `Temporary Reset Code for ${slip.studentName}`

  async function handleCopy() {
    if (!slip) {
      return
    }
    try {
      await navigator.clipboard?.writeText(slip.code)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <Modal
      isOpen
      title={title}
      onClose={onClose}
      closeOnEscape={false}
      closeOnBackdropClick={false}
      footer={
        <>
          <Button variant="secondary" onClick={() => void handleCopy()}>
            {copied ? 'Code Copied' : 'Copy Code'}
          </Button>
          <Button variant="primary" onClick={onClose}>
            Done, Close Slip
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        <Alert
          variant="warning"
          title={isActivation ? 'Shown once — do not lose this code' : 'Shown once — hand directly to student or parent'}
          message={
            isActivation
              ? 'For student security, this activation code is never saved or shown again after you close this window. Share it now with the student or parent. If lost before activation, you can reissue a fresh code later.'
              : 'This reset code is shown once and is never stored in plain text. All existing student sign-in sessions have been signed out.'
          }
        />

        <ul className="vs-kv-list">
          <li className="vs-kv-row">
            <span>Student Name</span>
            <span className="vs-cell-primary">{slip.studentName}</span>
          </li>
          <li className="vs-kv-row">
            <span>Admission Number</span>
            <span className="tabular-nums">{slip.admissionNumber}</span>
          </li>
          {slip.cardCode ? (
            <li className="vs-kv-row">
              <span>Attendance Card Code</span>
              <span className="tabular-nums">{slip.cardCode}</span>
            </li>
          ) : null}
          <li className="vs-kv-row">
            <span>{isActivation ? 'One-Time Activation Code' : 'One-Time Reset Code'}</span>
            <strong className="vs-code-pill tabular-nums" data-testid="one-time-code-value">
              {slip.code}
            </strong>
          </li>
          <li className="vs-kv-row">
            <span>Valid Until</span>
            <span className="tabular-nums">{formatDateTime(slip.expiresAt)}</span>
          </li>
          {typeof slip.revokedPreviousCount === 'number' && slip.revokedPreviousCount > 0 ? (
            <li className="vs-kv-row">
              <span>Previous Codes Cancelled</span>
              <span className="tabular-nums">{slip.revokedPreviousCount}</span>
            </li>
          ) : null}
          {typeof slip.revokedSessionsCount === 'number' ? (
            <li className="vs-kv-row">
              <span>Active Sessions Signed Out</span>
              <span className="tabular-nums">{slip.revokedSessionsCount}</span>
            </li>
          ) : null}
        </ul>

        <p className="vs-field__hint">
          <Icon name="lock" size={14} /> Closing this dialog clears the code immediately from the screen.
        </p>
      </div>
    </Modal>
  )
}
