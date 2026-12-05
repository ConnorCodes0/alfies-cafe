import { useToast } from '../state/toastContext'

/** Short messages ("Added to basket", "You're offline"), announced politely, 4 s. */
export function Toast() {
  const { toast, dismissToast } = useToast()
  return (
    <div className="toast-region" aria-live="polite" aria-atomic="true">
      {toast && (
        <div className="toast" key={toast.id}>
          <span>{toast.text}</span>
          <button
            type="button"
            className="toast__close"
            onClick={dismissToast}
            aria-label="Dismiss message"
          >
            <span aria-hidden="true">×</span>
          </button>
        </div>
      )}
    </div>
  )
}
