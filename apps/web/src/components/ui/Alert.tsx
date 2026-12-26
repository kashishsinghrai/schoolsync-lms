// Status and error callout rendering safe user messages, optional request_id, and retry action.

import { Button } from './Button'
import { Icon, type IconName } from './Icon'

export type AlertVariant = 'error' | 'warning' | 'success' | 'info'

interface AlertProps {
  variant?: AlertVariant
  title: string
  message: string
  requestId?: string | null
  onRetry?: () => void
  retryLabel?: string
}

const ALERT_ICON: Record<AlertVariant, IconName> = {
  error: 'error',
  warning: 'warning',
  success: 'check',
  info: 'info',
}

export function Alert({
  variant = 'info',
  title,
  message,
  requestId,
  onRetry,
  retryLabel = 'Try again',
}: AlertProps) {
  const liveRole = variant === 'error' || variant === 'warning' ? 'alert' : 'status'

  return (
    <div className={`vs-alert vs-alert--${variant}`} role={liveRole}>
      <Icon name={ALERT_ICON[variant]} size={20} className="vs-alert__icon" />
      <div className="vs-alert__content">
        <p className="vs-alert__title">{title}</p>
        <p className="vs-alert__message">{message}</p>
        {requestId ? (
          <p className="vs-alert__trace">Reference ID: {requestId}</p>
        ) : null}
      </div>
      {onRetry ? (
        <Button variant="secondary" onClick={onRetry}>
          {retryLabel}
        </Button>
      ) : null}
    </div>
  )
}
