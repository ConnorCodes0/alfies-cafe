import { Link } from 'react-router-dom'
import type { ItemSummary } from '../api/types'
import { formatMoney } from '../lib/format'
import { Money } from './Money'
import { StarRating } from './StarRating'
import { UnavailableBadge } from './UnavailableBadge'

/** The whole card is one link to the item. Unavailable items stay visible with a text
 * badge and a faded image (client Q5, FR6, ui-design §6). */
export function ItemCard({ item, variant = 'list' }: { item: ItemSummary; variant?: 'list' | 'mini' }) {
  const label = `${item.name}, ${formatMoney(item.price)}${item.is_available ? '' : ', unavailable'}`
  return (
    <Link
      to={`/item/${item.item_id}`}
      className={`item-card item-card--${variant}${item.is_available ? '' : ' is-unavailable'}`}
      aria-label={label}
    >
      <img className="item-card__image" src={item.image_url} alt="" loading="lazy" />
      <span className="item-card__body">
        <span className="item-card__name">{item.name}</span>
        <span className="item-card__meta">
          <Money value={item.price} />
          {variant === 'list' && <StarRating value={item.average_rating} compact />}
        </span>
        {!item.is_available && <UnavailableBadge />}
      </span>
    </Link>
  )
}
