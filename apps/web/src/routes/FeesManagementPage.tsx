// School Admin console for fee structures, student fee ledger, manual receipts, and payment reminders.

import { useEffect, useId, useState, type FormEvent } from 'react'
import {
  fetchAcademicYears,
  fetchSchoolClasses,
  fetchSections,
} from '../api/academicApi'
import { ApiError } from '../api/client'
import {
  createFeeStructure,
  fetchFeeStructures,
  fetchSchoolFeeLedger,
  fetchSchoolFeeReceipt,
  generateFeeInvoices,
  recordFeePayment,
  sendFeeReminder,
} from '../api/trustOpsApi'
import { useAuth } from '../auth/useAuth'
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
  Modal,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { AcademicYear, SchoolClass, SchoolSection } from '../types/academic'
import type {
  FeeCategory,
  FeeLedgerSummary,
  FeePaymentReceiptDetail,
  FeeStructureItem,
  InvoiceStatus,
  PaymentMode,
  StudentFeeInvoiceItem,
} from '../types/trustOps'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import {
  formatCalendarDate,
  formatCount,
  formatDateTime,
  formatFeeCategoryLabel,
  formatInvoiceStatusLabel,
  formatPaiseToInr,
  formatPaymentModeLabel,
  formatSchoolStatusLabel,
} from '../utils/labels'

type FeesTab = 'LEDGER' | 'STRUCTURES'

const PAGE_LIMIT = 20

const INVOICE_STATUS_FILTERS: readonly { value: '' | InvoiceStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'OVERDUE', label: 'Overdue' },
  { value: 'DUE_SOON', label: 'Due within 7 days' },
  { value: 'PARTIAL', label: 'Partial' },
  { value: 'PENDING', label: 'Pending' },
  { value: 'PAID', label: 'Paid' },
  { value: 'WAIVED', label: 'Waived' },
]

const FEE_CATEGORY_OPTIONS: readonly FeeCategory[] = [
  'TUITION',
  'LAB',
  'BUS',
  'EXAM',
  'OTHER',
]

const PAYMENT_MODE_OPTIONS: readonly PaymentMode[] = [
  'CASH',
  'UPI',
  'CARD',
  'BANK_TRANSFER',
]

function parseRupeesToPaise(rawRupees: string): number | null {
  const trimmed = rawRupees.trim()
  if (!trimmed) {
    return null
  }
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value <= 0) {
    return null
  }
  const paise = Math.round(value * 100)
  return paise > 0 ? paise : null
}

function formatPaiseAsInputValue(paise: number): string {
  const rupees = paise / 100
  return paise % 100 === 0 ? String(rupees) : rupees.toFixed(2)
}

interface CreateStructureModalProps {
  years: AcademicYear[]
  classes: SchoolClass[]
  defaultYearId: string
  onClose: () => void
  onCreated: (created: FeeStructureItem) => void
}

