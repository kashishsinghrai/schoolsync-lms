// Modal managing parent-student links, signed offline consent capture, and immutable consent history.

import { useCallback, useEffect, useId, useMemo, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import { fetchSchoolParents } from '../../api/schoolDirectoryApi'
import {
  fetchStudentConsentHistory,
  fetchStudentParentLinks,
  linkParentToStudent,
  recordOfflineConsent,
  revokeParentStudentLink,
} from '../../api/schoolPeopleApi'
import type {
  ConsentHistoryResponse,
  ConsentStatus,
  ConsentType,
  ParentLinkSummary,
  RelationshipType,
  StudentDirectoryItem,
} from '../../types/people'
import {
  formatCaptureChannelLabel,
  formatConsentStatusLabel,
  formatConsentTypeLabel,
  formatCount,
  formatDateTime,
  formatRelationshipLabel,
} from '../../utils/labels'
import { formatOnboardingErrorMessage } from '../../utils/onboardingErrors'
import { PeopleSearchPicker, type PickerOption } from '../academic/PeopleSearchPicker'
import { Alert, Badge, Button, Input, Modal, Skeleton } from '../ui'

interface StudentParentsConsentModalProps {
  student: StudentDirectoryItem
  onClose: () => void
  onChanged: (notice: string) => void
}

const CONSENT_TYPES: readonly ConsentType[] = [
  'DATA_PROCESSING',
  'ATTENDANCE_CARD',
  'COMMUNICATIONS',
]

export function StudentParentsConsentModal({
  student,
  onClose,
  onChanged,
}: StudentParentsConsentModalProps) {
  const [reloadTick, setReloadTick] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadRequestId, setLoadRequestId] = useState<string | null>(null)

  const [links, setLinks] = useState<ParentLinkSummary[]>([])
  const [consentHistory, setConsentHistory] = useState<ConsentHistoryResponse | null>(null)
  const [localBanner, setLocalBanner] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionRequestId, setActionRequestId] = useState<string | null>(null)

  // Parent linking sub-form state
  const [selectedParentToLink, setSelectedParentToLink] = useState('')
  const [relationshipType, setRelationshipType] = useState<RelationshipType>('MOTHER')
  const [linkingParent, setLinkingParent] = useState(false)
  const [linkFieldError, setLinkFieldError] = useState<string | null>(null)

  // Revoke confirmation state
  const [confirmRevokeParentId, setConfirmRevokeParentId] = useState<string | null>(null)
  const [revokingParent, setRevokingParent] = useState(false)

  // Offline paper consent sub-form state
  const [consentParentId, setConsentParentId] = useState('')
  const [consentType, setConsentType] = useState<ConsentType>('DATA_PROCESSING')
  const [consentDecision, setConsentDecision] = useState<ConsentStatus>('GRANTED')
  const [consentVersion, setConsentVersion] = useState('v1.0')
  const [consentNotes, setConsentNotes] = useState('')
  const [consentNotesError, setConsentNotesError] = useState<string | null>(null)
  const [submittingConsent, setSubmittingConsent] = useState(false)

  const relationshipSelectId = useId()
  const consentParentSelectId = useId()
  const consentTypeSelectId = useId()
  const consentNotesId = useId()

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchStudentParentLinks(student.id, controller.signal),
      fetchStudentConsentHistory(student.id, controller.signal),
    ])
      .then(([linksRes, consentRes]) => {
        if (!active) {
          return
        }
        setLinks(linksRes.links)
        setConsentHistory(consentRes)
        setLoadError(null)
        setLoadRequestId(null)

        const firstActiveParent = linksRes.links.find((l) => l.status === 'ACTIVE')
        if (firstActiveParent) {
          setConsentParentId((prev) =>
            linksRes.links.some((l) => l.status === 'ACTIVE' && l.parent_id === prev)
              ? prev
              : firstActiveParent.parent_id,
          )
        } else {
          setConsentParentId('')
        }
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setLoadError(formatOnboardingErrorMessage(err, 'Could not load parent links and consent.'))
        if (err instanceof ApiError) {
          setLoadRequestId(err.requestId)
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
  }, [reloadTick, student.id])

  function reloadDetails() {
    setLoading(true)
    setLoadError(null)
    setLoadRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  const activeLinks = useMemo(
    () => links.filter((link) => link.status === 'ACTIVE'),
    [links],
  )
  const linkedParentIds = useMemo(
    () => new Set(activeLinks.map((link) => link.parent_id)),
    [activeLinks],
  )
  const parentNameById = useMemo(() => {
    const map = new Map<string, string>()
    for (const link of links) {
      map.set(link.parent_id, link.parent_full_name)
    }
    return map
  }, [links])

  const loadParentPickerOptions = useCallback(
    async (query: string, signal: AbortSignal): Promise<PickerOption[]> => {
      const res = await fetchSchoolParents({
        q: query,
        isActive: true,
        limit: 20,
        offset: 0,
        signal,
      })
      return res.items.map((parent) => {
        const contactParts = [parent.email, parent.phone].filter(Boolean)
        const linked = linkedParentIds.has(parent.id)
        const childrenSummary =
          parent.linked_children_count > 0
            ? ` · ${formatCount(parent.linked_children_count, 'linked child', 'linked children')}`
            : ''
        return {
          id: parent.id,
          primaryLabel: parent.full_name,
          secondaryLabel: `${contactParts.join(' · ') || 'No contact on file'}${childrenSummary}`,
          badgeLabel: linked ? 'Already linked' : parent.activated ? 'Active' : 'Pending',
          badgeVariant: linked ? 'neutral' : parent.activated ? 'success' : 'warning',
          disabled: linked,
          disabledReason: linked ? 'Parent is already linked to this student.' : undefined,
        }
      })
    },
    [linkedParentIds],
  )

  // Match backend anti-override rule: inspect the parent's latest personal decision so an
  // intervening offline revocation never clears the UI lock on Grant consent.
  const personalRevocationLock = useMemo(() => {
    if (!consentHistory || !consentParentId) {
      return null
    }
    const latestPersonalForPair = consentHistory.records.find(
      (rec) =>
        rec.parent_id === consentParentId &&
        rec.consent_type === consentType &&
        (rec.captured_via === 'MOBILE_APP' || rec.captured_via === 'WEB_PORTAL'),
    )
    if (latestPersonalForPair && latestPersonalForPair.status === 'REVOKED') {
      return latestPersonalForPair
    }
    return null
  }, [consentHistory, consentParentId, consentType])

  const isGrantBlockedByPersonalRevocation = personalRevocationLock !== null

  async function handleLinkParent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (linkingParent) {
      return
    }
    if (!selectedParentToLink) {
      setLinkFieldError('Choose a parent from the list above.')
      return
    }
    setLinkFieldError(null)
    setActionError(null)
    setActionRequestId(null)
    setLinkingParent(true)
    try {
      const created = await linkParentToStudent(student.id, {
        parent_id: selectedParentToLink,
        relationship_type: relationshipType,
      })
      setSelectedParentToLink('')
      const msg = `${created.parent_full_name} linked to ${student.full_name}.`
      setLocalBanner(msg)
      onChanged(msg)
      reloadDetails()
    } catch (err) {
      setActionError(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
    } finally {
      setLinkingParent(false)
    }
  }

  async function handleRevokeLink(parentId: string) {
    if (revokingParent) {
      return
    }
    setRevokingParent(true)
    setActionError(null)
    setActionRequestId(null)
    try {
      const updated = await revokeParentStudentLink(student.id, parentId)
      setConfirmRevokeParentId(null)
      const msg = `Revoked parent link for ${updated.parent_full_name}.`
      setLocalBanner(msg)
      onChanged(msg)
      reloadDetails()
    } catch (err) {
      setActionError(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
    } finally {
      setRevokingParent(false)
    }
  }

  async function handleRecordConsent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submittingConsent || !consentParentId) {
      return
    }
    if (isGrantBlockedByPersonalRevocation && consentDecision === 'GRANTED') {
      setActionError(
        'This parent personally withdrew consent from their own account. Offline forms cannot override a parent revocation; only that parent can grant consent again.',
      )
      return
    }
    if (consentNotes.trim().length < 3) {
      setConsentNotesError('Enter a signed paper form reference or note (at least 3 characters).')
      return
    }
    setConsentNotesError(null)
    setActionError(null)
    setActionRequestId(null)
    setSubmittingConsent(true)
    try {
      const res = await recordOfflineConsent(student.id, {
        parent_id: consentParentId,
        consent_type: consentType,
        status: consentDecision,
        consent_version: consentVersion.trim() || 'v1.0',
        notes: consentNotes.trim(),
      })
      setConsentNotes('')
      const parentLabel = parentNameById.get(consentParentId) ?? 'linked parent'
      const msg = `Recorded offline ${formatConsentTypeLabel(res.record.consent_type).toLowerCase()} decision for ${parentLabel}.`
      setLocalBanner(msg)
      onChanged(msg)
      reloadDetails()
    } catch (err) {
      setActionError(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
      // Refresh ledger immediately in case a concurrent personal parent revocation caused 403.
      if (err instanceof ApiError && err.code === 'PARENT_REVOCATION_OVERRIDE_FORBIDDEN') {
        reloadDetails()
      }
    } finally {
      setSubmittingConsent(false)
    }
  }

  const busy = linkingParent || revokingParent || submittingConsent

  return (
    <Modal
      isOpen
      className="vs-modal--wide"
      title={`Parents & Consent: ${student.full_name}`}
      onClose={() => {
        if (!busy) {
          onClose()
        }
      }}
      footer={
        <Button variant="primary" disabled={busy} onClick={onClose}>
          Close
        </Button>
      }
    >
      <div className="vs-stack">
        <div className="vs-cell-stack">
          <span className="vs-cell-sub">
            Admission {student.admission_number} · Card {student.student_card_code} ·{' '}
            {student.activated ? 'Account activated' : 'Pending activation'}
          </span>
        </div>

        {localBanner ? (
          <Alert variant="success" title="Updated" message={localBanner} />
        ) : null}

        {actionError ? (
          <Alert
            variant="error"
            title="Could not complete update"
            message={actionError}
            requestId={actionRequestId}
          />
        ) : null}

        {loading && !consentHistory ? (
          <Skeleton lines={6} label="Loading parent links and consent ledger" />
        ) : loadError ? (
          <Alert
            variant="error"
            title="Could not load student records"
            message={loadError}
            requestId={loadRequestId}
            onRetry={reloadDetails}
          />
        ) : (
          <>
            {consentHistory ? (
              <section className="vs-consent-panel" aria-label="Effective parental consent summary">
                <h3 className="vs-section-subheading">Effective Consent Status</h3>
                <div className="vs-tag-list">
                  {CONSENT_TYPES.map((typeKey) => {
                    const granted =
                      typeKey === 'DATA_PROCESSING'
                        ? consentHistory.summary.data_processing_granted
                        : typeKey === 'ATTENDANCE_CARD'
                          ? consentHistory.summary.attendance_card_granted
                          : consentHistory.summary.communications_granted
                    return (
                      <Badge key={typeKey} variant={granted ? 'success' : 'warning'}>
                        {formatConsentTypeLabel(typeKey)}: {granted ? 'Granted' : 'Pending / Blocked'}
                      </Badge>
                    )
                  })}
                </div>
                {consentHistory.summary.any_parent_revoked_data_processing ||
                consentHistory.summary.any_parent_revoked_attendance_card ? (
                  <Alert
                    variant="warning"
                    title="Consent withdrawn by a linked parent"
                    message="Effective consent stays blocked whenever any linked parent has revoked it. Only the revoking parent can grant consent again."
                  />
                ) : null}
              </section>
            ) : null}

            <section className="vs-consent-panel" aria-label="Linked parents and guardians">
              <h3 className="vs-section-subheading">Linked Parents &amp; Guardians</h3>

              {links.length === 0 ? (
                <p className="vs-muted">No parents linked to this student yet.</p>
              ) : (
                <div className="vs-stack">
                  {links.map((link) => {
                    const active = link.status === 'ACTIVE'
                    const confirmingRevoke = confirmRevokeParentId === link.parent_id
                    return (
                      <div key={link.link_id} className="vs-link-row">
                        <div className="vs-cell-stack">
                          <span className="vs-cell-primary">
                            {link.parent_full_name} · {formatRelationshipLabel(link.relationship_type)}
                          </span>
                          <span className="vs-cell-sub">
                            {[link.parent_email, link.parent_phone].filter(Boolean).join(' · ') ||
                              'No contact details'}
                          </span>
                        </div>

                        <div className="vs-row-actions">
                          <Badge variant={active ? 'success' : 'error'}>
                            {active ? 'Active link' : 'Revoked'}
                          </Badge>
                          {active && !confirmingRevoke ? (
                            <Button
                              variant="outlineDanger"
                              disabled={busy}
                              onClick={() => setConfirmRevokeParentId(link.parent_id)}
                            >
                              Revoke Link
                            </Button>
                          ) : null}
                        </div>

                        {active && confirmingRevoke ? (
                          <div className="vs-inline-confirm">
                            <p className="vs-muted">
                              Revoking this link removes guardian access and pauses student login if
                              no active consent remains.
                            </p>
                            <div className="vs-row-actions">
                              <Button
                                variant="secondary"
                                disabled={revokingParent}
                                onClick={() => setConfirmRevokeParentId(null)}
                              >
                                Cancel
                              </Button>
                              <Button
                                variant="danger"
                                isLoading={revokingParent}
                                loadingLabel="Revoking..."
                                onClick={() => void handleRevokeLink(link.parent_id)}
                              >
                                Confirm Revoke Link
                              </Button>
                            </div>
                          </div>
                        ) : null}
                      </div>
                    )
                  })}
                </div>
              )}

              <form className="vs-stack" onSubmit={(e) => void handleLinkParent(e)} noValidate>
                <PeopleSearchPicker
                  label="Link Another Parent"
                  searchPlaceholder="Search active parents by name, email, or phone..."
                  emptyMessage="No active parents matched your search. Invite the parent first so they can set up their account."
                  selectedId={selectedParentToLink}
                  onSelect={(id) => {
                    setSelectedParentToLink(id)
                    setLinkFieldError(null)
                  }}
                  loadOptions={loadParentPickerOptions}
                  requiredError={linkFieldError}
                />

                <div className="vs-inline-field">
                  <div className="vs-field">
                    <label htmlFor={relationshipSelectId} className="vs-field__label">
                      Relationship
                    </label>
                    <select
                      id={relationshipSelectId}
                      className="vs-select"
                      value={relationshipType}
                      onChange={(e) => setRelationshipType(e.target.value as RelationshipType)}
                    >
                      <option value="MOTHER">Mother</option>
                      <option value="FATHER">Father</option>
                      <option value="GUARDIAN">Guardian</option>
                      <option value="OTHER">Other guardian</option>
                    </select>
                  </div>

                  <Button
                    type="submit"
                    variant="outlinePrimary"
                    isLoading={linkingParent}
                    loadingLabel="Linking..."
                    disabled={busy}
                  >
                    Link Parent
                  </Button>
                </div>
              </form>
            </section>

            <section className="vs-consent-panel" aria-label="Record signed offline paper consent">
              <h3 className="vs-section-subheading">Record Signed Paper Consent</h3>

              {activeLinks.length === 0 ? (
                <p className="vs-muted">
                  Link at least one active parent above before recording a signed paper consent form.
                </p>
              ) : (
                <form className="vs-stack" onSubmit={(e) => void handleRecordConsent(e)} noValidate>
                  <div className="vs-grid-2">
                    <div className="vs-field">
                      <label htmlFor={consentParentSelectId} className="vs-field__label">
                        Linked Parent
                      </label>
                      <select
                        id={consentParentSelectId}
                        className="vs-select"
                        value={consentParentId}
                        onChange={(e) => {
                          setConsentParentId(e.target.value)
                          setActionError(null)
                        }}
                      >
                        {activeLinks.map((link) => (
                          <option key={link.parent_id} value={link.parent_id}>
                            {link.parent_full_name} ({formatRelationshipLabel(link.relationship_type)})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="vs-field">
                      <label htmlFor={consentTypeSelectId} className="vs-field__label">
                        Consent Category
                      </label>
                      <select
                        id={consentTypeSelectId}
                        className="vs-select"
                        value={consentType}
                        onChange={(e) => {
                          setConsentType(e.target.value as ConsentType)
                          setActionError(null)
                        }}
                      >
                        <option value="DATA_PROCESSING">Data processing</option>
                        <option value="ATTENDANCE_CARD">Attendance card</option>
                        <option value="COMMUNICATIONS">School updates</option>
                      </select>
                    </div>
                  </div>

                  {personalRevocationLock ? (
                    <Alert
                      variant="warning"
                      title="Cannot override parent decision"
                      message={`This parent personally withdrew ${formatConsentTypeLabel(consentType).toLowerCase()} consent (${formatCaptureChannelLabel(personalRevocationLock.captured_via)} on ${formatDateTime(personalRevocationLock.created_at)}). An offline school form cannot override a parent revocation; only that parent can grant consent again.`}
                    />
                  ) : null}

                  <div className="vs-grid-2">
                    <fieldset className="vs-field vs-radio-fieldset">
                      <legend className="vs-field__label">Decision on Signed Form</legend>
                      <div className="vs-row-actions">
                        <label className="vs-checkbox-row">
                          <input
                            type="radio"
                            name="offlineConsentDecision"
                            value="GRANTED"
                            checked={consentDecision === 'GRANTED'}
                            disabled={isGrantBlockedByPersonalRevocation}
                            onChange={() => setConsentDecision('GRANTED')}
                          />
                          <span>Grant consent</span>
                        </label>
                        <label className="vs-checkbox-row">
                          <input
                            type="radio"
                            name="offlineConsentDecision"
                            value="REVOKED"
                            checked={consentDecision === 'REVOKED'}
                            onChange={() => setConsentDecision('REVOKED')}
                          />
                          <span>Withdraw consent</span>
                        </label>
                      </div>
                    </fieldset>

                    <Input
                      label="Consent Policy Version"
                      value={consentVersion}
                      onChange={(e) => setConsentVersion(e.target.value)}
                    />
                  </div>

                  <div className="vs-field">
                    <label htmlFor={consentNotesId} className="vs-field__label">
                      <span>Paper Form Reference / Notes</span>
                      <span className="vs-field__required" aria-hidden="true">
                        {' '}
                        *
                      </span>
                    </label>
                    <textarea
                      id={consentNotesId}
                      className="vs-textarea"
                      rows={2}
                      placeholder="e.g. Signed annual paper consent slip #B-204 verified in office"
                      value={consentNotes}
                      onChange={(e) => {
                        setConsentNotes(e.target.value)
                        setConsentNotesError(null)
                      }}
                    />
                    {consentNotesError ? (
                      <p className="vs-field__error" role="alert">
                        {consentNotesError}
                      </p>
                    ) : null}
                  </div>

                  <div className="vs-row-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={submittingConsent}
                      loadingLabel="Saving..."
                      disabled={
                        busy || (isGrantBlockedByPersonalRevocation && consentDecision === 'GRANTED')
                      }
                    >
                      Save Paper Consent Record
                    </Button>
                  </div>
                </form>
              )}
            </section>

            <section className="vs-consent-panel" aria-label="Consent record history">
              <h3 className="vs-section-subheading">Consent History</h3>
              {!consentHistory || consentHistory.records.length === 0 ? (
                <p className="vs-muted">No consent decisions recorded for this student yet.</p>
              ) : (
                <div className="vs-table-scroll">
                  <table className="vs-table">
                    <thead>
                      <tr>
                        <th scope="col">When</th>
                        <th scope="col">Parent</th>
                        <th scope="col">Consent</th>
                        <th scope="col">Decision</th>
                        <th scope="col">Source</th>
                        <th scope="col">Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {consentHistory.records.map((rec) => {
                        const statusMeta = formatConsentStatusLabel(rec.status)
                        return (
                          <tr key={rec.id}>
                            <td className="vs-nowrap tabular-nums">
                              {formatDateTime(rec.created_at)}
                            </td>
                            <td>{parentNameById.get(rec.parent_id) ?? 'Linked parent'}</td>
                            <td>{formatConsentTypeLabel(rec.consent_type)}</td>
                            <td className="vs-nowrap">
                              <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
                            </td>
                            <td>{formatCaptureChannelLabel(rec.captured_via)}</td>
                            <td>{rec.notes ?? '—'}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </Modal>
  )
}
