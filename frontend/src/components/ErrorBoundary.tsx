import { Component, type ErrorInfo, type ReactNode } from 'react'
import { ErrorCard } from './ui'

interface Props {
  children: ReactNode
  /** changing this key resets the boundary (e.g. on route change) */
  resetKey?: string
}
interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }
  static getDerivedStateFromError(error: Error): State {
    return { error }
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    // Surface in the browser console for debugging; not shown as fabricated UI.
    console.error('UI error boundary caught', error, info.componentStack)
  }
  componentDidUpdate(prev: Props) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null })
  }
  render() {
    if (this.state.error) {
      return (
        <div className="mx-auto max-w-xl p-6">
          <ErrorCard
            title="Something went wrong on this page"
            error={this.state.error}
            onRetry={() => this.setState({ error: null })}
          />
        </div>
      )
    }
    return this.props.children
  }
}
