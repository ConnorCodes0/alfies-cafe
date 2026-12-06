/**
 * Client-side checks on the checkout form, for quick feedback only: the server validates
 * again and decides (client Q1, FR16, NFR12). Limits match `backend/app/services/orders.py`
 * and ui-design §5.5.
 */
import type { ApiError } from '../api/client'

export const LIMITS = { name: 100, email: 254, phone: 30, notes: 500 } as const

export type FieldName = 'customer_name' | 'customer_email' | 'customer_phone' | 'notes'
export type FieldErrors = Partial<Record<FieldName, string>>

export const FIELD_ORDER: FieldName[] = [
  'customer_name',
  'customer_email',
  'customer_phone',
  'notes',
]

export const FIELD_MESSAGES: Record<FieldName, string> = {
  customer_name: 'Enter your name',
  customer_email: 'Enter a valid email address',
  customer_phone: 'Enter a valid phone number, or leave it blank',
  notes: `Notes can be up to ${LIMITS.notes} characters`,
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const PHONE_PATTERN = /^\+?[0-9 ()-]{6,30}$/

export interface FormValues {
  name: string
  email: string
  phone: string
  notes: string
}

export function validateDetails(values: FormValues): FieldErrors {
  const errors: FieldErrors = {}
  const name = values.name.trim()
  const email = values.email.trim()
  const phone = values.phone.trim()
  if (!name || name.length > LIMITS.name) errors.customer_name = FIELD_MESSAGES.customer_name
  if (!email || email.length > LIMITS.email || !EMAIL_PATTERN.test(email)) {
    errors.customer_email = FIELD_MESSAGES.customer_email
  }
  if (phone && !PHONE_PATTERN.test(phone)) errors.customer_phone = FIELD_MESSAGES.customer_phone
  if (values.notes.trim().length > LIMITS.notes) errors.notes = FIELD_MESSAGES.notes
  return errors
}

/** Field names from a 422 (`invalid_customer_details` lists names; `validation_error` locs).
 * Only names are used, never submitted values (NFR12). */
export function serverFieldErrors(error: ApiError): FieldErrors {
  const errors: FieldErrors = {}
  for (const entry of error.detail.fields ?? []) {
    const name = typeof entry === 'string' ? entry : String(entry.loc[entry.loc.length - 1])
    if ((FIELD_ORDER as string[]).includes(name)) {
      errors[name as FieldName] = FIELD_MESSAGES[name as FieldName]
    }
  }
  return errors
}
