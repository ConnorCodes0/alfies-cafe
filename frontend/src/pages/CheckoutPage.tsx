import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ApiError, errorMessage, isAbortError } from '../api/client'
import { getCheckoutSummary } from '../api/checkout'
import { redirectToPayment } from '../api/navigation'
import { createOrder } from '../api/orders'
import type { BasketProblemOut, CheckoutSummaryOut, CreateOrderRequest } from '../api/types'
import { Banner } from '../components/Banner'
import { Money } from '../components/Money'
import { SkeletonLines, Spinner } from '../components/Spinner'
import {
  FIELD_ORDER,
  LIMITS,
  serverFieldErrors,
  validateDetails,
  type FieldErrors,
  type FieldName,
  type FormValues,
} from '../lib/checkoutValidation'
import { formatMoney, problemText } from '../lib/format'
import { useDocumentTitle } from '../lib/hooks'
import { useBasket } from '../state/basketContext'

type Notice =
  | { kind: 'problems'; problems: BasketProblemOut[] }
  | { kind: 'payment_pending'; orderId?: number }
  | { kind: 'error'; text: string }

/**
 * `/checkout` (FR14-FR17, UC-9, UC-10, NFR8, NFR12, client Q1/Q7/Q8): review, contact
 * details and kitchen notes, then Stripe's hosted page. No card fields here (NFR8).
 */
