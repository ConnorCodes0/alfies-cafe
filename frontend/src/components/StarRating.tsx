/**
 * FR5: read-only 1-5 stars with half stars plus the number, or "No ratings yet".
 * Screen readers get "Rated 4.5 out of 5".
 */
export function StarRating({ value, compact = false }: { value: string | null; compact?: boolean }) {
  if (value === null || value === '') {
    return <span className="star-rating star-rating--none">No ratings yet</span>
  }
  const rating = Math.min(5, Math.max(0, Number(value)))
  // Round to the nearest half star for the picture; the number shows the exact value.
  const filledPercent = (Math.round(rating * 2) / 2 / 5) * 100
  return (
    <span className="star-rating">
      <span className="star-rating__stars" role="img" aria-label={`Rated ${value} out of 5`}>
        <span className="star-rating__empty" aria-hidden="true">
          ★★★★★
        </span>
        <span
          className="star-rating__filled"
          aria-hidden="true"
          style={{ width: `${filledPercent}%` }}
        >
          ★★★★★
        </span>
      </span>
      <span className="star-rating__number" aria-hidden="true">
        {value}
      </span>
      {!compact && <span className="visually-hidden"> stars</span>}
    </span>
  )
}