function CreateFeeStructureModal({
  years,
  classes,
  defaultYearId,
  onClose,
  onCreated,
}: CreateStructureModalProps) {
  const yearFieldId = useId()
  const classFieldId = useId()
  const categoryFieldId = useId()

  const [academicYearId, setAcademicYearId] = useState(defaultYearId)
  const [classId, setClassId] = useState('')
  const [title, setTitle] = useState('')
  const [category, setCategory] = useState<FeeCategory>('TUITION')
  const [amountRupees, setAmountRupees] = useState('')
  const [dueDate, setDueDate] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedTitle = title.trim()
    const amountPaise = parseRupeesToPaise(amountRupees)
    if (!academicYearId) {
      setErrorMessage('Select an academic year before adding a fee item.')
      return
    }
    if (trimmedTitle.length < 2) {
      setErrorMessage('Enter a clear fee item name (for example, Term 1 Tuition).')
      return
    }
    if (amountPaise === null) {
      setErrorMessage('Enter a positive fee amount in Rupees.')
      return
    }
    if (!dueDate) {
      setErrorMessage('Choose a due date.')
      return
    }

    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const created = await createFeeStructure({
        academic_year_id: academicYearId,
        class_id: classId || null,
        title: trimmedTitle,
        category,
        amount_paise: amountPaise,
        due_date: dueDate,
      })
      onCreated(created)
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not create fee item.'))
      setRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title="Add Fee Item"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="create-fee-structure-form"
            variant="primary"
            isLoading={submitting}
            loadingLabel="Saving..."
          >
            Save Fee Item
          </Button>
        </>
      }
    >
      <form id="create-fee-structure-form" className="vs-stack" onSubmit={handleSubmit}>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not save fee item"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-field">
          <label htmlFor={yearFieldId} className="vs-field__label">
            Academic Year *
          </label>
          <select
            id={yearFieldId}
            className="vs-input"
            value={academicYearId}
            onChange={(e) => setAcademicYearId(e.target.value)}
            required
          >
            <option value="">Select academic year</option>
            {years.map((yr) => (
              <option key={yr.id} value={yr.id}>
                {yr.name}
              </option>
            ))}
          </select>
        </div>

        <div className="vs-field">
          <label htmlFor={classFieldId} className="vs-field__label">
            Class Scope
          </label>
          <select
            id={classFieldId}
            className="vs-input"
            value={classId}
            onChange={(e) => setClassId(e.target.value)}
          >
            <option value="">All active classes</option>
            {classes.map((cls) => (
              <option key={cls.id} value={cls.id}>
                {cls.name}
              </option>
            ))}
          </select>
        </div>

        <Input
          label="Fee Title"
          required
          placeholder="Term 2 Tuition"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />

        <div className="vs-field">
          <label htmlFor={categoryFieldId} className="vs-field__label">
            Category *
          </label>
          <select
            id={categoryFieldId}
            className="vs-input"
            value={category}
            onChange={(e) => setCategory(e.target.value as FeeCategory)}
          >
            {FEE_CATEGORY_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {formatFeeCategoryLabel(opt)}
              </option>
            ))}
          </select>
        </div>

        <Input
          label="Amount (INR)"
          type="number"
          required
          step="0.01"
          min="1"
          placeholder="12000"
          hint="Stored as exact currency paise without rounding drift."
          value={amountRupees}
          onChange={(e) => setAmountRupees(e.target.value)}
        />

        <Input
          label="Due Date"
          type="date"
          required
          value={dueDate}
          onChange={(e) => setDueDate(e.target.value)}
        />
      </form>
    </Modal>
  )
}

interface GenerateInvoicesModalProps {
  structure: FeeStructureItem
  sections: SchoolSection[]
  onClose: () => void
  onGenerated: (createdCount: number, skippedCount: number) => void
}

