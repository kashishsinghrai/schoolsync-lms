// Public Pan-India school registration workflow triggering email verification and platform review.

import { useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { registerSchool } from '../api/authApi'
import { ApiError, extractFieldErrors } from '../api/client'
import { PublicAuthFrame } from '../components/layout/PublicAuthFrame'
import { Alert, Badge, Button, Card, CardBody, CardHeader, Icon, Input } from '../components/ui'
import { PAN_INDIA_BOARD_GROUPS, PAN_INDIA_STATES_AND_UTS } from '../constants/indianBoards'
import type { RegisterSchoolResponse } from '../types/auth'
import { formatSchoolStatusLabel } from '../utils/labels'

const OTHER_BOARD_VALUE = '__OTHER__'

export default function RegisterSchoolPage() {
  const [schoolName, setSchoolName] = useState('')
  const [schoolCode, setSchoolCode] = useState('')
  const [selectedBoard, setSelectedBoard] = useState('')
  const [customBoard, setCustomBoard] = useState('')
  const [city, setCity] = useState('')
  const [stateName, setStateName] = useState('')
  const [adminFullName, setAdminFullName] = useState('')
  const [adminEmail, setAdminEmail] = useState('')
  const [adminPhone, setAdminPhone] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [created, setCreated] = useState<RegisterSchoolResponse | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  const boardSelectId = useId()
  const stateSelectId = useId()

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) {
      return
    }

    setErrorMessage(null)
    setRequestId(null)
    setFieldErrors({})

    const localErrors: Record<string, string> = {}
    const cleanSchoolName = schoolName.trim()
    const cleanSchoolCode = schoolCode.trim().toUpperCase()
    const cleanAdminName = adminFullName.trim()
    const cleanAdminEmail = adminEmail.trim().toLowerCase()
    const cleanPhone = adminPhone.trim()
    const resolvedBoard =
      selectedBoard === OTHER_BOARD_VALUE ? customBoard.trim() : selectedBoard.trim()

    if (cleanSchoolName.length < 2) {
      localErrors.school_name = 'Enter the full institution name (at least 2 characters).'
    }
    if (!/^[A-Z0-9_-]{2,32}$/.test(cleanSchoolCode)) {
      localErrors.school_code =
        'Use 2 to 32 uppercase letters, digits, underscores, or hyphens (e.g., NPS-BLR-01).'
    }
    if (cleanAdminName.length < 2) {
      localErrors.admin_full_name = 'Enter the primary School Admin full name.'
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanAdminEmail)) {
      localErrors.admin_email = 'Enter a valid official email address.'
    }
    if (cleanPhone && !/^\+[1-9]\d{7,14}$/.test(cleanPhone)) {
      localErrors.admin_phone = 'Use international format such as +919876543210.'
    }
    if (password.length < 12) {
      localErrors.password = 'Administrator password must be at least 12 characters.'
    }
    if (confirmPassword !== password) {
      localErrors.confirm_password = 'Passwords do not match.'
    }

    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors)
      return
    }

    setSubmitting(true)
    try {
      const response = await registerSchool({
        school_name: cleanSchoolName,
        school_code: cleanSchoolCode,
        board: resolvedBoard || null,
        city: city.trim() || null,
        state: stateName.trim() || null,
        admin_full_name: cleanAdminName,
        admin_email: cleanAdminEmail,
        admin_phone: cleanPhone || null,
        password,
      })
      setCreated(response)
      setPassword('')
      setConfirmPassword('')
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(extractFieldErrors(err))
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Unable to submit school registration right now. Try again shortly.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicAuthFrame wide>
      <Card>
        <CardHeader
          title="Register Your School on VidyaSetu"
          subtitle="Open to CBSE, ICSE/CISCE, NCERT, IB, Cambridge, and all Indian State and UT Boards."
          actions={
            created ? (
              <Badge variant="success">Submitted</Badge>
            ) : (
              <Badge variant="accent">Step 1 of 3</Badge>
            )
          }
        />
        <CardBody>
          <div className="vs-stack">
            {created ? (
              <>
                <Alert
                  variant={created.email_dispatched ? 'success' : 'warning'}
                  title="School Registration Recorded"
                  message={
                    created.email_dispatched
                      ? 'We sent a 24-hour verification link to your School Admin email. Confirm your email before Platform review.'
                      : 'Your school registration was saved, but email delivery could not be confirmed. Verify with the emailed token or re-register after expiry.'
                  }
                />

                <ul className="vs-kv-list">
                  <li className="vs-kv-row">
                    <span>School Code</span>
                    <strong className="vs-code-pill tabular-nums">{created.school_code}</strong>
                  </li>
                  <li className="vs-kv-row">
                    <span>Approval Status</span>
                    <span>{formatSchoolStatusLabel(created.status).label}</span>
                  </li>
                </ul>

                <div className="vs-row-actions">
                  <Link to="/verify-email" className="vs-btn vs-btn--primary">
                    <span>Proceed to Verify Email</span>
                    <Icon name="arrowRight" size={18} />
                  </Link>
                  <Link to="/login" className="vs-btn vs-btn--ghost">
                    Back to Sign In
                  </Link>
                </div>
              </>
            ) : (
              <>
                {errorMessage ? (
                  <Alert
                    variant="error"
                    title="Registration Could Not Be Submitted"
                    message={errorMessage}
                    requestId={requestId}
                  />
                ) : null}

                <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
                  <div className="vs-grid-2">
                    <Input
                      label="School Name"
                      name="school_name"
                      required
                      value={schoolName}
                      onChange={(e) => setSchoolName(e.target.value)}
                      placeholder="e.g., National Public Academy"
                      error={fieldErrors.school_name}
                    />
                    <Input
                      label="School Code"
                      name="school_code"
                      required
                      value={schoolCode}
                      onChange={(e) => setSchoolCode(e.target.value.toUpperCase())}
                      placeholder="e.g., NPA-DEL-01"
                      hint="Unique institution code used on every web & mobile sign-in."
                      error={fieldErrors.school_code}
                    />
                  </div>

                  <div className="vs-grid-2">
                    <div className="vs-field">
                      <label htmlFor={boardSelectId} className="vs-field__label">
                        Affiliated Education Board
                      </label>
                      <select
                        id={boardSelectId}
                        className="vs-select"
                        value={selectedBoard}
                        onChange={(e) => setSelectedBoard(e.target.value)}
                      >
                        <option value="">Select Board (Optional)</option>
                        {PAN_INDIA_BOARD_GROUPS.map((group) => (
                          <optgroup key={group.label} label={group.label}>
                            {group.options.map((board) => (
                              <option key={board} value={board}>
                                {board}
                              </option>
                            ))}
                          </optgroup>
                        ))}
                        <option value={OTHER_BOARD_VALUE}>Other Recognised Board</option>
                      </select>
                    </div>

                    <div className="vs-field">
                      <label htmlFor={stateSelectId} className="vs-field__label">
                        State or Union Territory
                      </label>
                      <select
                        id={stateSelectId}
                        className="vs-select"
                        value={stateName}
                        onChange={(e) => setStateName(e.target.value)}
                      >
                        <option value="">Select State / UT (Optional)</option>
                        {PAN_INDIA_STATES_AND_UTS.map((stateItem) => (
                          <option key={stateItem} value={stateItem}>
                            {stateItem}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {selectedBoard === OTHER_BOARD_VALUE ? (
                    <Input
                      label="Custom Board Name"
                      name="board"
                      value={customBoard}
                      onChange={(e) => setCustomBoard(e.target.value)}
                      placeholder="Enter your affiliated board name"
                    />
                  ) : null}

                  <div className="vs-grid-2">
                    <Input
                      label="City / District"
                      name="city"
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      placeholder="e.g., Patna, Bengaluru, Jaipur"
                    />
                    <Input
                      label="School Admin Full Name"
                      name="admin_full_name"
                      required
                      value={adminFullName}
                      onChange={(e) => setAdminFullName(e.target.value)}
                      placeholder="Principal or Administrator name"
                      error={fieldErrors.admin_full_name}
                    />
                  </div>

                  <div className="vs-grid-2">
                    <Input
                      label="Official Admin Email"
                      name="admin_email"
                      type="email"
                      required
                      value={adminEmail}
                      onChange={(e) => setAdminEmail(e.target.value)}
                      placeholder="principal@school.edu.in"
                      error={fieldErrors.admin_email}
                    />
                    <Input
                      label="Admin Phone (Optional)"
                      name="admin_phone"
                      type="tel"
                      value={adminPhone}
                      onChange={(e) => setAdminPhone(e.target.value)}
                      placeholder="+919876543210"
                      hint="Use +91 followed by 10 digits."
                      error={fieldErrors.admin_phone}
                    />
                  </div>

                  <div className="vs-grid-2">
                    <Input
                      label="Administrator Password"
                      name="password"
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Minimum 12 characters"
                      autoComplete="new-password"
                      error={fieldErrors.password}
                    />
                    <Input
                      label="Confirm Password"
                      name="confirm_password"
                      type="password"
                      required
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter administrator password"
                      autoComplete="new-password"
                      error={fieldErrors.confirm_password}
                    />
                  </div>

                  <div className="vs-row-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={submitting}
                      loadingLabel="Submitting..."
                    >
                      <Icon name="building" size={18} />
                      <span>Submit School Registration</span>
                    </Button>
                    <Link to="/login" className="vs-btn vs-btn--ghost">
                      Back to Sign In
                    </Link>
                  </div>
                </form>
              </>
            )}
          </div>
        </CardBody>
      </Card>
    </PublicAuthFrame>
  )
}
