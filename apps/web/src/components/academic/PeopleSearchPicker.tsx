// Reusable searchable person picker list so admins select people by name/code rather than IDs.

import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { ApiError } from '../../api/client'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { Alert, Badge, Button, Icon, Skeleton, type BadgeVariant } from '../ui'

export interface PickerOption {
  id: string
  primaryLabel: string
  secondaryLabel: string
  badgeLabel?: string
  badgeVariant?: BadgeVariant
  disabled?: boolean
  disabledReason?: string
}

interface PeopleSearchPickerProps {
  label: string
  searchPlaceholder: string
  emptyMessage: string
  selectedId: string
  onSelect: (id: string) => void
  loadOptions: (query: string, signal: AbortSignal) => Promise<PickerOption[]>
  errorId?: string
  requiredError?: string | null
}

export function PeopleSearchPicker({
  label,
  searchPlaceholder,
  emptyMessage,
  selectedId,
  onSelect,
  loadOptions,
  errorId,
  requiredError,
}: PeopleSearchPickerProps) {
  const searchInputId = useId()
  const [draftQuery, setDraftQuery] = useState('')
  const [committedQuery, setCommittedQuery] = useState('')
  const [options, setOptions] = useState<PickerOption[]>([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    loadOptions(committedQuery, controller.signal)
      .then((items) => {
        if (!active) {
          return
        }
        setOptions(items)
        setErrorMessage(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setErrorMessage(formatAcademicErrorMessage(err))
        } else {
          setErrorMessage('Could not load directory choices right now.')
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
  }, [committedQuery, loadOptions, reloadTick])

  function triggerSearch() {
    setLoading(true)
    setErrorMessage(null)
    setCommittedQuery(draftQuery.trim())
    setReloadTick((prev) => prev + 1)
  }

  function handleClear() {
    setDraftQuery('')
    setLoading(true)
    setErrorMessage(null)
    setCommittedQuery('')
    setReloadTick((prev) => prev + 1)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter') {
      event.preventDefault()
      triggerSearch()
    }
  }

  const selectedOption = options.find((opt) => opt.id === selectedId) ?? null

  return (
    <div className="vs-field">
      <label htmlFor={searchInputId} className="vs-field__label">
        <span>{label}</span>
        <span className="vs-field__required" aria-hidden="true">
          {' '}
          *
        </span>
      </label>

      <div className="vs-picker-search">
        <div className="vs-search-input-wrap vs-picker-search__input">
          <Icon name="search" size={16} className="vs-search-icon" />
          <input
            id={searchInputId}
            type="search"
            className="vs-search-input"
            placeholder={searchPlaceholder}
            value={draftQuery}
            onChange={(e) => setDraftQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            aria-describedby={requiredError && errorId ? errorId : undefined}
          />
        </div>
        <Button type="button" variant="secondary" onClick={triggerSearch}>
          Search
        </Button>
        {committedQuery || draftQuery ? (
          <Button type="button" variant="ghost" onClick={handleClear}>
            Clear
          </Button>
        ) : null}
      </div>

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load list"
          message={errorMessage}
          onRetry={triggerSearch}
        />
      ) : loading ? (
        <div className="vs-picker-list" aria-busy="true">
          <Skeleton lines={3} label={`Loading ${label.toLowerCase()}`} />
        </div>
      ) : options.length === 0 ? (
        <div className="vs-picker-empty">
          <p className="vs-muted">{emptyMessage}</p>
        </div>
      ) : (
        <div className="vs-picker-list" role="listbox" aria-label={label}>
          {options.map((opt) => {
            const isSelected = selectedId === opt.id
            return (
              <button
                key={opt.id}
                type="button"
                role="option"
                aria-selected={isSelected}
                disabled={opt.disabled}
                className={`vs-picker-item${isSelected ? ' vs-picker-item--selected' : ''}`}
                onClick={() => onSelect(opt.id)}
              >
                <div className="vs-picker-item__main">
                  <span className="vs-cell-primary">{opt.primaryLabel}</span>
                  <span className="vs-cell-sub">{opt.secondaryLabel}</span>
                  {opt.disabled && opt.disabledReason ? (
                    <span className="vs-cell-sub">{opt.disabledReason}</span>
                  ) : null}
                </div>
                {opt.badgeLabel ? (
                  <Badge variant={opt.badgeVariant ?? 'neutral'}>{opt.badgeLabel}</Badge>
                ) : isSelected ? (
                  <Badge variant="accent">Selected</Badge>
                ) : null}
              </button>
            )
          })}
        </div>
      )}

      {selectedOption ? (
        <p className="vs-field__hint">Selected: {selectedOption.primaryLabel}</p>
      ) : null}
      {requiredError ? (
        <p id={errorId} className="vs-field__error" role="alert">
          {requiredError}
        </p>
      ) : null}
    </div>
  )
}
