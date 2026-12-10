import { Link } from 'react-router-dom'
import { useBasket } from '../state/basketContext'
import { Money } from './Money'

/** Desktop side panel (> 1024 px): the same API data as the basket page, read-only. */
export function BasketPanel() {
  const { basket } = useBasket()
  return (
    <aside className="basket-panel" aria-labelledby="basket-panel-heading">
      <h2 id="basket-panel-heading">Your basket</h2>
      {!basket || basket.is_empty ? (
        <p className="muted">Your basket is empty.</p>
      ) : (
        <>
          <ul className="basket-panel__lines">
            {basket.items.map((line) => (
              <li key={line.item_id}>
                <span>
                  {line.quantity} × {line.name}
                  {!line.is_available && <span className="warning-text"> (⚠ unavailable)</span>}
                </span>
                <Money value={line.subtotal} />
              </li>
            ))}
          </ul>
          <p className="basket-panel__total">
            <span>Total</span> <Money value={basket.total} />
          </p>
        </>
      )}
      <Link to="/basket" className="button button--secondary button--block">
        View basket
      </Link>
      {basket?.can_checkout && (
        <Link to="/checkout" className="button button--block">
          Checkout
        </Link>
      )}
    </aside>
  )
}
