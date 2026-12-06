import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { deleteMenuItem, requestDelete } from '../api/admin'
import { ApiError, errorMessage } from '../api/client'
import { Spinner } from './Spinner'

export const CONFIRMATION_EXPIRED_TEXT = 'This confirmation expired. Please confirm again.'

interface Props {
  itemId: number
  name: string
  /** From `POST …/{id}/delete-request`; held only here, never stored elsewhere. */
  confirmationToken: string
  onCancel: () => void
  onDeleted: () => void
  /** 404: someone else already deleted it. */
  onGone: () => void
}

/**
 * FR19 / UC-13 delete confirmation (ui-design §7.4). Nothing is deleted until
 * [Delete item]; Cancel or Esc sends no request. Focus is trapped inside while open.
 */
export function ConfirmDeleteModal({
  itemId,
  name,
  confirmationToken,
  onCancel,
  onDeleted,
  onGone,
}: Props) {
  const [token, setToken] = useState(confirmationToken)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDivElement>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    cancelRef.current?.focus()
  }, [])

  const handleConfirm = async () => {
    if (busy) return
    setBusy(true)
    setMessage(null)
    try {
      await deleteMenuItem(itemId, token)
      onDeleted()
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) {
        onGone()
        return
      }
      if (caught instanceof ApiError && (caught.status === 409 || caught.status === 428)) {
        // The token expired (5 min) or was rejected: get a fresh one silently.
        setMessage(CONFIRMATION_EXPIRED_TEXT)
        try {
          const fresh = await requestDelete(itemId)
          setToken(fresh.confirmation_token)
        } catch (again) {
          if (again instanceof ApiError && again.status === 404) {
            onGone()
            return
          }
          setMessage(errorMessage(again))
        }
      } else if (!(caught instanceof ApiError && caught.isAdminAuthError)) {
        setMessage(errorMessage(caught))
      }
      setBusy(false)
    }
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      event.preventDefault()
      if (!busy) onCancel()
      return
    }
    if (event.key !== 'Tab') return
    const focusable = dialogRef.current?.querySelectorAll<HTMLElement>('button:not([disabled])')
    if (!focusable || focusable.length === 0) {
      event.preventDefault()
      return
    }
    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

  return (
    <div className="modal-backdrop">
      <div
        ref={dialogRef}
        className="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="delete-title"
        aria-describedby="delete-text"
        onKeyDown={handleKeyDown}
      >
        <h2 id="delete-title">Delete &ldquo;{name}&rdquo;?</h2>
        <p id="delete-text">
          It will be removed from the menu and from any open baskets. Past orders keep it.
          Tip: use &ldquo;Available&rdquo; to hide it temporarily.
        </p>
        {message && (
          <p className="field__error" role="alert">
            {message}
          </p>
        )}
        <div className="modal__actions">
          <button
            ref={cancelRef}
            type="button"
            className="button button--secondary"
            onClick={onCancel}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button--danger"
            onClick={() => void handleConfirm()}
            disabled={busy}
          >
            {busy ? <Spinner label="Deleting…" /> : 'Delete item'}
          </button>
        </div>
      </div>
    </div>
  )
}
