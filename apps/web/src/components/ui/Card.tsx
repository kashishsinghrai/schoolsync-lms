// Elevated surface card framed by crisp 1px #E7E5E4 borders per VidyaSetu tokens.

import type { ReactNode } from 'react'

interface CardProps {
  children: ReactNode
  className?: string
  ariaLabel?: string
}

export function Card({ children, className = '', ariaLabel }: CardProps) {
  return (
    <section aria-label={ariaLabel} className={`vs-card ${className}`.trim()}>
      {children}
    </section>
  )
}

export function CardHeader({
  title,
  subtitle,
  actions,
}: {
  title: string
  subtitle?: string
  actions?: ReactNode
}) {
  return (
    <header className="vs-card__header">
      <div>
        <h2 className="vs-card__title">{title}</h2>
        {subtitle ? <p className="vs-card__subtitle">{subtitle}</p> : null}
      </div>
      {actions ? <div className="vs-card__actions">{actions}</div> : null}
    </header>
  )
}

export function CardBody({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`vs-card__body ${className}`.trim()}>{children}</div>
}

export function CardFooter({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return <footer className={`vs-card__footer ${className}`.trim()}>{children}</footer>
}