function GenerateInvoicesModal({
  structure,
  sections,
  onClose,
  onGenerated,
}: GenerateInvoicesModalProps) {
  const sectionFieldId = useId()
  const eligibleSections = sections.filter(
    (sec) =>
      sec.academic_year_id === structure.academic_year_id &&
      (!structure.class_id || sec.class_id === structure.class_id),
  )

  const [sectionId, setSectionId] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  async function handleConfirm() {
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const res = await generateFeeInvoices(structure.id, sectionId || null)
      onGenerated(res.created_count, res.skipped_count)
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not generate invoices.'))
      setRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title="Generate Student Invoices"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            isLoading={submitting}
            loadingLabel="Generating..."
            onClick={() => void handleConfirm()}
          >
            Generate Invoices
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        {errorMessage ? (
          <Alert
            variant="error"
            title="Invoice generation failed"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <p className="vs-body-text">
          Create due invoices for <strong>{structure.title}</strong> (
          <span className="tabular-nums">{formatPaiseToInr(structure.amount_paise)}</span> due{' '}
          {formatCalendarDate(structure.due_date)}). Students who already have an invoice for
          this fee item are skipped automatically.
        </p>

        <div className="vs-field">
          <label htmlFor={sectionFieldId} className="vs-field__label">
            Target Section
          </label>
          <select
            id={sectionFieldId}
            className="vs-input"
            value={sectionId}
            onChange={(e) => setSectionId(e.target.value)}
          >
            <option value="">
              {structure.class_name
                ? `All sections in ${structure.class_name}`
                : 'All active students in academic year'}
            </option>
            {eligibleSections.map((sec) => (
              <option key={sec.id} value={sec.id}>
                {sec.class_name} — Section {sec.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </Modal>
  )
}

interface RecordPaymentModalProps {
  invoice: StudentFeeInvoiceItem
  onClose: () => void
  onRecorded: (invoice: StudentFeeInvoiceItem, paymentId: string, receiptNo: string) => void
}

function RecordPaymentModal({ invoice, onClose, onRecorded }: RecordPaymentModalProps) {
  const modeFieldId = useId()
  const [clientRequestId] = useState(() => crypto.randomUUID())
  const [amountRupees, setAmountRupees] = useState(() =>
    formatPaiseAsInputValue(invoice.balance_paise),
  )
  const [paymentMode, setPaymentMode] = useState<PaymentMode>('UPI')
  const [externalReference, setExternalReference] = useState('')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const amountPaise = parseRupeesToPaise(amountRupees)
    if (amountPaise === null) {
      setErrorMessage('Enter a valid payment amount in Rupees.')
      return
    }

    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const res = await recordFeePayment(invoice.id, {
        amount_paise: amountPaise,
        payment_mode: paymentMode,
        external_reference: externalReference.trim() || null,
        notes: notes.trim() || null,
        expected_version: invoice.version,
        client_request_id: clientRequestId,
      })
      onRecorded(res.invoice, res.payment.id, res.payment.receipt_number)
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not record fee payment.'))
      setRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title="Record Offline Payment"
      onClose={onClose}
      closeOnBackdropClick={false}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="record-fee-payment-form"
            variant="primary"
            isLoading={submitting}
            loadingLabel="Recording receipt..."
          >
            Issue Receipt
          </Button>
        </>
      }
    >
      <form id="record-fee-payment-form" className="vs-stack" onSubmit={handleSubmit}>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Payment not recorded"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-card vs-card--subtle">
          <div className="vs-cell-stack">
            <span className="vs-cell-primary">
              {invoice.student_name}
              {invoice.admission_number ? ` · Adm ${invoice.admission_number}` : ''}
            </span>
            <span className="vs-cell-sub">
              {invoice.title} · Remaining balance:{' '}
              <strong className="tabular-nums">{formatPaiseToInr(invoice.balance_paise)}</strong>
            </span>
          </div>
        </div>

        <Input
          label="Amount Received (INR)"
          type="number"
          required
          step="0.01"
          min="1"
          value={amountRupees}
          onChange={(e) => setAmountRupees(e.target.value)}
        />

        <div className="vs-field">
          <label htmlFor={modeFieldId} className="vs-field__label">
            Payment Mode *
          </label>
          <select
            id={modeFieldId}
            className="vs-input"
            value={paymentMode}
            onChange={(e) => setPaymentMode(e.target.value as PaymentMode)}
          >
            {PAYMENT_MODE_OPTIONS.map((mode) => (
              <option key={mode} value={mode}>
                {formatPaymentModeLabel(mode)}
              </option>
            ))}
          </select>
        </div>

        <Input
          label="Reference / UTR / Slip Number"
          placeholder="Optional transaction reference"
          value={externalReference}
          onChange={(e) => setExternalReference(e.target.value)}
        />

        <Input
          label="Office Note"
          placeholder="Optional note printed on school ledger"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </form>
    </Modal>
  )
}

interface ReceiptModalProps {
  paymentId: string
  onClose: () => void
}

function FeeReceiptModal({ paymentId, onClose }: ReceiptModalProps) {
  const [receipt, setReceipt] = useState<FeePaymentReceiptDetail | null>(null)
  const [loadedPaymentId, setLoadedPaymentId] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const loading = loadedPaymentId !== paymentId

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetchSchoolFeeReceipt(paymentId, controller.signal)
      .then((res) => {
        if (!active) {
          return
        }
        setReceipt(res)
        setErrorMessage(null)
        setRequestId(null)
        setLoadedPaymentId(paymentId)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setErrorMessage(formatAcademicErrorMessage(err, 'Could not load receipt.'))
        setRequestId(err instanceof ApiError ? err.requestId : null)
        setLoadedPaymentId(paymentId)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [paymentId])

  return (
    <Modal
      isOpen
      title={receipt ? `Fee Receipt · ${receipt.receipt_number}` : 'Fee Receipt'}
      onClose={onClose}
      footer={
        <>
          {receipt ? (
            <Button variant="secondary" onClick={() => window.print()}>
              Print Receipt
            </Button>
          ) : null}
          <Button variant="primary" onClick={onClose}>
            Done
          </Button>
        </>
      }
    >
      {loading ? (
        <Skeleton lines={5} label="Loading official fee receipt" />
      ) : errorMessage ? (
        <Alert
          variant="error"
          title="Could not open receipt"
          message={errorMessage}
          requestId={requestId}
        />
      ) : receipt ? (
        <div className="vs-stack">
          <div className="vs-card vs-card--subtle">
            <div className="vs-cell-stack">
              <span className="vs-cell-primary">
                {receipt.school_name} ({receipt.school_code})
              </span>
              <span className="vs-cell-sub tabular-nums">
                Receipt {receipt.receipt_number} · Paid {formatDateTime(receipt.paid_at)}
              </span>
            </div>
          </div>

          <dl className="vs-detail-list">
            <div>
              <dt>Student</dt>
              <dd>
                {receipt.student_name}
                {receipt.admission_number ? ` (${receipt.admission_number})` : ''}
              </dd>
            </div>
            <div>
              <dt>Class</dt>
              <dd>
                {receipt.class_name
                  ? `${receipt.class_name}${receipt.section_name ? ` — ${receipt.section_name}` : ''}`
                  : '—'}
              </dd>
            </div>
            <div>
              <dt>Fee Item</dt>
              <dd>
                {receipt.invoice_title} ({formatFeeCategoryLabel(receipt.category)})
              </dd>
            </div>
            <div>
              <dt>Amount Paid</dt>
              <dd className="tabular-nums">
                <strong>{formatPaiseToInr(receipt.amount_paise)}</strong> via{' '}
                {formatPaymentModeLabel(receipt.payment_mode)}
              </dd>
            </div>
            <div>
              <dt>Invoice Total / Balance Due</dt>
              <dd className="tabular-nums">
                {formatPaiseToInr(receipt.invoice_total_paise)} total ·{' '}
                {formatPaiseToInr(receipt.balance_paise)} balance
              </dd>
            </div>
            {receipt.external_reference ? (
              <div>
                <dt>Reference</dt>
                <dd>{receipt.external_reference}</dd>
              </div>
            ) : null}
            {receipt.notes ? (
              <div>
                <dt>Office Note</dt>
                <dd>{receipt.notes}</dd>
              </div>
            ) : null}
            <div>
              <dt>Recorded By</dt>
              <dd>{receipt.recorded_by_name}</dd>
            </div>
          </dl>
        </div>
      ) : null}
    </Modal>
  )
}

export default function FeesManagementPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const searchInputId = useId()
  const statusFilterId = useId()
  const yearFilterId = useId()

  const [activeTab, setActiveTab] = useState<FeesTab>('LEDGER')
  const [selectedYearId, setSelectedYearId] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | InvoiceStatus>('')
  const [draftSearch, setDraftSearch] = useState('')
  const [committedSearch, setCommittedSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)

  const [years, setYears] = useState<AcademicYear[]>([])
  const [classes, setClasses] = useState<SchoolClass[]>([])
  const [sections, setSections] = useState<SchoolSection[]>([])

  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionRequestId, setActionRequestId] = useState<string | null>(null)
  const [remindingInvoiceId, setRemindingInvoiceId] = useState<string | null>(null)

  const [createOpen, setCreateOpen] = useState(false)
  const [generateTarget, setGenerateTarget] = useState<FeeStructureItem | null>(null)
  const [paymentTarget, setPaymentTarget] = useState<StudentFeeInvoiceItem | null>(null)
  const [receiptPaymentId, setReceiptPaymentId] = useState<string | null>(null)

  const [ledgerState, setLedgerState] = useState<{
    loadedKey: string | null
    summary: FeeLedgerSummary | null
    items: StudentFeeInvoiceItem[]
    total: number
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    summary: null,
    items: [],
    total: 0,
    error: null,
    requestId: null,
  })

  const [structuresState, setStructuresState] = useState<{
    loadedKey: string | null
    items: FeeStructureItem[]
    total: number
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    items: [],
    total: 0,
    error: null,
    requestId: null,
  })

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal }),
      fetchSchoolClasses({ limit: 100, offset: 0, signal: controller.signal }),
      fetchSections({ limit: 100, offset: 0, signal: controller.signal }),
    ])
      .then(([yearsRes, classesRes, sectionsRes]) => {
        if (!active) {
          return
        }
        setYears(yearsRes.items)
        setClasses(classesRes.items)
        setSections(sectionsRes.items)
      })
      .catch(() => {
        // Primary data cards surface any connection error directly.
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [isApproved])

  const currentYear = years.find((yr) => yr.is_current) ?? years[0]
  const ledgerKey = isApproved
    ? `ledger:${selectedYearId}:${statusFilter}:${committedSearch}:${offset}:${reloadTick}`
    : null
  const structuresKey =
    isApproved && activeTab === 'STRUCTURES'
      ? `structures:${selectedYearId}:${offset}:${reloadTick}`
      : null

  useEffect(() => {
    if (!ledgerKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSchoolFeeLedger({
      academicYearId: selectedYearId || undefined,
      status: statusFilter || undefined,
      search: committedSearch || undefined,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setLedgerState({
          loadedKey: ledgerKey,
          summary: res.summary,
          items: res.items,
          total: res.total,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setLedgerState((prev) => ({
          ...prev,
          loadedKey: ledgerKey,
          error: formatAcademicErrorMessage(err, 'Could not load student fee ledger.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [ledgerKey, selectedYearId, statusFilter, committedSearch, offset])

  useEffect(() => {
    if (!structuresKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchFeeStructures({
      academicYearId: selectedYearId || undefined,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setStructuresState({
          loadedKey: structuresKey,
          items: res.items,
          total: res.total,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setStructuresState((prev) => ({
          ...prev,
          loadedKey: structuresKey,
          error: formatAcademicErrorMessage(err, 'Could not load fee items.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [structuresKey, selectedYearId, offset])

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${schoolStatusMeta.label.toLowerCase()}. Fee management unlocks once your school registration is approved.`}
      />
    )
  }

  const loading =
    activeTab === 'LEDGER'
      ? Boolean(ledgerKey) && ledgerState.loadedKey !== ledgerKey
      : Boolean(structuresKey) && structuresState.loadedKey !== structuresKey

  const activeError = activeTab === 'LEDGER' ? ledgerState.error : structuresState.error
  const activeRequestId =
    activeTab === 'LEDGER' ? ledgerState.requestId : structuresState.requestId
  const activeTotal = activeTab === 'LEDGER' ? ledgerState.total : structuresState.total
  const activeCount =
    activeTab === 'LEDGER' ? ledgerState.items.length : structuresState.items.length

  function handleTabChange(nextTab: FeesTab) {
    if (nextTab === activeTab) {
      return
    }
    setActiveTab(nextTab)
    setOffset(0)
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCommittedSearch(draftSearch.trim())
    setOffset(0)
  }

  function handleResetFilters() {
    setSelectedYearId('')
    setStatusFilter('')
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
  }

  async function handleRemind(invoice: StudentFeeInvoiceItem) {
    setRemindingInvoiceId(invoice.id)
    setActionError(null)
    setActionRequestId(null)
    setBannerMessage(null)
    try {
      await sendFeeReminder(invoice.id)
      setBannerMessage(`Fee reminder logged for ${invoice.student_name} (${invoice.title}).`)
      setReloadTick((prev) => prev + 1)
    } catch (err: unknown) {
      setActionError(formatAcademicErrorMessage(err, 'Could not send fee reminder.'))
      setActionRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setRemindingInvoiceId(null)
    }
  }

  const ledgerColumns: readonly TableColumn<StudentFeeInvoiceItem>[] = [
    {
      key: 'student',
      header: 'Student',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.student_name}</span>
          <span className="vs-cell-sub">
            {row.admission_number ? `Adm ${row.admission_number}` : 'Student'}
            {row.class_name
              ? ` · ${row.class_name}${row.section_name ? ` — ${row.section_name}` : ''}`
              : ''}
          </span>
        </div>
      ),
    },
    {
      key: 'fee',
      header: 'Fee Item',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">{formatFeeCategoryLabel(row.category)}</span>
        </div>
      ),
    },
    {
      key: 'amounts',
      header: 'Billed / Balance',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary tabular-nums">
            {formatPaiseToInr(row.balance_paise)} due
          </span>
          <span className="vs-cell-sub tabular-nums">
            {formatPaiseToInr(row.paid_paise)} paid of {formatPaiseToInr(row.amount_paise)}
          </span>
        </div>
      ),
    },
    {
      key: 'due_date',
      header: 'Due Date',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="tabular-nums">{formatCalendarDate(row.due_date)}</span>
          {row.last_reminded_at ? (
            <span className="vs-cell-sub">
              Reminded {formatDateTime(row.last_reminded_at)}
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatInvoiceStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => {
        const latestPayment = row.payments[0]
        return (
          <div className="vs-row-actions">
            {row.balance_paise > 0 && row.status !== 'WAIVED' ? (
              <>
                <Button variant="outlinePrimary" onClick={() => setPaymentTarget(row)}>
                  Record Payment
                </Button>
                <Button
                  variant="secondary"
                  disabled={remindingInvoiceId === row.id}
                  onClick={() => void handleRemind(row)}
                >
                  {remindingInvoiceId === row.id ? 'Sending...' : 'Remind'}
                </Button>
              </>
            ) : null}
            {latestPayment ? (
              <Button
                variant="secondary"
                onClick={() => setReceiptPaymentId(latestPayment.id)}
              >
                Receipt
              </Button>
            ) : null}
          </div>
        )
      },
    },
  ]

  const structureColumns: readonly TableColumn<FeeStructureItem>[] = [
    {
      key: 'title',
      header: 'Fee Item & Category',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">{formatFeeCategoryLabel(row.category)}</span>
        </div>
      ),
    },
    {
      key: 'scope',
      header: 'Academic Year & Class',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.class_name ?? 'All classes'}</span>
          <span className="vs-cell-sub">{row.academic_year_name}</span>
        </div>
      ),
    },
    {
      key: 'amount',
      header: 'Amount',
      noWrap: true,
      render: (row) => (
        <span className="vs-cell-primary tabular-nums">
          {formatPaiseToInr(row.amount_paise)}
        </span>
      ),
    },
    {
      key: 'due_date',
      header: 'Due Date',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">{formatCalendarDate(row.due_date)}</span>
      ),
    },
    {
      key: 'invoices',
      header: 'Invoices Issued',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">{formatCount(row.invoice_count, 'invoice')}</span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <Button variant="outlinePrimary" onClick={() => setGenerateTarget(row)}>
          Generate Invoices
        </Button>
      ),
    },
  ]

  const summary = ledgerState.summary
  const rangeStart = activeTotal === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + activeCount, activeTotal)
  const hasPrev = offset > 0
  const hasNext = offset + PAGE_LIMIT < activeTotal

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Updated" message={bannerMessage} />
      ) : null}

      {actionError ? (
        <Alert
          variant="error"
          title="Action could not finish"
          message={actionError}
          requestId={actionRequestId}
        />
      ) : null}

      {activeError ? (
        <Alert
          variant="error"
          title="Could not load fee records"
          message={activeError}
          requestId={activeRequestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      {summary ? (
        <section className="vs-kpi-grid" aria-label="School fee collection summary">
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Collected</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="receipt" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {formatPaiseToInr(summary.total_collected_paise)}
            </p>
            <p className="vs-kpi-card__hint tabular-nums">
              {summary.paid_count} of {summary.total_invoices} paid in full
            </p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Due Within 7 Days</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--warning">
                <Icon name="calendar" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {formatPaiseToInr(summary.due_within_7_days_paise)}
            </p>
            <p className="vs-kpi-card__hint">Upcoming payment window</p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Overdue Balance</p>
              <span
                className={`vs-kpi-card__icon ${
                  summary.overdue_count > 0 ? 'vs-kpi-icon--error' : 'vs-kpi-icon--neutral'
                }`}
              >
                <Icon name="warning" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {formatPaiseToInr(summary.overdue_balance_paise)}
            </p>
            <p className="vs-kpi-card__hint tabular-nums">
              {formatCount(summary.overdue_count, 'overdue invoice')}
            </p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Total Billed</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--primary">
                <Icon name="receipt" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {formatPaiseToInr(summary.total_billed_paise)}
            </p>
            <p className="vs-kpi-card__hint">Across filtered invoices</p>
          </div>
        </section>
      ) : null}

      <Card>
        <CardHeader
          title="Fees & Offline Receipts"
          subtitle="Create fee items, generate student invoices, record Cash, UPI, or Card receipts, and send fee reminders."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                isLoading={loading}
                loadingLabel="Refreshing..."
                onClick={() => setReloadTick((prev) => prev + 1)}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              <Button variant="primary" onClick={() => setCreateOpen(true)}>
                <Icon name="plus" size={16} />
                <span>Add Fee Item</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-bar">
              <div className="vs-filter-pills" role="tablist" aria-label="Fee console sections">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'LEDGER'}
                  className={`vs-tab-btn${activeTab === 'LEDGER' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => handleTabChange('LEDGER')}
                >
                  Student Fee Ledger
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'STRUCTURES'}
                  className={`vs-tab-btn${activeTab === 'STRUCTURES' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => handleTabChange('STRUCTURES')}
                >
                  Fee Structures & Billing
                </button>
              </div>
            </div>

            <form className="vs-filter-form" onSubmit={handleSearchSubmit}>
              {activeTab === 'LEDGER' ? (
                <div className="vs-field">
                  <label htmlFor={searchInputId} className="vs-label">
                    Search Student or Fee
                  </label>
                  <input
                    id={searchInputId}
                    type="search"
                    className="vs-input"
                    placeholder="Name, admission no., or fee..."
                    value={draftSearch}
                    onChange={(e) => setDraftSearch(e.target.value)}
                  />
                </div>
              ) : null}

              <div className="vs-field">
                <label htmlFor={yearFilterId} className="vs-label">
                  Academic Year
                </label>
                <select
                  id={yearFilterId}
                  className="vs-input"
                  value={selectedYearId}
                  onChange={(e) => {
                    setSelectedYearId(e.target.value)
                    setOffset(0)
                  }}
                >
                  <option value="">All academic years</option>
                  {years.map((yr) => (
                    <option key={yr.id} value={yr.id}>
                      {yr.name}
                    </option>
                  ))}
                </select>
              </div>

              {activeTab === 'LEDGER' ? (
                <div className="vs-field">
                  <label htmlFor={statusFilterId} className="vs-label">
                    Invoice Status
                  </label>
                  <select
                    id={statusFilterId}
                    className="vs-input"
                    value={statusFilter}
                    onChange={(e) => {
                      setStatusFilter(e.target.value as '' | InvoiceStatus)
                      setOffset(0)
                    }}
                  >
                    {INVOICE_STATUS_FILTERS.map((opt) => (
                      <option key={opt.label} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div className="vs-row-actions">
                {activeTab === 'LEDGER' ? (
                  <Button type="submit" variant="primary">
                    <Icon name="search" size={16} />
                    <span>Filter</span>
                  </Button>
                ) : null}
                <Button type="button" variant="secondary" onClick={handleResetFilters}>
                  Reset
                </Button>
              </div>
            </form>

            {loading ? (
              <Skeleton lines={5} label="Loading fee records" />
            ) : activeTab === 'LEDGER' ? (
              ledgerState.items.length === 0 ? (
                <EmptyState
                  icon="receipt"
                  title="No student fee invoices yet"
                  description="Add a fee item and generate invoices to track due dates and issue Cash, UPI, or Card receipts."
                  action={
                    <Button variant="primary" onClick={() => setCreateOpen(true)}>
                      Add Fee Item
                    </Button>
                  }
                />
              ) : (
                <Table
                  caption="School student fee ledger"
                  columns={ledgerColumns}
                  rows={ledgerState.items}
                  getRowKey={(row) => row.id}
                />
              )
            ) : structuresState.items.length === 0 ? (
              <EmptyState
                icon="receipt"
                title="No fee items configured yet"
                description="Define tuition, lab, transport, or exam fees to bill active students cleanly."
                action={
                  <Button variant="primary" onClick={() => setCreateOpen(true)}>
                    Add Fee Item
                  </Button>
                }
              />
            ) : (
              <Table
                caption="Configured fee items"
                columns={structureColumns}
                rows={structuresState.items}
                getRowKey={(row) => row.id}
              />
            )}

            <div className="vs-pagination">
              <span className="vs-cell-sub tabular-nums">
                {activeTotal === 0
                  ? 'No matching records'
                  : `Showing ${rangeStart}–${rangeEnd} of ${activeTotal}`}
              </span>
              <div className="vs-row-actions">
                <Button
                  variant="secondary"
                  disabled={!hasPrev || loading}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_LIMIT))}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  disabled={!hasNext || loading}
                  onClick={() => setOffset((prev) => prev + PAGE_LIMIT)}
                >
                  Next
                </Button>
              </div>
            </div>
          </div>
        </CardBody>
      </Card>

      {createOpen ? (
        <CreateFeeStructureModal
          key={`create-fee-${selectedYearId || currentYear?.id || 'none'}`}
          years={years}
          classes={classes}
          defaultYearId={selectedYearId || currentYear?.id || ''}
          onClose={() => setCreateOpen(false)}
          onCreated={(created) => {
            setCreateOpen(false)
            setBannerMessage(
              `Fee item "${created.title}" (${formatPaiseToInr(created.amount_paise)}) created.`,
            )
            setActiveTab('STRUCTURES')
            setOffset(0)
            setReloadTick((prev) => prev + 1)
          }}
        />
      ) : null}

      {generateTarget ? (
        <GenerateInvoicesModal
          key={`gen-${generateTarget.id}`}
          structure={generateTarget}
          sections={sections}
          onClose={() => setGenerateTarget(null)}
          onGenerated={(createdCount, skippedCount) => {
            const title = generateTarget.title
            setGenerateTarget(null)
            setBannerMessage(
              `Generated ${formatCount(createdCount, 'invoice')} for ${title}` +
                (skippedCount > 0 ? ` (${skippedCount} already billed skipped).` : '.'),
            )
            setActiveTab('LEDGER')
            setOffset(0)
            setReloadTick((prev) => prev + 1)
          }}
        />
      ) : null}

      {paymentTarget ? (
        <RecordPaymentModal
          key={`pay-${paymentTarget.id}-${paymentTarget.version}`}
          invoice={paymentTarget}
          onClose={() => setPaymentTarget(null)}
          onRecorded={(updatedInvoice, paymentId, receiptNo) => {
            setPaymentTarget(null)
            setBannerMessage(
              `Receipt ${receiptNo} issued for ${updatedInvoice.student_name}.`,
            )
            setReceiptPaymentId(paymentId)
            setReloadTick((prev) => prev + 1)
          }}
        />
      ) : null}

      {receiptPaymentId ? (
        <FeeReceiptModal
          key={`receipt-${receiptPaymentId}`}
          paymentId={receiptPaymentId}
          onClose={() => setReceiptPaymentId(null)}
        />
      ) : null}
    </div>
  )
}
