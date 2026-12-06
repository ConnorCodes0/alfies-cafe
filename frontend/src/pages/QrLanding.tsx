import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { FullPageMessage } from '../components/FullPageMessage'
import { Spinner } from '../components/Spinner'
import { useDocumentTitle } from '../lib/hooks'
import { useSession } from '../state/sessionContext'

type Failure = 'invalid' | 'network' | 'other'

/**
 * `/t/:qrRef` (FR1, FR2, UC-1, UC-2): turn the QR reference into a table session, then go
 * to the menu with `replace` so Back doesn't create the session again.
 */
export function QrLanding() {
  const { qrRef = '' } = useParams()
  const { start } = useSession()
  const navigate = useNavigate()
  const [failure, setFailure] = useState<Failure | null>(null)
  const [attempt, setAttempt] = useState(0)
  // React StrictMode runs effects twice in development: start each attempt only once.
  const started = useRef<string | null>(null)
  useDocumentTitle('Finding your table')

  useEffect(() => {
    const key = `${qrRef}#${attempt}`
    if (started.current === key) return
    started.current = key
    start(qrRef)
      .then(() => navigate('/menu', { replace: true }))
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 404) setFailure('invalid')
        else if (error instanceof ApiError && error.isNetworkError) setFailure('network')
        else setFailure('other')
      })
  }, [qrRef, attempt, start, navigate])

  const retry = () => {
    setFailure(null)
    setAttempt((value) => value + 1)
  }

  if (failure === 'invalid') {
    return (
      <main className="app-main">
        <FullPageMessage icon="⊘" heading="Table not recognised">
          <p>
            We couldn&apos;t recognise this table code. Please ask a member of staff, or order at
            the till.
          </p>
        </FullPageMessage>
      </main>
    )
  }
  if (failure) {
    return (
      <main className="app-main">
        <FullPageMessage
          icon={failure === 'network' ? '📶' : '✖'}
          heading={failure === 'network' ? "Can't connect" : 'Something went wrong'}
          action={
            <button type="button" className="button" onClick={retry}>
              Try again
            </button>
          }
        >
          <p>
            {failure === 'network'
              ? 'Check your signal and try again.'
              : 'Something went wrong. Please try again.'}
          </p>
        </FullPageMessage>
      </main>
    )
  }
  return (
    <main className="app-main">
      <section className="full-page-message" aria-busy="true">
        <h1>Alfie&apos;s Café</h1>
        <Spinner label="Finding your table…" />
      </section>
    </main>
  )
}
