import { Link } from 'react-router-dom'
import { pluralise } from '../lib/format'
import { useBasket } from '../state/basketContext'
import { useSession } from '../state/sessionContext'

/** Café name, "Table N" (from the session) and the basket icon with its item count. */
export function AppHeader() {
  const { tableNumber } = useSession()
  const { basket } = useBasket()
  const count = basket?.item_count ?? 0
  return (
    <header className="app-header">
      <div className="app-header__inner">
        <Link to="/menu" className="app-header__brand">
          Alfie&apos;s Café
        </Link>
        {tableNumber !== null && <span className="app-header__table">Table {tableNumber}</span>}
        <Link
          to="/basket"
          className="app-header__basket"
          aria-label={`Basket, ${pluralise(count, 'item')}`}
        >
          <span aria-hidden="true">🛒</span>
          <span className="app-header__badge" aria-hidden="true">
            {count}
          </span>
        </Link>
      </div>
    </header>
  )
}