export function CheckoutPage() {
  const navigate = useNavigate()
  const { refresh: refreshBasket } = useBasket()
  const [summary, setSummary] = useState<CheckoutSummaryOut | null>(null)
  const [emptyBasket, setEmptyBasket] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [values, setValues] = useState<FormValues>({ name: '', email: '', phone: '', notes: '' })
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [notice, setNotice] = useState<Notice | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  useDocumentTitle('Checkout')

  useEffect(() => {
    const controller = new AbortController()
    getCheckoutSummary(controller.signal)
      .then((result) => {
        setLoadError(null)
        setSummary(result)
        if (result.problems.length > 0) setNotice({ kind: 'problems', problems: result.problems })
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught)) return
        if (caught instanceof ApiError && caught.code === 'basket_empty') setEmptyBasket(true)
        else setLoadError(errorMessage(caught))
      })
    return () => controller.abort()
  }, [reloadKey])

  const focusFirstError = (errors: FieldErrors) => {
    const first = FIELD_ORDER.find((name) => errors[name])
    if (first) formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus()
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (submitting) return
    const errors = validateDetails(values)
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) {
      focusFirstError(errors)
      return
    }
    const details: CreateOrderRequest = {
      customer_name: values.name.trim(),
      customer_email: values.email.trim(),
      customer_phone: values.phone.trim() || null,
      notes: values.notes.trim() || null,
    }
    setSubmitting(true)
    setNotice(null)
    try {
      const started = await createOrder(details)
      // Leave for Stripe's hosted checkout; the button stays disabled meanwhile.
      redirectToPayment(started.checkout_url)
    } catch (caught) {
      setSubmitting(false)
      if (!(caught instanceof ApiError)) {
        setNotice({ kind: 'error', text: errorMessage(caught) })
        return
      }
      switch (caught.code) {
        case 'basket_empty':
          void refreshBasket()
          setEmptyBasket(true)
          return
        case 'basket_invalid':
          void refreshBasket()
          setNotice({ kind: 'problems', problems: caught.detail.problems ?? [] })
          return
        case 'order_already_paid':
          if (caught.detail.order_id !== undefined) {
            navigate(`/order/${caught.detail.order_id}`, { replace: true })
            return
          }
          setNotice({ kind: 'error', text: caught.message })
          return
        case 'payment_in_progress':
        case 'payment_unresolved':
          setNotice({ kind: 'payment_pending', orderId: caught.detail.order_id })
          return
        case 'invalid_customer_details':
        case 'validation_error': {
          const serverErrors = serverFieldErrors(caught)
          setFieldErrors(serverErrors)
          if (Object.keys(serverErrors).length > 0) focusFirstError(serverErrors)
          else setNotice({ kind: 'error', text: caught.message })
          return
        }
        default:
          setNotice({ kind: 'error', text: errorMessage(caught) })
      }
    }
  }

  if (emptyBasket) return <Navigate to="/basket" replace />

  const blocked = notice?.kind === 'problems' || (summary !== null && !summary.can_checkout)

  const setField = (field: keyof FormValues) => (value: string) =>
    setValues((previous) => ({ ...previous, [field]: value }))

  const fieldProps = (name: FieldName, describedBy?: string) => ({
    name,
    id: name,
    'aria-invalid': fieldErrors[name] ? true : undefined,
    'aria-describedby':
      [describedBy, fieldErrors[name] ? `${name}-error` : undefined].filter(Boolean).join(' ') ||
      undefined,
  })

  const errorFor = (name: FieldName) =>
    fieldErrors[name] && (
      <p id={`${name}-error`} className="field__error">
        {fieldErrors[name]}
      </p>
    )

  return (
    <div className="page page--narrow">
      <div className="page-heading">
        <Link to="/basket" className="link-button">
          <span aria-hidden="true">← </span>Basket
        </Link>
        <h1>Checkout</h1>
      </div>

      {notice?.kind === 'problems' && (
        <Banner
          variant="error"
          title="Some items can't be ordered right now"
          action={
            <Link to="/basket" className="button">
              Back to basket
            </Link>
          }
        >
          <ul>
            {notice.problems.map((problem) => (
              <li key={problem.item_id}>{problemText(problem)}</li>
            ))}
          </ul>
        </Banner>
      )}
      {notice?.kind === 'payment_pending' && (
        <Banner variant="warning" title="We're still confirming a previous payment">
          <p>Please don&apos;t pay again.</p>
          {notice.orderId !== undefined && (
            <p>
              <Link to={`/order/${notice.orderId}`}>Check order #{notice.orderId}</Link>
            </p>
          )}
        </Banner>
      )}
      {notice?.kind === 'error' && <Banner variant="error" title={notice.text} />}

      <section className="card" aria-labelledby="order-heading">
        <h2 id="order-heading">Your order</h2>
        {loadError ? (
          <Banner
            variant="error"
            title={loadError}
            action={
              <button
                type="button"
                className="button"
                onClick={() => {
                  setLoadError(null)
                  setReloadKey((k) => k + 1)
                }}
              >
                Retry
              </button>
            }
          />
        ) : !summary ? (
          <div aria-busy="true" aria-label="Loading your order">
            <SkeletonLines count={3} />
          </div>
        ) : (
          <>
            <ul className="line-list">
              {summary.items.map((line) => (
                <li key={line.item_id} className="summary-line">
                  <span>
                    {line.quantity} × {line.name}
                  </span>
                  <Money value={line.subtotal} />
                </li>
              ))}
            </ul>
            <p className="summary-total">
              <span>Total</span>
              <Money value={summary.total} />
            </p>
            <Link to="/basket">Edit basket</Link>
          </>
        )}
      </section>

      <form ref={formRef} className="form" onSubmit={(event) => void handleSubmit(event)} noValidate>
        <h2>Your details</h2>
        <div className="field">
          <label htmlFor="customer_name">Name (required)</label>
          <input
            {...fieldProps('customer_name')}
            className="input"
            type="text"
            autoComplete="name"
            maxLength={LIMITS.name}
            required
            value={values.name}
            onChange={(event) => setField('name')(event.target.value)}
          />
          {errorFor('customer_name')}
        </div>
        <div className="field">
          <label htmlFor="customer_email">Email (required, for your receipt)</label>
          <input
            {...fieldProps('customer_email')}
            className="input"
            type="email"
            autoComplete="email"
            inputMode="email"
            maxLength={LIMITS.email}
            required
            value={values.email}
            onChange={(event) => setField('email')(event.target.value)}
          />
          {errorFor('customer_email')}
        </div>
        <div className="field">
          <label htmlFor="customer_phone">Phone (optional)</label>
          <input
            {...fieldProps('customer_phone')}
            className="input"
            type="tel"
            autoComplete="tel"
            maxLength={LIMITS.phone}
            value={values.phone}
            onChange={(event) => setField('phone')(event.target.value)}
          />
          {errorFor('customer_phone')}
        </div>
        <div className="field">
          <label htmlFor="notes">Notes for the kitchen (optional)</label>
          <p id="notes-hint" className="field__hint">
            Please tell us about any allergies, dietary needs or changes to your food.
          </p>
          <textarea
            {...fieldProps('notes', 'notes-hint')}
            className="textarea"
            rows={3}
            maxLength={LIMITS.notes}
            value={values.notes}
            onChange={(event) => setField('notes')(event.target.value)}
          />
          {errorFor('notes')}
        </div>

        <p className="muted">
          We use your details only for this order and your receipt. You pay on Stripe&apos;s
          secure page by card, Apple Pay or Google Pay. Paying cash? Please order at the till.{' '}
          <Link to="/privacy" target="_blank" rel="noopener">
            Privacy notice
          </Link>
        </p>

        <div className="sticky-action">
          <button
            type="submit"
            className="button button--block"
            disabled={submitting || !summary || blocked}
          >
            {submitting ? (
              <Spinner label="Taking you to secure payment…" />
            ) : (
              <>
                {summary ? `Pay ${formatMoney(summary.total)} by card` : 'Pay by card'}
                <span aria-hidden="true">🔒</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  )
}
