import { useId, useState, type FormEvent } from 'react'

interface Props {
  itemName: string
  onSubmit: (rating: number) => void | Promise<void>
  disabled?: boolean
}

/**
 * Rate one item, 1-5 stars. A real radio group under the hood, so arrow keys move
 * between stars; choosing a star only selects it, and "Send rating" submits it (so an
 * arrow key press can't send a rating by accident).
 */
export function StarInput({ itemName, onSubmit, disabled = false }: Props) {
  const [selected, setSelected] = useState<number | null>(null)
  const name = useId()

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (selected !== null) void onSubmit(selected)
  }

  return (
    <form className="star-input" onSubmit={handleSubmit}>
      <fieldset disabled={disabled}>
        <legend className="visually-hidden">Rate {itemName}</legend>
        <div className="star-input__stars">
          {[1, 2, 3, 4, 5].map((star) => (
            <label
              key={star}
              className={`star-input__star${selected !== null && star <= selected ? ' is-on' : ''}`}
            >
              <input
                type="radio"
                name={name}
                value={star}
                checked={selected === star}
                onChange={() => setSelected(star)}
                className="visually-hidden"
              />
              <span aria-hidden="true">{selected !== null && star <= selected ? '★' : '☆'}</span>
              <span className="visually-hidden">
                {star} {star === 1 ? 'star' : 'stars'}
              </span>
            </label>
          ))}
        </div>
        <button type="submit" className="button button--small" disabled={selected === null}>
          Send rating
        </button>
      </fieldset>
    </form>
  )
}
