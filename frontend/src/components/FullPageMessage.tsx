import type { ReactNode } from 'react'

interface Props {
  icon?: string
  heading: string
  children?: ReactNode
  action?: ReactNode
}

/** Invalid QR, session ended, not found, can't connect (ui-design §4). */
export function FullPageMessage({ icon = 'ℹ', heading, children, action }: Props) {
  return (
    <section className="full-page-message">
      <span className="full-page-message__icon" aria-hidden="true">
        {icon}
      </span>
      <h1>{heading}</h1>
      {children && <div className="full-page-message__text">{children}</div>}
      {action && <div className="full-page-message__action">{action}</div>}
    </section>
  )
}
