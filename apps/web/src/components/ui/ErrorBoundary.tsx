// Root and route-level React error boundary preventing blank screen failures.

import { Component, type ReactNode } from 'react'
import { Alert } from './Alert'

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true }
  }

  componentDidCatch() {
    // Deliberately avoid printing component state or user payloads to console logs.
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="vs-boundary-fallback">
          <Alert
            variant="error"
            title="Unable to display this view"
            message="A rendering problem interrupted this page. Reloading usually restores your session safely."
            onRetry={() => {
              this.setState({ hasError: false })
            }}
            retryLabel="Reload view"
          />
        </div>
      )
    }

    return this.props.children
  }
}
