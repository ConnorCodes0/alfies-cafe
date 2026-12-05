import { Link } from 'react-router-dom'
import { pluralise } from '../lib/format'
import { useBasket } from '../state/basketContext'
import { Money } from './Money'

/** Phone/tablet sticky bar: "View basket · 3 items · £12.40". Hidden when empty. The
 * count and total come from the API (FR13) and are announced when they change. */
export function BasketBar() {
  const { basket } = useBasket()
  const visible = basket !== null && !basket.is_empty
  return (
    <footer className="basket-bar" hidden={!visible}>
      <div aria-live="polite">
        {visible && (
          <Link to="/basket" className="basket-bar__link">
            <span>View basket</span>
            <span>
              {pluralise(basket.item_count, 'item')} · <Money value={basket.total} />
            </span>
          </Link>
        )}
      </div>
    </footer>
  )
}
