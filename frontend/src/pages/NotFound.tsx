import { Link } from 'react-router-dom'
import { FullPageMessage } from '../components/FullPageMessage'
import { useDocumentTitle } from '../lib/hooks'

export function NotFound() {
  useDocumentTitle('Page not found')
  return (
    <main className="app-main">
      <FullPageMessage
        icon="⊘"
        heading="Page not found"
        action={
          <Link to="/menu" className="button">
            Go to the menu
          </Link>
        }
      >
        <p>We couldn&apos;t find that page.</p>
      </FullPageMessage>
    </main>
  )
}
