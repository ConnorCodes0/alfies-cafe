import { Link } from 'react-router-dom'
import { FullPageMessage } from './FullPageMessage'

export const NOT_AUTHORISED_TEXT = "You're not permitted to use this part of the admin area."

/** 403 `forbidden` in the admin area (NFR7, ui-design §7.6). */
export function NotAuthorised() {
  return (
    <FullPageMessage
      icon="⊘"
      heading="Not authorised"
      action={
        <Link to="/admin/login" className="button">
          Back to login
        </Link>
      }
    >
      <p>{NOT_AUTHORISED_TEXT}</p>
    </FullPageMessage>
  )
}
