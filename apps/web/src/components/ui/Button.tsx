// Accessible button primitive enforcing 44px minimum touch height and loading states.

import type { ButtonHTMLAttributes, ReactNode } from 'react'

export type ButtonVariant =
  | 'primary'
  | 'secondary'
  | 'outlinePrimary'
  | 'outlineDanger'
  | 'danger'
  | 'ghost'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  isLoading?: boolean
  loadingLabel?: string
  children: ReactNode
}

export function Button({
  variant = 'primary',
  isLoading = false,
  loadingLabel = 'Working...',
  disabled,
  type = 'button',
  className = '',
  children,
  ...rest
}: ButtonProps) {
  const isDisabled = Boolean(disabled || isLoading)

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={isLoading ? 'true' : undefined}
      className={`vs-btn vs-btn--${variant} ${className}`.trim()}
      {...rest}
    >
      {isLoading ? loadingLabel : children}
    </button>
  )
}
