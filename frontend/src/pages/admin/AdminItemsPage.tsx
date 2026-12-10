import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { listMenuItems, listUndeliveredOrders, requestDelete, setItemAvailability } from '../../api/admin'
import { ApiError, errorMessage, isAbortError } from '../../api/client'
import type { AdminMenuItemOut, CategoryOptionOut, DeleteRequestOut } from '../../api/types'
import { Banner } from '../../components/Banner'
import { ConfirmDeleteModal } from '../../components/ConfirmDeleteModal'
import { Money } from '../../components/Money'
import { NotAuthorised } from '../../components/NotAuthorised'
import { SkeletonLines, Spinner } from '../../components/Spinner'
import { StarRating } from '../../components/StarRating'
import { Toggle } from '../../components/Toggle'
import { FALLBACK_CATEGORIES } from '../../lib/itemValidation'
import { useDocumentTitle } from '../../lib/hooks'
import { useToast } from '../../state/toastContext'

const ALL = 'all'

/**
 * `/admin` item list (FR6, FR18, FR19, UC-12 to UC-14, client Q11, ui-design §7.2).
 * Phone: stacked cards; wider screens: a table (same markup, CSS decides).
 */
export function AdminItemsPage() {
  const { showToast } = useToast()
  const [items, setItems] = useState<AdminMenuItemOut[] | null>(null)
  const [categories, setCategories] = useState<CategoryOptionOut[]>(FALLBACK_CATEGORIES)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [forbidden, setForbidden] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [filter, setFilter] = useState(ALL)
  const [ordersNeedingAttention, setOrdersNeedingAttention] = useState<number | null>(null)
  const [toggling, setToggling] = useState<Set<number>>(() => new Set())
  const [requestingDelete, setRequestingDelete] = useState<number | null>(null)
  const [pendingDelete, setPendingDelete] = useState<DeleteRequestOut | null>(null)
  const deleteButtons = useRef(new Map<number, HTMLButtonElement>())
  const returnFocusTo = useRef<number | null>(null)
  useDocumentTitle('Admin · Menu items')

  useEffect(() => {
    const controller = new AbortController()
    listMenuItems(controller.signal)
      .then((result) => {
        setLoadError(null)
        setItems(result.items)
        if (result.categories?.length) setCategories(result.categories)
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught)) return
        if (caught instanceof ApiError && caught.isForbidden) setForbidden(true)
        else if (!(caught instanceof ApiError && caught.isAdminAuthError)) {
          setLoadError(errorMessage(caught))
        }
      })
    // The "Orders (n) ⚠" badge is extra: any error here (403 too) just hides it.
    listUndeliveredOrders(controller.signal)
      .then((result) => setOrdersNeedingAttention(result.orders.length))
      .catch(() => setOrdersNeedingAttention(null))
    return () => controller.abort()
  }, [reloadKey])

  const replaceItem = (updated: AdminMenuItemOut) =>
    setItems((previous) =>
      previous ? previous.map((item) => (item.item_id === updated.item_id ? updated : item)) : previous,
    )

  const removeItem = (itemId: number) =>
    setItems((previous) => (previous ? previous.filter((item) => item.item_id !== itemId) : previous))

  const handleToggle = async (item: AdminMenuItemOut, available: boolean) => {
    setToggling((previous) => new Set(previous).add(item.item_id))
    try {
      // The switch only changes once the server confirms, so a failure leaves it as it was.
      replaceItem(await setItemAvailability(item.item_id, available))
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) {
        removeItem(item.item_id)
        showToast(`${item.name} no longer exists`)
      } else if (caught instanceof ApiError && caught.isForbidden) {
        showToast("You're not permitted to change availability")
      } else if (!(caught instanceof ApiError && caught.isAdminAuthError)) {
        showToast(`Couldn't update ${item.name}. ${errorMessage(caught)}`)
      }
    } finally {
      setToggling((previous) => {
        const next = new Set(previous)
        next.delete(item.item_id)
        return next
      })
    }
  }

  const handleDeleteClick = async (item: AdminMenuItemOut) => {
    setRequestingDelete(item.item_id)
    try {
      setPendingDelete(await requestDelete(item.item_id))
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) {
        removeItem(item.item_id)
        showToast(`${item.name} was already deleted`)
      } else if (caught instanceof ApiError && caught.isForbidden) {
        showToast("You're not permitted to delete items")
      } else if (!(caught instanceof ApiError && caught.isAdminAuthError)) {
        showToast(errorMessage(caught))
      }
    } finally {
      setRequestingDelete(null)
    }
  }

  // Cancel / Esc: once the modal has gone, focus returns to the row's Delete button.
  useEffect(() => {
    if (pendingDelete || returnFocusTo.current === null) return
    deleteButtons.current.get(returnFocusTo.current)?.focus()
    returnFocusTo.current = null
  }, [pendingDelete])

  const closeDelete = () => {
    returnFocusTo.current = pendingDelete?.item_id ?? null
    setPendingDelete(null)
  }

  if (forbidden) return <NotAuthorised />

  const visible = items?.filter((item) => filter === ALL || item.category === filter) ?? []

  return (
    <div className="page">
      <div className="page-heading">
        <h1>Menu items</h1>
      </div>
      <div className="admin-toolbar">
        <Link to="/admin/items/new" className="button">
          + Add item
        </Link>
        {ordersNeedingAttention !== null && ordersNeedingAttention > 0 && (
          <Link to="/admin/orders" className="button button--secondary">
            Orders ({ordersNeedingAttention}) <span aria-hidden="true">⚠</span>
            <span className="visually-hidden"> need attention</span>
          </Link>
        )}
        <div className="field admin-toolbar__filter">
          <label htmlFor="category-filter">Category</label>
          <select
            id="category-filter"
            className="input"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          >
            <option value={ALL}>All</option>
            {categories.map((category) => (
              <option key={category.code} value={category.code}>
                {category.label}
              </option>
            ))}
          </select>
        </div>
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
      ) : items === null ? (
        <div aria-busy="true" aria-label="Loading menu items">
          <SkeletonLines count={6} />
        </div>
      ) : items.length === 0 ? (
        <div className="empty-state">
          <p>No menu items yet</p>
          <Link to="/admin/items/new" className="button">
            Add your first item
          </Link>
        </div>
      ) : visible.length === 0 ? (
        <p className="muted">No items in this category.</p>
      ) : (
        <table className="admin-table">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Category</th>
              <th scope="col">Price</th>
              <th scope="col">Rating</th>
              <th scope="col">Available</th>
              <th scope="col">
                <span className="visually-hidden">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {visible.map((item) => (
              <tr key={item.item_id} className={item.is_available ? undefined : 'admin-table__row--off'}>
                <th scope="row" className="admin-table__name">
                  {item.name}
                </th>
                <td data-label="Category">{item.category_label}</td>
                <td data-label="Price">
                  <Money value={item.price} />
                </td>
                <td data-label="Rating">
                  <StarRating value={item.average_rating} />
                </td>
                <td data-label="Available">
                  <Toggle
                    checked={item.is_available}
                    label={`${item.name} available`}
                    busy={toggling.has(item.item_id)}
                    onChange={(available) => void handleToggle(item, available)}
                  />
                  {!item.is_available && (
                    <p className="admin-table__hidden">
                      <span aria-hidden="true">⊘ </span>Hidden from ordering
                    </p>
                  )}
                </td>
                <td className="admin-table__actions">
                  <Link
                    to={`/admin/items/${item.item_id}`}
                    className="button button--secondary button--small"
                    aria-label={`Edit ${item.name}`}
                  >
                    Edit
                  </Link>
                  <button
                    type="button"
                    ref={(element) => {
                      if (element) deleteButtons.current.set(item.item_id, element)
                      else deleteButtons.current.delete(item.item_id)
                    }}
                    className="button button--danger-outline button--small"
                    aria-label={`Delete ${item.name}`}
                    disabled={requestingDelete === item.item_id}
                    onClick={() => void handleDeleteClick(item)}
                  >
                    {requestingDelete === item.item_id ? <Spinner /> : 'Delete'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {pendingDelete && (
        <ConfirmDeleteModal
          itemId={pendingDelete.item_id}
          name={pendingDelete.name}
          confirmationToken={pendingDelete.confirmation_token}
          onCancel={closeDelete}
          onDeleted={() => {
            removeItem(pendingDelete.item_id)
            setPendingDelete(null)
            showToast(`${pendingDelete.name} deleted`)
          }}
          onGone={() => {
            removeItem(pendingDelete.item_id)
            setPendingDelete(null)
            showToast(`${pendingDelete.name} was already deleted`)
          }}
        />
      )}
    </div>
  )
}
