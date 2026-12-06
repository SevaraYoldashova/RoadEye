import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { EmptyState } from '../components/ui'
import { useTitle } from '../hooks/useTitle'

export default function NotFound() {
  useTitle('Page not found')
  return (
    <div className="card mx-auto mt-10 max-w-lg">
      <EmptyState
        icon={<Compass className="h-5 w-5" aria-hidden />}
        title="Page not found"
        action={<Link to="/" className="btn-primary">Back to overview</Link>}
      >
        The page you are looking for does not exist or has moved.
      </EmptyState>
    </div>
  )
}
