import type { ReactNode } from 'react'

type Variant = 'info' | 'warning' | 'error' | 'success'

const ICONS: Record<Variant, string> = {
  info: 'ℹ',
  warning: '⚠',
  error: '✖',
  success: '✔',
}

interface Props {
  variant: Variant
  title: string
  children?: ReactNode
  action?: ReactNode
}

/** Icon + title + text (+ action). Errors use role="alert", others role="status". */
export function Banner({ variant, title, children, action }: Props) {
  return (
    <div className={`banner banner--${variant}`} role={variant === 'error' ? 'alert' : 'status'}>
      <span className="banner__icon" aria-hidden="true">
        {ICONS[variant]}
      </span>
      <div className="banner__body">
        <p className="banner__title">{title}</p>
        {children && <div className="banner__text">{children}</div>}
        {action && <div className="banner__action">{action}</div>}
      </div>
    </div>
  )
}
