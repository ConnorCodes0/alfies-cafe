import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, errorMessage, isAbortError } from '../api/client'
import { getItem } from '../api/menu'
import type { ItemDetail } from '../api/types'
import { Banner } from '../components/Banner'
import { FullPageMessage } from '../components/FullPageMessage'
import { Money } from '../components/Money'
import { QuantityStepper } from '../components/QuantityStepper'
import { SkeletonLines, Spinner } from '../components/Spinner'
import { StarRating } from '../components/StarRating'
import { UnavailableBadge } from '../components/UnavailableBadge'
import { useDocumentTitle, useGoBack } from '../lib/hooks'
import { useBasket } from '../state/basketContext'
import { useToast } from '../state/toastContext'

export const JUST_UNAVAILABLE = 'Sorry, this item has just become unavailable'

/**
 * `/item/:id` (FR4, FR5, FR6, FR10, UC-3, UC-4, UC-6): full item details, the average
 * rating and Add to basket. The basket total comes back from the API; nothing is
 * calculated here.
 */
export function ItemPage() {
  const { id = '' } = useParams()
  const itemId = Number(id)
  const validId = Number.isInteger(itemId) && itemId > 0
  const { add } = useBasket()
  const { showToast } = useToast()
  const goBack = useGoBack('/menu')

  const [item, setItem] = useState<ItemDetail | null>(null)
  const [notFound, setNotFound] = useState(!validId)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [quantity, setQuantity] = useState(1)
  const [adding, setAdding] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
  useDocumentTitle(item?.name ?? 'Item')

  useEffect(() => {
    if (!validId) return
    const controller = new AbortController()
    getItem(itemId, controller.signal)
      .then((result) => {
        setLoadError(null)
        setItem(result)
        setNotFound(false)
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught)) return
        if (caught instanceof ApiError && caught.status === 404) setNotFound(true)
        else setLoadError(errorMessage(caught))
      })
    return () => controller.abort()
  }, [itemId, validId, reloadKey])

  const handleAdd = async () => {
    if (!item || adding) return
    setAdding(true)
    setAddError(null)
    try {
      await add(item.item_id, quantity)
      showToast('Added to basket')
      setQuantity(1)
    } catch (caught) {
      if (caught instanceof ApiError && caught.code === 'item_unavailable') {
        setAddError(JUST_UNAVAILABLE)
        setReloadKey((key) => key + 1)
      } else if (caught instanceof ApiError && caught.code === 'item_not_found') {
        setNotFound(true)
      } else {
        setAddError(errorMessage(caught))
      }
    } finally {
      setAdding(false)
    }
  }

  const backButton = (
    <button type="button" className="link-button" onClick={goBack}>
      <span aria-hidden="true">← </span>Menu
    </button>
  )

  if (notFound) {
    return (
      <FullPageMessage
        icon="⊘"
        heading="This item is no longer on the menu"
        action={
          <Link to="/menu" className="button">
            Back to menu
          </Link>
        }
      />
    )
  }
  if (loadError && !item) {
    return (
      <div className="page">
        {backButton}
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
      </div>
    )
  }
  if (!item) {
    return (
      <div className="page" aria-busy="true" aria-label="Loading item">
        {backButton}
        <div className="skeleton skeleton--image" style={{ width: '100%', height: 200 }} />
        <SkeletonLines count={4} />
      </div>
    )
  }

  return (
    <div className="page">
      {backButton}
      <article className={`item-detail${item.is_available ? '' : ' is-unavailable'}`}>
        <img className="item-detail__image" src={item.image_url} alt={item.name} />
        <h1>{item.name}</h1>
        {!item.is_available && <UnavailableBadge />}
        <StarRating value={item.average_rating} />
        <p className="item-detail__price">
          <Money value={item.price} />
        </p>
        <p>{item.description}</p>

        {addError && <Banner variant="error" title={addError} />}

        {item.is_available ? (
          <>
            <div className="quantity-row">
              <span id="quantity-label">Quantity</span>
              <QuantityStepper
                value={quantity}
                itemName={item.name}
                onChange={setQuantity}
                disabled={adding}
              />
            </div>
            <button
              type="button"
              className="button button--block"
              onClick={() => void handleAdd()}
              disabled={adding}
            >
              {adding ? <Spinner label="Adding…" /> : `Add ${quantity} to basket`}
            </button>
          </>
        ) : (
          <button type="button" className="button button--block" aria-disabled="true">
            Currently unavailable
          </button>
        )}
      </article>
    </div>
  )
}
