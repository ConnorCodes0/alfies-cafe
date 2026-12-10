import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createMenuItem, listMenuItems, updateMenuItem } from '../../api/admin'
import { ApiError, errorMessage, isAbortError } from '../../api/client'
import type { CategoryOptionOut } from '../../api/types'
import { Banner } from '../../components/Banner'
import { FullPageMessage } from '../../components/FullPageMessage'
import { NotAuthorised } from '../../components/NotAuthorised'
import { SkeletonLines, Spinner } from '../../components/Spinner'
import { useDocumentTitle } from '../../lib/hooks'
import {
  EMPTY_ITEM,
  FALLBACK_CATEGORIES,
  ITEM_FIELD_ORDER,
  ITEM_LIMITS,
  isDirty,
  isValidImageUrl,
  serverItemErrors,
  toCreateRequest,
  toUpdateRequest,
  validateItem,
  valuesFromItem,
  type ItemField,
  type ItemFieldErrors,
  type ItemFormValues,
} from '../../lib/itemValidation'
import { useToast } from '../../state/toastContext'

export const DISCARD_CHANGES_TEXT = 'Discard changes?'

/**
 * `/admin/items/new` and `/admin/items/:id` (FR18, UC-12, Open question 13, ui-design
 * §7.3). There is no single-item admin endpoint, so edit loads the list and picks the
 * item. Validation here is for quick feedback; the server validates again.
 */
