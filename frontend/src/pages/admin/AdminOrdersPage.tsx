import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getReconciliation, retryPosDelivery } from '../../api/admin'
import { ApiError, errorMessage, isAbortError } from '../../api/client'
import type { ReconciliationOut, UndeliveredOrderOut } from '../../api/types'
import { Banner } from '../../components/Banner'
import { Money } from '../../components/Money'
import { NotAuthorised } from '../../components/NotAuthorised'
import { SkeletonLines, Spinner } from '../../components/Spinner'
import { pluralise } from '../../lib/format'
import { useDocumentTitle } from '../../lib/hooks'
import { useToast } from '../../state/toastContext'

export const ALL_DELIVERED_TEXT = 'All paid orders have reached the POS'

function formatTime(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
}

const POS_STATUS_TEXT: Record<string, string> = {
  pending: 'pending',
  sent: 'sent, waiting for confirmation',
  failed: 'failed',
  confirmed: 'confirmed',
}

/**
 * `/admin/orders` "Orders needing attention" (FR20, NFR9, UC-15, ui-design §7.5): paid
 * orders the POS hasn't confirmed, and payments whose outcome is unknown. No customer
 * personal data is shown (NFR12). Unresolved payments are never charged again from here.
 */
export function AdminOrdersPage() {
  const { showToast } = useToast()
  const [report, setReport] = useState<ReconciliationOut | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [forbidden, setForbidden] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [retrying, setRetrying] = useState<number | null>(null)
  const [rowErrors, setRowErrors] = useState<Record<number, string>>({})
  useDocumentTitle('Admin · Orders needing attention')

  useEffect(() => {
    const controller = new AbortController()
    getReconciliation(controller.signal)
      .then((result) => {
        setLoadError(null)
        setReport(result)
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught)) return
        if (caught instanceof ApiError && caught.isForbidden) setForbidden(true)
        else if (!(caught instanceof ApiError && caught.isAdminAuthError)) {
          setLoadError(errorMessage(caught))
        }
      })
    return () => controller.abort()
  }, [reloadKey])

  const handleRetry = async (order: UndeliveredOrderOut) => {
    setRetrying(order.order_id)
    setRowErrors((previous) => {
      const next = { ...previous }
      delete next[order.order_id]
      return next
    })
    try {
      const updated = await retryPosDelivery(order.order_id)
      setReport((previous) => {
        if (!previous) return previous
        const orders =
          updated.pos_status === 'confirmed'
            ? previous.undelivered_orders.filter((o) => o.order_id !== updated.order_id)
            : previous.undelivered_orders.map((o) => (o.order_id === updated.order_id ? updated : o))
        return { ...previous, undelivered_orders: orders }
      })
      showToast(
        updated.pos_status === 'confirmed'
          ? `Order #${updated.order_id} reached the POS`
          : `Order #${updated.order_id}: POS still ${POS_STATUS_TEXT[updated.pos_status] ?? updated.pos_status}`,
      )
    } catch (caught) {
      if (caught instanceof ApiError && caught.isAdminAuthError) return
      const text =
        caught instanceof ApiError && caught.code === 'order_not_paid'
          ? "This order isn't paid, so it can't be sent to the POS."
          : caught instanceof ApiError && caught.isForbidden
            ? "You're not permitted to retry POS delivery."
            : errorMessage(caught)
      setRowErrors((previous) => ({ ...previous, [order.order_id]: text }))
    } finally {
      setRetrying(null)
    }
  }

  if (forbidden) return <NotAuthorised />

  return (
    <div className="page">
      <div className="page-heading">
        <Link to="/admin" className="link-button">
          <span aria-hidden="true">← </span>Items
        </Link>
        <h1>Orders needing attention</h1>
      </div>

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
                setReloadKey((key) => key + 1)
              }}
            >
              Retry
            </button>
          }
        />
      ) : !report ? (
        <div aria-busy="true" aria-label="Loading orders">
          <SkeletonLines count={4} />
        </div>
      ) : (
        <>
          <section className="card admin-section" aria-labelledby="undelivered-heading">
            <h2 id="undelivered-heading">Paid orders not confirmed by the POS</h2>
            {report.undelivered_orders.length === 0 ? (
              <Banner variant="success" title={ALL_DELIVERED_TEXT} />
            ) : (
              <ul className="line-list">
                {report.undelivered_orders.map((order) => (
                  <li key={order.order_id} className="admin-order">
                    <p className="admin-order__summary">
                      <strong>#{order.order_id}</strong> <span>Table {order.table_number}</span>{' '}
                      <Money value={order.total} />
                    </p>
                    <p>
                      POS: {POS_STATUS_TEXT[order.pos_status] ?? order.pos_status} (
                      {pluralise(order.pos_attempts, 'attempt')})
                      {order.needs_staff && (
                        <span className="warning-text">
                          {' '}
                          <span aria-hidden="true">⚠</span> Needs staff
                        </span>
                      )}
                    </p>
                    <ul className="admin-order__items">
                      {order.items.map((line, index) => (
                        <li key={index}>
                          {line.quantity} × {line.name}
                        </li>
                      ))}
                    </ul>
                    {order.notes && <p className="muted">Notes: {order.notes}</p>}
                    <div className="admin-order__actions">
                      <span className="muted">Last try {formatTime(order.pos_last_attempt_at)}</span>
                      <button
                        type="button"
                        className="button button--small"
                        disabled={retrying === order.order_id}
                        onClick={() => void handleRetry(order)}
                        aria-label={`Retry POS for order ${order.order_id}`}
                      >
                        {retrying === order.order_id ? <Spinner label="Retrying…" /> : 'Retry POS'}
                      </button>
                    </div>
                    {rowErrors[order.order_id] && (
                      <p className="field__error" role="alert">
                        {rowErrors[order.order_id]}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card admin-section" aria-labelledby="unresolved-heading">
            <h2 id="unresolved-heading">Unresolved payments</h2>
            {report.unresolved_payments.length === 0 ? (
              <p className="muted">No unresolved payments.</p>
            ) : (
              <>
                <p className="muted">
                  The payment provider hasn&apos;t confirmed these yet. Check them in the Stripe
                  dashboard; never take a second payment.
                </p>
                <ul className="line-list">
                  {report.unresolved_payments.map((payment) => (
                    <li key={payment.payment_id} className="admin-order">
                      <p className="admin-order__summary">
                        <strong>#{payment.order_id}</strong> <span>Table {payment.table_number}</span>{' '}
                        <Money value={payment.amount} />
                      </p>
                      <p>
                        Payment: unresolved
                        {payment.provider_reference && (
                          <span className="muted"> · Ref {payment.provider_reference}</span>
                        )}
                      </p>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
        </>
      )}
    </div>
  )
}
