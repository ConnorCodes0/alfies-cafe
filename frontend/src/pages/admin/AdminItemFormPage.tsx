import { useEffect, useMemo, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import {
  createMenuItem,
  IMAGE_UPLOAD_TYPES,
  listMenuItems,
  MAX_IMAGE_UPLOAD_MB,
  updateMenuItem,
  uploadMenuItemImage,
} from '../../api/admin'
import { ApiError, errorMessage, isAbortError } from '../../api/client'
import type { CategoryOptionOut } from '../../api/types'
import { Banner } from '../../components/Banner'
import { FullPageMessage } from '../../components/FullPageMessage'
import { NotAuthorised } from '../../components/NotAuthorised'
import { SkeletonLines, Spinner } from '../../components/Spinner'
import { useDocumentTitle } from '../../lib/hooks'
import {
  checkImageFile,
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
export const PHOTO_NOT_UPLOADED_TEXT = "Item saved, but the photo didn't upload."

/** Router state passed to the edit page when an added item's photo upload failed. */
interface PhotoFailedState {
  photoError?: string
}

/**
 * `/admin/items/new` and `/admin/items/:id` (FR18, UC-12, Open question 13, ui-design
 * §7.3). There is no single-item admin endpoint, so edit loads the list and picks the
 * item. Validation here is for quick feedback; the server validates again.
 *
 * Image: upload a photo from the device (gallery or camera on a phone) or type a URL.
 * A chosen photo wins. Add = create the item (server stores a placeholder image), then
 * upload; edit = PATCH any other changes, then upload. If the upload fails after an add,
 * the manager lands on the new item's edit page with the reason, to try again.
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
  const [photo, setPhoto] = useState<File | null>(null)
  const [photoError, setPhotoError] = useState<string | null>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const formRef = useRef<HTMLFormElement>(null)
  const photoInputRef = useRef<HTMLInputElement>(null)
  const location = useLocation()
  const photoFailed = (location.state as PhotoFailedState | null)?.photoError
  const [photoFailedShownFor, setPhotoFailedShownFor] = useState<string | null>(null)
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

  // After an add whose photo upload failed (see handleSubmit): say so on the edit page,
  // once per navigation (adjusting state while rendering, not in an effect).
  if (photoFailed && photoFailedShownFor !== location.key) {
    setPhotoFailedShownFor(location.key)
    setFormError(`${PHOTO_NOT_UPLOADED_TEXT} ${photoFailed}`)
  }

  // Local preview of the chosen photo; the object URL is released when it changes.
  const photoPreview = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo])
  useEffect(
    () => () => {
      if (photoPreview) URL.revokeObjectURL(photoPreview)
    },
    [photoPreview],
  )

  const choosePhoto = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    const problem = checkImageFile(file)
    setPhotoError(problem)
    if (problem) {
      event.target.value = ''
      setPhoto(null)
      return
    }
    setPhoto(file)
    setFieldErrors((previous) => {
      const next = { ...previous }
      delete next.image_url // the photo replaces the URL
      return next
    })
  }

  const removePhoto = () => {
    setPhoto(null)
    setPhotoError(null)
    if (photoInputRef.current) photoInputRef.current.value = ''
  }

  const uploadPhoto = async (id: number, file: File) => {
    setUploadProgress(0)
    try {
      await uploadMenuItemImage(id, file, setUploadProgress)
    } finally {
      setUploadProgress(null)
    }
  }

  const leave = () => {
    const dirty = original && (isDirty(original, values) || photo !== null)
    if (dirty && !window.confirm(DISCARD_CHANGES_TEXT)) return
    navigate('/admin')
  }

  const focusFirstError = (errors: ItemFieldErrors) => {
    const first = ITEM_FIELD_ORDER.find((name) => errors[name])
    if (first) formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus()
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (saving || !original) return
    const errors = validateItem(values, categories, { hasPhoto: photo !== null })
    setFieldErrors(errors)
    setFormError(null)
    setPhotoError(null)
    if (Object.keys(errors).length > 0) {
      focusFirstError(errors)
      return
    }
    if (isEdit && itemId !== null) {
      // With a photo chosen, the image comes from the upload, not the URL field.
      const edited = photo ? { ...values, image_url: original.image_url } : values
      const changes = toUpdateRequest(original, edited)
      if (Object.keys(changes).length === 0 && !photo) {
        showToast('No changes to save')
        navigate('/admin')
        return
      }
      setSaving(true)
      try {
        if (Object.keys(changes).length > 0) {
          await updateMenuItem(itemId, changes)
          setOriginal(edited) // saved: a retried photo upload won't send these again
        }
        if (photo) await uploadPhoto(itemId, photo)
      } catch (caught) {
        handleSaveError(caught)
        return
      }
    } else {
      setSaving(true)
      let createdId: number
      try {
        const created = await createMenuItem(toCreateRequest(values, { withPhoto: photo !== null }))
        createdId = created.item_id
      } catch (caught) {
        handleSaveError(caught)
        return
      }
      if (photo) {
        try {
          await uploadPhoto(createdId, photo)
        } catch (caught) {
          setSaving(false)
          if (caught instanceof ApiError && caught.isAdminAuthError) return
          const state: PhotoFailedState = { photoError: errorMessage(caught) }
          navigate(`/admin/items/${createdId}`, { replace: true, state })
          return
        }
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
    if (['image_too_large', 'unsupported_image_type', 'invalid_image', 'upload_required'].includes(caught.code)) {
      setPhotoError(caught.message)
      photoInputRef.current?.focus()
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
          <fieldset className="field admin-image-field">
            <legend>Image *</legend>
            {photoPreview ? (
              <img className="admin-image-preview" src={photoPreview} alt="Preview of the chosen photo" />
            ) : (
              isValidImageUrl(values.image_url) && (
                <img className="admin-image-preview" src={values.image_url.trim()} alt="Image preview" />
              )
            )}
            <div className="field">
              <label htmlFor="item-image_file">{isEdit ? 'Upload a new photo' : 'Upload a photo'}</label>
              <p id="item-image_file-hint" className="field__hint">
                JPEG, PNG or WebP, up to {MAX_IMAGE_UPLOAD_MB} MB. On a phone you can take a photo or
                choose one from your gallery.
              </p>
              <input
                ref={photoInputRef}
                id="item-image_file"
                name="image_file"
                className="input"
                type="file"
                accept={IMAGE_UPLOAD_TYPES.join(',')}
                aria-describedby={['item-image_file-hint', photoError ? 'item-image_file-error' : undefined]
                  .filter(Boolean)
                  .join(' ')}
                aria-invalid={photoError ? true : undefined}
                disabled={saving}
                onChange={choosePhoto}
              />
              {photoError && (
                <p id="item-image_file-error" className="field__error" role="alert">
                  {photoError}
                </p>
              )}
              {photo && !saving && (
                <button type="button" className="link-button" onClick={removePhoto}>
                  Remove photo
                </button>
              )}
              {uploadProgress !== null && (
                <progress className="admin-upload-progress" max={1} value={uploadProgress} aria-label="Upload progress">
                  {Math.round(uploadProgress * 100)}%
                </progress>
              )}
            </div>
            <div className="field">
              <label htmlFor="item-image_url">Image URL{photo ? '' : ' (or upload a photo above)'}</label>
              <p id="item-image_url-hint" className="field__hint">
                {photo
                  ? 'Not used: the uploaded photo replaces it.'
                  : 'Starts with https://, http:// or / (for example /images/menu/latte.jpg)'}
              </p>
              <input
                {...fieldProps('image_url', 'item-image_url-hint')}
                aria-required={photo ? undefined : true}
                className="input"
                type="text"
                inputMode="url"
                autoComplete="off"
                maxLength={ITEM_LIMITS.imageUrl}
                disabled={photo !== null}
                value={values.image_url}
                onChange={(event) => setField('image_url')(event.target.value)}
              />
              {errorFor('image_url')}
            </div>
          </fieldset>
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
              {uploadProgress !== null ? (
                <Spinner label={`Uploading photo… ${Math.round(uploadProgress * 100)}%`} />
              ) : saving ? (
                <Spinner label="Saving…" />
              ) : (
                'Save'
              )}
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
