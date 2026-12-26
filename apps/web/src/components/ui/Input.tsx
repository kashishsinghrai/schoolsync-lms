// Label-bound text input associating hint text and validation errors cleanly for screen readers.

import { useId, type InputHTMLAttributes } from 'react'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  hint?: string
  error?: string
}

export function Input({
  label,
  hint,
  error,
  id,
  className = '',
  required,
  ...rest
}: InputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const hintId = hint ? `${inputId}-hint` : undefined
  const errorId = error ? `${inputId}-error` : undefined
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined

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
        required={required}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy}
        className={`vs-input ${error ? 'vs-input--error' : ''} ${className}`.trim()}
        {...rest}
      />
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
