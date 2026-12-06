import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, errorMessage } from '../api/client'
import { redirectToPayment } from '../api/navigation'
import { getOrder, rateItem, retryPayment } from '../api/orders'
import type { OrderLineOut, OrderOut } from '../api/types'
import { Banner } from '../components/Banner'
import { FullPageMessage } from '../components/FullPageMessage'
import { Money } from '../components/Money'
import { Spinner } from '../components/Spinner'
import { StarInput } from '../components/StarInput'
import { useDocumentTitle } from '../lib/hooks'
import { useBasket } from '../state/basketContext'

export const POLL_INTERVAL_MS = 3000
export const POLL_LIMIT_MS = 60000

/** One rating per order line (Open question 19); read-only once rated (`is_rated`). */
function RatingRow({
  orderId,
  line,
  onRated,
}: {
  orderId: number
  line: OrderLineOut
  onRated: (order: OrderOut) => void
}) {
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const submit = async (rating: number) => {
    setSending(true)
    setError(null)
    try {
      onRated(await rateItem(orderId, line.item_id, rating))
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setSending(false)
    }
  }

  return (
    <li className="rating-row">
      <span>{line.name}</span>
      {line.is_rated ? (
        <span className="rating-row__thanks">
          <span aria-hidden="true">✔ </span>Thanks for rating {line.name}
        </span>
      ) : (
        <StarInput itemName={line.name} onSubmit={submit} disabled={sending} />
      )}
      {error && (
        <p className="field__error" role="alert">
          {error}
        </p>
      )}
    </li>
  )
}

/**
 * `/order/:id` (FR17, FR20, client Q9, UC-10, NFR9): the order and its payment/POS
 * status, retry after a decline, and item ratings once paid. Stripe returns here.
 */
