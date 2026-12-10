export const MIN_QUANTITY = 1
export const MAX_QUANTITY = 99

interface Props {
  value: number
  itemName: string
  onChange: (quantity: number) => void
  /** At quantity 1 the "−" button becomes a bin that calls this (basket lines). */
  onRemove?: () => void
  disabled?: boolean
  /** FR6: an unavailable basket line can be reduced or removed, not increased. */
  disableIncrease?: boolean
}

/** − [n] + with 44 × 44 px buttons; quantity 1-99 (ui-design §4). */
export function QuantityStepper({
  value,
  itemName,
  onChange,
  onRemove,
  disabled = false,
  disableIncrease = false,
}: Props) {
  const atMin = value <= MIN_QUANTITY
  const showBin = atMin && onRemove !== undefined
  return (
    <div className="stepper" role="group" aria-label={`Quantity of ${itemName}`}>
      {showBin ? (
        <button
          type="button"
          className="stepper__button"
          onClick={onRemove}
          disabled={disabled}
          aria-label={`Remove ${itemName}`}
        >
          <span aria-hidden="true">🗑</span>
        </button>
      ) : (
        <button
          type="button"
          className="stepper__button"
          onClick={() => onChange(value - 1)}
          disabled={disabled || atMin}
          aria-label={`Decrease quantity of ${itemName}`}
        >
          <span aria-hidden="true">−</span>
        </button>
      )}
      <output className="stepper__value" aria-live="polite">
        {value}
      </output>
      <button
        type="button"
        className="stepper__button"
        onClick={() => onChange(value + 1)}
        disabled={disabled || disableIncrease || value >= MAX_QUANTITY}
        aria-label={`Increase quantity of ${itemName}`}
      >
        <span aria-hidden="true">+</span>
      </button>
    </div>
  )
}