export function AdminItemFormPage() {
  const { id } = useParams()
  const itemId = id === undefined ? null : Number(id)
  const isEdit = itemId !== null
  const navigate = useNavigate()
  const { showToast } = useToast()
  const [categories, setCategories] = useState<CategoryOptionOut[]>(FALLBACK_CATEGORIES)
  const [original, setOriginal] = useState<ItemFormValues | null>(isEdit ? null : EMPTY_ITEM)
  const [values, setValues] = useState<ItemFormValues>(EMPTY_ITEM)
  const [fieldErrors, setFieldErrors] = useState<ItemFieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [forbidden, setForbidden] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [saving, setSaving] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  useDocumentTitle(isEdit ? 'Admin · Edit item' : 'Admin · Add item')

  useEffect(() => {
    const controller = new AbortController()
    listMenuItems(controller.signal)
      .then((result) => {
        setLoadError(null)
        if (result.categories?.length) setCategories(result.categories)
        if (itemId === null) return
        const item = result.items.find((candidate) => candidate.item_id === itemId)
        if (!item) {
          setNotFound(true)
          return
        }
        const loaded = valuesFromItem(item)
        setOriginal(loaded)
        setValues(loaded)
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught)) return
        if (caught instanceof ApiError && caught.isForbidden) setForbidden(true)
        // Adding still works with the fixed category list; editing needs the item.
        else if (itemId !== null && !(caught instanceof ApiError && caught.isAdminAuthError)) {
          setLoadError(errorMessage(caught))
        }
      })
    return () => controller.abort()
  }, [itemId, reloadKey])

  const leave = () => {
    if (original && isDirty(original, values) && !window.confirm(DISCARD_CHANGES_TEXT)) return
    navigate('/admin')
  }

  const focusFirstError = (errors: ItemFieldErrors) => {
    const first = ITEM_FIELD_ORDER.find((name) => errors[name])
    if (first) formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus()
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (saving || !original) return
    const errors = validateItem(values, categories)
    setFieldErrors(errors)
    setFormError(null)
    if (Object.keys(errors).length > 0) {
      focusFirstError(errors)
      return
    }
    if (isEdit && itemId !== null) {
      const changes = toUpdateRequest(original, values)
      if (Object.keys(changes).length === 0) {
        showToast('No changes to save')
        navigate('/admin')
        return
      }
      setSaving(true)
      try {
        await updateMenuItem(itemId, changes)
      } catch (caught) {
        handleSaveError(caught)
        return
      }
    } else {
      setSaving(true)
      try {
        await createMenuItem(toCreateRequest(values))
      } catch (caught) {
        handleSaveError(caught)
        return
      }
    }
    showToast('Saved')
    navigate('/admin')
  }

  const handleSaveError = (caught: unknown) => {
    setSaving(false)
    if (!(caught instanceof ApiError)) {
      setFormError(errorMessage(caught))
      return
    }
    if (caught.isAdminAuthError) return // the layout sends the manager to log in
    if (caught.status === 404) {
      setNotFound(true)
      return
    }
    if (caught.isForbidden) {
      setFormError("You're not permitted to make this change.")
      return
    }
    const errors = serverItemErrors(caught)
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      focusFirstError(errors)
    } else {
      setFormError(errorMessage(caught))
    }
  }

  if (forbidden) return <NotAuthorised />
  if (notFound) {
    return (
      <FullPageMessage
        icon="⊘"
        heading="This item no longer exists"
        action={
          <Link to="/admin" className="button">
            Back to items
          </Link>
        }
      />
    )
  }

  const setField = (field: keyof ItemFormValues) => (value: string | boolean) =>
    setValues((previous) => ({ ...previous, [field]: value }))

  const fieldProps = (name: ItemField, describedBy?: string) => ({
    name,
    id: `item-${name}`,
    'aria-required': true,
    'aria-invalid': fieldErrors[name] ? true : undefined,
    'aria-describedby':
      [describedBy, fieldErrors[name] ? `item-${name}-error` : undefined].filter(Boolean).join(' ') ||
      undefined,
  })

  const errorFor = (name: ItemField) =>
    fieldErrors[name] && (
      <p id={`item-${name}-error`} className="field__error">
        {fieldErrors[name]}
      </p>
    )

  return (
    <div className="page page--narrow">
      <div className="page-heading">
        <button type="button" className="link-button" onClick={leave}>
          <span aria-hidden="true">← </span>Items
        </button>
        <h1>{isEdit ? 'Edit item' : 'Add item'}</h1>
      </div>

      {formError && <Banner variant="error" title={formError} />}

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
      ) : !original ? (
        <div aria-busy="true" aria-label="Loading item">
          <SkeletonLines count={6} />
        </div>
      ) : (
        <form ref={formRef} className="form card" onSubmit={(event) => void handleSubmit(event)} noValidate>
          <p className="muted">Fields marked * are required.</p>
          <div className="field">
            <label htmlFor="item-name">Name *</label>
            <input
              {...fieldProps('name')}
              className="input"
              type="text"
              maxLength={ITEM_LIMITS.name}
              value={values.name}
              onChange={(event) => setField('name')(event.target.value)}
            />
            {errorFor('name')}
          </div>
          <div className="field">
            <label htmlFor="item-description">Description *</label>
            <textarea
              {...fieldProps('description')}
              className="textarea"
              rows={3}
              value={values.description}
              onChange={(event) => setField('description')(event.target.value)}
            />
            {errorFor('description')}
          </div>
          <div className="field">
            <label htmlFor="item-price">Price (£) *</label>
            <p id="item-price-hint" className="field__hint">
              Pounds and pence, for example 3.50
            </p>
            <input
              {...fieldProps('price', 'item-price-hint')}
              className="input input--short"
              type="text"
              inputMode="decimal"
              autoComplete="off"
              value={values.price}
              onChange={(event) => setField('price')(event.target.value)}
            />
            {errorFor('price')}
          </div>
          <div className="field">
            <label htmlFor="item-image_url">Image URL *</label>
            <p id="item-image_url-hint" className="field__hint">
              Starts with https://, http:// or / (for example /images/menu/latte.jpg)
            </p>
            <input
              {...fieldProps('image_url', 'item-image_url-hint')}
              className="input"
              type="text"
              inputMode="url"
              autoComplete="off"
              maxLength={ITEM_LIMITS.imageUrl}
              value={values.image_url}
              onChange={(event) => setField('image_url')(event.target.value)}
            />
            {errorFor('image_url')}
            {isValidImageUrl(values.image_url) && (
              <img className="admin-image-preview" src={values.image_url.trim()} alt="Image preview" />
            )}
          </div>
          <div className="field">
            <label htmlFor="item-category">Category *</label>
            <select
              {...fieldProps('category')}
              className="input"
              value={values.category}
              onChange={(event) => setField('category')(event.target.value)}
            >
              <option value="">Select…</option>
              {categories.map((category) => (
                <option key={category.code} value={category.code}>
                  {category.label}
                </option>
              ))}
            </select>
            {errorFor('category')}
          </div>
          <div className="field field--checkbox">
            <input
              id="item-is_available"
              name="is_available"
              type="checkbox"
              checked={values.is_available}
              onChange={(event) => setField('is_available')(event.target.checked)}
            />
            <label htmlFor="item-is_available">Available to order</label>
          </div>
          <div className="form__actions">
            <button type="submit" className="button" disabled={saving}>
              {saving ? <Spinner label="Saving…" /> : 'Save'}
            </button>
            <button type="button" className="button button--secondary" onClick={leave} disabled={saving}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
