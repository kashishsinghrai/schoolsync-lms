// Label-bound text input associating hint text, readable date previews, and errors cleanly.

import { useId, type InputHTMLAttributes } from 'react'
import { formatCalendarDate } from '../../utils/labels'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  hint?: string
  error?: string
  datePreview?: string | null
}

export function Input({
  label,
  hint,
  error,
  datePreview,
  id,
  className = '',
  required,
  type,
  value,
  ...rest
}: InputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const formattedDate =
    type === 'date' && typeof value === 'string' && value.trim()
      ? formatCalendarDate(value)
      : '—'
  const resolvedDatePreview =
    type === 'date' && formattedDate !== '—'
      ? datePreview ?? `Chosen date: ${formattedDate}`
      : null
  const previewId = resolvedDatePreview ? `${inputId}-date-preview` : undefined
  const hintId = hint ? `${inputId}-hint` : undefined
  const errorId = error ? `${inputId}-error` : undefined
  const describedBy = [previewId, hintId, errorId].filter(Boolean).join(' ') || undefined

  return (
    <div className="vs-field">
      <label htmlFor={inputId} className="vs-field__label">
        <span>{label}</span>
        {required ? (
          <span className="vs-field__required" aria-hidden="true">
            {' '}
            *
          </span>
        ) : null}
      </label>
      <input
        id={inputId}
        type={type}
        value={value}
        required={required}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy}
        className={`vs-input ${error ? 'vs-input--error' : ''} ${className}`.trim()}
        {...rest}
      />
      {resolvedDatePreview ? (
        <p id={previewId} className="vs-field__hint vs-date-preview">
          {resolvedDatePreview}
        </p>
      ) : null}
      {hint ? (
        <p id={hintId} className="vs-field__hint">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="vs-field__error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}
