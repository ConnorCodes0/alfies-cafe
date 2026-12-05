import { createContext, useContext } from 'react'

export interface ToastMessage {
  id: number
  text: string
}

export interface ToastContextValue {
  toast: ToastMessage | null
  showToast: (text: string) => void
  dismissToast: () => void
}

export const ToastContext = createContext<ToastContextValue | null>(null)

export function useToast(): ToastContextValue {
  const value = useContext(ToastContext)
  if (!value) throw new Error('useToast must be used inside ToastProvider')
  return value
}
