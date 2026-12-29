// Accessible modal dialog supporting Escape dismissal, backdrop click, and focus return.

import { useEffect, useId, useRef, type ReactNode } from 'react'
import { Button } from './Button'
import { Icon } from './Icon'

interface ModalProps {
  isOpen: boolean
  title: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
  className?: string
  closeOnEscape?: boolean
  closeOnBackdropClick?: boolean
}

export function Modal({
  isOpen,
  title,
  onClose,
  children,
  footer,
  className = '',
  closeOnEscape = true,
  closeOnBackdropClick = true,
}: ModalProps) {
  const titleId = useId()
  const dialogRef = useRef<HTMLDivElement>(null)
  const previousFocusRef = useRef<HTMLElement | null>(null)
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    if (!isOpen) {
      return
    }
    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null
    dialogRef.current?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && closeOnEscape) {
        event.preventDefault()
        onCloseRef.current()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      previousFocusRef.current?.focus()
    }
  }, [isOpen, closeOnEscape])

  if (!isOpen) {
    return null
  }

  return (
    <div
      className="vs-modal-backdrop"
      onClick={(event) => {
        if (closeOnBackdropClick && event.target === event.currentTarget) {
          onCloseRef.current()
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={`vs-modal ${className}`.trim()}
      >
        <header className="vs-modal__header">
          <h2 id={titleId} className="vs-modal__title">
            {title}
          </h2>
          <Button variant="ghost" aria-label="Close dialog" onClick={() => onCloseRef.current()}>
            <Icon name="close" size={18} />
          </Button>
        </header>
        <div className="vs-modal__body">{children}</div>
        {footer ? <footer className="vs-modal__footer">{footer}</footer> : null}
      </div>
    </div>
  )
}
