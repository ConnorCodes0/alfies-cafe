/**
 * Client-side checks on the admin add/edit item form, for quick feedback only: the
 * server validates again and decides (`MenuManagementService`, FR18, UC-12). Rules and
 * limits match `backend/app/services/menu.py`.
 *
 * Price stays a decimal string ("3.50") from input to request: it is never turned into
 * a JavaScript number, so no float rounding can creep in (CLAUDE.md money rules).
 */
import { IMAGE_UPLOAD_TYPES, MAX_IMAGE_UPLOAD_MB } from '../api/admin'
import type { ApiError } from '../api/client'
import type { AdminMenuItemOut, CategoryOptionOut, MenuItemCreate, MenuItemUpdate } from '../api/types'

export const ITEM_LIMITS = { name: 100, imageUrl: 255 } as const

/** Open question 1 / 20: used until (or if) the API's `categories` list is missing. */
export const FALLBACK_CATEGORIES: CategoryOptionOut[] = [
  { code: 'breakfast', label: 'Breakfast' },
  { code: 'lunch', label: 'Lunch' },
  { code: 'light_bites', label: 'Light bites' },
  { code: 'drinks', label: 'Drinks' },
  { code: 'cakes_pastries', label: 'Cakes & Pastries' },
  { code: 'merchandise', label: 'Merchandise' },
]

export type ItemField = 'name' | 'description' | 'price' | 'image_url' | 'category'
export type ItemFieldErrors = Partial<Record<ItemField, string>>

export const ITEM_FIELD_ORDER: ItemField[] = ['name', 'description', 'price', 'image_url', 'category']

export const ITEM_FIELD_MESSAGES: Record<ItemField, string> = {
  name: `Enter a name (up to ${ITEM_LIMITS.name} characters)`,
  description: 'Enter a description',
  price: 'Price must be 0 or more with up to 2 decimal places',
  image_url: 'Enter an image URL starting with https://, http:// or /, or upload a photo',
  category: 'Choose a category',
}

export interface ItemFormValues {
  name: string
  description: string
  price: string
  image_url: string
  category: string
  is_available: boolean
}

export const EMPTY_ITEM: ItemFormValues = {
  name: '',
  description: '',
  price: '',
  image_url: '',
  category: '',
  is_available: true,
}

/** Pounds and pence, 0 or more, at most 2 decimal places, fits NUMERIC(10,2). */
const PRICE_PATTERN = /^\d{1,8}(\.\d{1,2})?$/

export function isValidPrice(value: string): boolean {
  return PRICE_PATTERN.test(value.trim())
}

export function isValidImageUrl(value: string): boolean {
  const url = value.trim()
  if (!url || url.length > ITEM_LIMITS.imageUrl || /\s/.test(url)) return false
  return /^https?:\/\//.test(url) || (url.startsWith('/') && !url.startsWith('//'))
}

/** "3.5" → "3.50" without arithmetic (display/edit only; the server stores the value). */
export function normalisePrice(value: string): string {
  const [pounds, pence = ''] = value.trim().split('.')
  return `${String(Number.parseInt(pounds, 10))}.${pence.padEnd(2, '0')}`
}

export function valuesFromItem(item: AdminMenuItemOut): ItemFormValues {
  return {
    name: item.name,
    description: item.description,
    price: item.price,
    image_url: item.image_url,
    category: item.category,
    is_available: item.is_available,
  }
}

/**
 * Quick feedback on a chosen photo (FR18): JPEG, PNG or WebP within the size limit.
 * Returns a message, or null if it looks fine. The server checks the real file content.
 */
export function checkImageFile(file: File): string | null {
  if (!(IMAGE_UPLOAD_TYPES as readonly string[]).includes(file.type)) {
    return 'Choose a JPEG, PNG or WebP image.'
  }
  if (file.size > MAX_IMAGE_UPLOAD_MB * 1024 * 1024) {
    return `That image is too large. The limit is ${MAX_IMAGE_UPLOAD_MB} MB.`
  }
  if (file.size === 0) return 'That file is empty. Please choose another.'
  return null
}

