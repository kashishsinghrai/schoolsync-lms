// Calm empty state panel rendered when a list or report has zero matching records.

import type { ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

interface EmptyStateProps {
  icon?: IconName
  title: string
  description: string
  action?: ReactNode
}

export function EmptyState({
  icon = 'info',
  title,
  description,
  action,
}: EmptyStateProps) {
  return (
    <div className="vs-empty" role="status">
      <div className="vs-empty__icon-wrap">
        <Icon name={icon} size={24} />
      </div>
      <h3 className="vs-empty__title">{title}</h3>
      <p className="vs-empty__desc">{description}</p>
      {action ? <div className="vs-empty__action">{action}</div> : null}
    </div>
  )
}