export function OrderPage() {
  const { id = '' } = useParams()
  const orderId = Number(id)
  const validId = Number.isInteger(orderId) && orderId > 0
  const { refresh: refreshBasket } = useBasket()

  const [order, setOrder] = useState<OrderOut | null>(null)
  const [notFound, setNotFound] = useState(!validId)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [pollExpired, setPollExpired] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [retryNotice, setRetryNotice] = useState<string | null>(null)
  const pollStarted = useRef<number | null>(null)
  const basketRefreshed = useRef(false)
  useDocumentTitle(order ? `Order #${order.order_id}` : 'Your order')

  const load = useCallback(async () => {
    if (!validId) return
    try {
      const result = await getOrder(orderId)
      setOrder(result)
      setLoadError(null)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) setNotFound(true)
      else setLoadError(errorMessage(caught))
    }
  }, [orderId, validId])

  useEffect(() => {
    // Fetching on mount: state only changes after the request's `await`.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  // `pending`: re-check every 3 s for up to 60 s, then say it's safe to close the page.
  const pending = order?.payment_status === 'pending'
  useEffect(() => {
    if (!pending) {
      pollStarted.current = null
      return
    }
    if (pollStarted.current === null) pollStarted.current = Date.now()
    const startedAt = pollStarted.current
    const timer = window.setTimeout(() => {
      if (Date.now() - startedAt >= POLL_LIMIT_MS) setPollExpired(true)
      else void load()
    }, POLL_INTERVAL_MS)
    return () => window.clearTimeout(timer)
  }, [pending, order, load])

  // Once paid, the server has emptied the basket: show that in the header/bar.
  const paid = order?.payment_status === 'paid'
  useEffect(() => {
    if (paid && !basketRefreshed.current) {
      basketRefreshed.current = true
      void refreshBasket()
    }
  }, [paid, refreshBasket])

  const handleRetry = async () => {
    if (!order || retrying) return
    setRetrying(true)
    setRetryNotice(null)
    try {
      const started = await retryPayment(order.order_id)
      redirectToPayment(started.checkout_url)
    } catch (caught) {
      setRetrying(false)
      if (caught instanceof ApiError && caught.code === 'order_already_paid') {
        void load()
      } else if (
        caught instanceof ApiError &&
        (caught.code === 'payment_in_progress' || caught.code === 'payment_unresolved')
      ) {
        setRetryNotice(caught.message)
        void load()
      } else {
        setRetryNotice(errorMessage(caught))
      }
    }
  }

  if (notFound) {
    return (
      <FullPageMessage
        icon="⊘"
        heading="We couldn't find this order"
        action={
          <Link to="/menu" className="button">
            Back to menu
          </Link>
        }
      />
    )
  }
  if (!order) {
    return loadError ? (
      <Banner
        variant="error"
        title={loadError}
        action={
          <button type="button" className="button" onClick={() => void load()}>
            Retry
          </button>
        }
      />
    ) : (
      <div className="page-loading">
        <Spinner label="Checking your order…" />
      </div>
    )
  }

  const status = order.payment_status
  const posConfirmed = order.pos_status === 'confirmed'

  return (
    <div className="page page--narrow">
      <section className="order-hero" aria-labelledby="order-heading">
        <h1 id="order-heading">
          {paid ? (
            <>
              <span aria-hidden="true">✔ </span>Order placed
            </>
          ) : status === 'declined' ? (
            <>
              <span aria-hidden="true">✖ </span>Payment declined
            </>
          ) : (
            'Your order'
          )}
        </h1>
        <p>Order number #{order.order_id}</p>
        <p>
          {paid ? 'Total paid' : 'Total'} <Money value={order.total} />
        </p>
        {paid && posConfirmed && <p>A receipt is on its way to your email.</p>}
      </section>

      {status === 'pending' &&
        (pollExpired ? (
          <Banner variant="info" title="Still checking your payment">
            <p>You can safely close this page; staff can help.</p>
          </Banner>
        ) : (
          <Banner variant="info" title="We're confirming your payment">
            <p>Please don&apos;t pay again.</p>
          </Banner>
        ))}
      {status === 'unresolved' && (
        <Banner variant="warning" title="We couldn't confirm your payment yet">
          <p>
            {order.status_message ??
              "We won't take another payment. Please speak to a member of staff."}
          </p>
        </Banner>
      )}
      {status === 'declined' && (
        <Banner
          variant="error"
          title="Payment declined. You haven't been charged."
          action={
            order.can_retry_payment && (
              <button
                type="button"
                className="button"
                onClick={() => void handleRetry()}
                disabled={retrying}
              >
                {retrying ? <Spinner label="Taking you to secure payment…" /> : 'Try again'}
              </button>
            )
          }
        />
      )}
      {paid && !posConfirmed && (
        <Banner variant="info" title="Payment received">
          <p>
            {order.status_message ??
              "We're sending your order to the kitchen — staff have been notified if there's a delay."}
          </p>
        </Banner>
      )}
      {retryNotice && <Banner variant="warning" title={retryNotice} />}
      {loadError && <Banner variant="error" title={loadError} />}

      <section className="card" aria-labelledby="order-lines-heading">
        <h2 id="order-lines-heading">Your order</h2>
        <ul className="line-list">
          {order.items.map((line) => (
            <li key={line.item_id} className="summary-line">
              <span>
                {line.quantity} × {line.name}
              </span>
              <Money value={line.subtotal} />
            </li>
          ))}
        </ul>
        {order.notes && <p className="muted">Notes: {order.notes}</p>}
      </section>

      {paid && order.items.length > 0 && (
        <section className="card" aria-labelledby="rate-heading">
          <h2 id="rate-heading">Rate your items</h2>
          <ul className="line-list">
            {order.items.map((line) => (
              <RatingRow key={line.item_id} orderId={order.order_id} line={line} onRated={setOrder} />
            ))}
          </ul>
        </section>
      )}

      <Link to="/menu" className="button button--secondary button--block">
        Order something else
      </Link>
    </div>
  )
}
