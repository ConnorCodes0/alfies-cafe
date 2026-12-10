import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ApiError, errorMessage } from '../api/client'
import type { BasketLineOut } from '../api/types'
import { Banner } from '../components/Banner'
import { Money } from '../components/Money'
import { QuantityStepper } from '../components/QuantityStepper'
import { SkeletonLines } from '../components/Spinner'
import { pluralise } from '../lib/format'
import { useDocumentTitle } from '../lib/hooks'
import { useBasket } from '../state/basketContext'

export const EMPTY_CHECKOUT_HINT = 'Add an item to check out'
export const UNAVAILABLE_CHECKOUT_HINT = 'Remove unavailable items to continue'

/**
 * `/basket` (FR10-FR14, UC-7, UC-8): change quantities and remove lines. Every change
 * re-renders from the API response (no optimistic totals); checkout is allowed only when
 * the server says `can_checkout` (FR14).
 */
export function BasketPage() {
  const { basket, status, refresh, updateQuantity, remove } = useBasket()
  const [searchParams] = useSearchParams()
  const cancelledOrder = searchParams.get('order')
  const [pendingItem, setPendingItem] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [lineError, setLineError] = useState<{ itemId: number; text: string } | null>(null)
  useDocumentTitle('Your basket')

  const change = async (line: BasketLineOut, action: () => Promise<unknown>) => {
    setPendingItem(line.item_id)
    setError(null)
    setLineError(null)
    try {
      await action()
    } catch (caught) {
      if (caught instanceof ApiError && caught.code === 'quantity_out_of_range') {
        setLineError({ itemId: line.item_id, text: 'Maximum 99' })
      } else if (caught instanceof ApiError && caught.isSessionError) {
        // The layout shows the "session ended" screen.
      } else {
        setError(errorMessage(caught))
        void refresh()
      }
    } finally {
      setPendingItem(null)
    }
  }

  const heading = (
    <div className="page-heading">
      <Link to="/menu" className="link-button">
        <span aria-hidden="true">← </span>Menu
      </Link>
      <h1>Your basket</h1>
    </div>
  )

  const cancelBanner = cancelledOrder && (
    <Banner variant="info" title="Payment not completed">
      <p>
        You haven&apos;t been charged and your basket is saved.{' '}
        <Link to={`/order/${encodeURIComponent(cancelledOrder)}`}>View order #{cancelledOrder}</Link>
      </p>
    </Banner>
  )

  if (!basket) {
    return (
      <div className="page page--narrow">
        {heading}
        {status === 'error' ? (
          <Banner
            variant="error"
            title={errorMessage(null)}
            action={
              <button type="button" className="button" onClick={() => void refresh()}>
                Retry
              </button>
            }
          />
        ) : (
          <div aria-busy="true" aria-label="Loading your basket">
            <SkeletonLines count={4} />
          </div>
        )}
      </div>
    )
  }

  const hasUnavailable = basket.items.some((line) => !line.is_available)

  return (
    <div className="page page--narrow">
      {heading}
      {cancelBanner}
      {error && <Banner variant="error" title={error} />}

      {basket.is_empty ? (
        <div className="empty-state">
          <span className="empty-state__icon" aria-hidden="true">
            ☕
          </span>
          <p>Your basket is empty</p>
          <Link to="/menu" className="button button--secondary">
            Browse menu
          </Link>
        </div>
      ) : (
        <ul className="line-list" aria-label="Basket items">
          {basket.items.map((line) => {
            const busy = pendingItem === line.item_id
            return (
              <li key={line.item_id} className="basket-line" aria-busy={busy}>
                <p className="basket-line__name">{line.name}</p>
                {!line.is_available && (
                  <p className="warning-text">
                    <span aria-hidden="true">⚠ </span>Unavailable — please remove this item
                  </p>
                )}
                <p className="muted">
                  <Money value={line.unit_price} /> each
                </p>
                <div className="basket-line__controls">
                  <QuantityStepper
                    value={line.quantity}
                    itemName={line.name}
                    disabled={pendingItem !== null}
                    disableIncrease={!line.is_available}
                    onChange={(quantity) =>
                      void change(line, () => updateQuantity(line.item_id, quantity))
                    }
                    onRemove={() => void change(line, () => remove(line.item_id))}
                  />
                  <span className="basket-line__subtotal">
                    <span className="visually-hidden">Subtotal </span>
                    <Money value={line.subtotal} />
                  </span>
                </div>
                {lineError?.itemId === line.item_id && (
                  <p className="field__error" role="alert">
                    {lineError.text}
                  </p>
                )}
                <div>
                  <button
                    type="button"
                    className="link-button"
                    disabled={pendingItem !== null}
                    onClick={() => void change(line, () => remove(line.item_id))}
                    aria-label={`Remove ${line.name}`}
                  >
                    Remove
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {!basket.is_empty && (
        <div aria-live="polite">
          <p className="summary-line">
            <span>Items</span>
            <span>{pluralise(basket.item_count, 'item')}</span>
          </p>
          <p className="summary-total">
            <span>Total</span>
            <Money value={basket.total} />
          </p>
        </div>
      )}

      <div className="sticky-action">
        {basket.can_checkout ? (
          <Link to="/checkout" className="button button--block">
            Checkout
          </Link>
        ) : (
          <>
            <button
              type="button"
              className="button button--block"
              disabled
              aria-describedby="checkout-hint"
            >
              Checkout
            </button>
            <p id="checkout-hint" className="muted">
              {basket.is_empty || !hasUnavailable ? EMPTY_CHECKOUT_HINT : UNAVAILABLE_CHECKOUT_HINT}
            </p>
          </>
        )}
      </div>
    </div>
  )
}