/** `hasPhoto`: a photo will be uploaded, so the image URL isn't needed. */
export function validateItem(
  values: ItemFormValues,
  categories: CategoryOptionOut[],
  { hasPhoto = false }: { hasPhoto?: boolean } = {},
): ItemFieldErrors {
  const errors: ItemFieldErrors = {}
  const name = values.name.trim()
  if (!name || name.length > ITEM_LIMITS.name) errors.name = ITEM_FIELD_MESSAGES.name
  if (!values.description.trim()) errors.description = ITEM_FIELD_MESSAGES.description
  if (!isValidPrice(values.price)) errors.price = ITEM_FIELD_MESSAGES.price
  if (!hasPhoto && !isValidImageUrl(values.image_url)) errors.image_url = ITEM_FIELD_MESSAGES.image_url
  if (!categories.some((category) => category.code === values.category)) {
    errors.category = ITEM_FIELD_MESSAGES.category
  }
  return errors
}

/**
 * The body for `POST /api/admin/menu-items` (UC-12). Call after `validateItem`. With
 * `withPhoto`, `image_url` is left out: the server stores a placeholder until the photo
 * is uploaded straight after.
 */
export function toCreateRequest(
  values: ItemFormValues,
  { withPhoto = false }: { withPhoto?: boolean } = {},
): MenuItemCreate {
  const request: MenuItemCreate = {
    name: values.name.trim(),
    description: values.description.trim(),
    price: normalisePrice(values.price),
    image_url: values.image_url.trim(),
    category: values.category,
    is_available: values.is_available,
  }
  if (withPhoto) delete request.image_url
  return request
}

/** Only the fields that changed, for `PATCH …/{id}` (Open question 13). */
export function toUpdateRequest(original: ItemFormValues, values: ItemFormValues): MenuItemUpdate {
  const next = toCreateRequest(values)
  const before = toCreateRequest(original)
  const changes: MenuItemUpdate = {}
  if (next.name !== before.name) changes.name = next.name
  if (next.description !== before.description) changes.description = next.description
  if (next.price !== before.price) changes.price = next.price
  if (next.image_url !== before.image_url) changes.image_url = next.image_url ?? null
  if (next.category !== before.category) changes.category = next.category
  if (next.is_available !== before.is_available) changes.is_available = next.is_available
  return changes
}

export function isDirty(original: ItemFormValues, values: ItemFormValues): boolean {
  return (Object.keys(original) as (keyof ItemFormValues)[]).some(
    (key) => original[key] !== values[key],
  )
}

/**
 * Field errors from a 422. `invalid_price` → price; `validation_error` → the field
 * names in `fields[].loc`; `invalid_menu_item` → matched from the message, which names
 * the field ("The item's name is required."). Unmatched errors return {}.
 */
export function serverItemErrors(error: ApiError): ItemFieldErrors {
  if (error.code === 'invalid_price') return { price: error.message }
  const errors: ItemFieldErrors = {}
  if (error.code === 'validation_error') {
    for (const entry of error.detail.fields ?? []) {
      const name = typeof entry === 'string' ? entry : String(entry.loc[entry.loc.length - 1])
      if ((ITEM_FIELD_ORDER as string[]).includes(name)) {
        errors[name as ItemField] = ITEM_FIELD_MESSAGES[name as ItemField]
      }
    }
    return errors
  }
  if (error.code === 'invalid_menu_item') {
    const message = error.message.toLowerCase()
    if (message.includes('image url')) errors.image_url = error.message
    else if (message.includes('category')) errors.category = error.message
    else if (message.includes('description')) errors.description = error.message
    else if (message.includes('name')) errors.name = error.message
  }
  return errors
}
