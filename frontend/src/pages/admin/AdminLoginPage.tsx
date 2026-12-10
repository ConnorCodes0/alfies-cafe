import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, errorMessage } from '../../api/client'
import { Banner } from '../../components/Banner'
import { Spinner } from '../../components/Spinner'
import { formatCountdown } from '../../lib/format'
import { useDocumentTitle } from '../../lib/hooks'
import { useAdminAuth, type AdminLoginReason } from '../../state/adminAuthContext'

export const INVALID_LOGIN_TEXT = 'Username or password is incorrect'
export const SESSION_ENDED_TEXT = 'Your session has ended, please log in again'
export const LOGGED_OUT_TEXT = "You've logged out"

const REASON_TEXT: Record<AdminLoginReason, string> = {
  expired: SESSION_ENDED_TEXT,
  logged_out: LOGGED_OUT_TEXT,
}

interface LocationState {
  reason?: AdminLoginReason | null
  from?: string
}

type FieldErrors = Partial<Record<'username' | 'password', string>>

/** `/admin/login` (FR18, NFR7, UC-11, client Q10, ui-design §7.1). */
export function AdminLoginPage() {
  const { status, reason: contextReason, login } = useAdminAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const state = (location.state ?? {}) as LocationState
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [error, setError] = useState<string | null>(null)
  const [retryIn, setRetryIn] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [notice, setNotice] = useState<AdminLoginReason | null>(
    () => state.reason ?? contextReason ?? null,
  )
  const usernameRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  useDocumentTitle('Admin log in')

  // 429 lockout countdown (ui-design §7.1): one tick per second until 0.
  useEffect(() => {
    if (retryIn <= 0) return
    const timer = window.setTimeout(() => setRetryIn((seconds) => seconds - 1), 1000)
    return () => window.clearTimeout(timer)
  }, [retryIn])

  if (status === 'loading') {
    return (
      <div className="page-loading">
        <Spinner label="Loading…" />
      </div>
    )
  }
  if (status === 'authed' && !submitting) {
    const target = state.from && state.from.startsWith('/admin') ? state.from : '/admin'
    return <Navigate to={target} replace />
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (submitting || retryIn > 0) return
    const errors: FieldErrors = {}
    if (!username.trim()) errors.username = 'Enter your username'
    if (!password) errors.password = 'Enter your password'
    setFieldErrors(errors)
    setError(null)
    if (errors.username || errors.password) {
      ;(errors.username ? usernameRef : passwordRef).current?.focus()
      return
    }
    setSubmitting(true)
    setNotice(null)
    try {
      await login(username.trim(), password)
      const target = state.from && state.from.startsWith('/admin') ? state.from : '/admin'
      navigate(target, { replace: true })
    } catch (caught) {
      setSubmitting(false)
      if (caught instanceof ApiError && caught.status === 401) {
        setError(INVALID_LOGIN_TEXT)
        setPassword('')
        passwordRef.current?.focus()
      } else if (caught instanceof ApiError && caught.status === 429) {
        setPassword('')
        setRetryIn(caught.retryAfter ?? 60)
      } else if (caught instanceof ApiError && caught.status === 422) {
        setFieldErrors({ username: 'Enter your username', password: 'Enter your password' })
      } else {
        setError(errorMessage(caught))
      }
    }
  }

  const locked = retryIn > 0

  return (
    <div className="app-shell">
      <main id="main" className="app-main">
        <div className="page page--narrow admin-login">
          <h1>Alfie&apos;s Café — Admin</h1>
          {notice && <Banner variant="info" title={REASON_TEXT[notice]} />}
          {error && <Banner variant="error" title={error} />}
          {locked && (
            <Banner
              variant="error"
              title={`Too many attempts. Try again in ${formatCountdown(retryIn)}`}
            />
          )}
          <form className="form card" onSubmit={(event) => void handleSubmit(event)} noValidate>
            <div className="field">
              <label htmlFor="username">Username</label>
              <input
                ref={usernameRef}
                id="username"
                name="username"
                className="input"
                type="text"
                autoComplete="username"
                autoCapitalize="none"
                maxLength={100}
                required
                aria-required="true"
                aria-invalid={fieldErrors.username ? true : undefined}
                aria-describedby={fieldErrors.username ? 'username-error' : undefined}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
              {fieldErrors.username && (
                <p id="username-error" className="field__error">
                  {fieldErrors.username}
                </p>
              )}
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <div className="password-input">
                <input
                  ref={passwordRef}
                  id="password"
                  name="password"
                  className="input"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  maxLength={1024}
                  required
                  aria-required="true"
                  aria-invalid={fieldErrors.password ? true : undefined}
                  aria-describedby={fieldErrors.password ? 'password-error' : undefined}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
                <button
                  type="button"
                  className="password-input__toggle"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                  onClick={() => setShowPassword((shown) => !shown)}
                >
                  <span aria-hidden="true">👁</span>
                </button>
              </div>
              {fieldErrors.password && (
                <p id="password-error" className="field__error">
                  {fieldErrors.password}
                </p>
              )}
            </div>
            <button type="submit" className="button button--block" disabled={submitting || locked}>
              {submitting ? <Spinner label="Logging in…" /> : 'Log in'}
            </button>
          </form>
        </div>
      </main>
    </div>
  )
}
