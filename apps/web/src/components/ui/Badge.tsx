// Status badge component always pairing semantic color dots/icons with explicit text.

import type { ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

export type BadgeVariant = 'success' | 'warning' | 'error' | 'neutral' | 'accent'

interface BadgeProps {
  variant?: BadgeVariant
  children: ReactNode
  numeric?: boolean
}

const VARIANT_ICON: Record<BadgeVariant, IconName | null> = {
  success: 'check',
  warning: 'warning',
  error: 'error',
  accent: 'info',
  neutral: null,
}

export function Badge({ variant = 'neutral', children, numeric = false }: BadgeProps) {
  const iconName = numeric ? null : VARIANT_ICON[variant]

  return (
    <span
      className={`vs-badge vs-badge--${variant}${numeric ? ' tabular-nums' : ''}`}
      role="status"
    >
      {iconName ? <Icon name={iconName} size={14} className="vs-badge__icon" /> : null}
      <span>{children}</span>
    </span>
  )
}
