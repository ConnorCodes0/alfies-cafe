/** Client Q5, FR6: the word "Unavailable" plus an icon, never colour alone (ui-design §6). */
export function UnavailableBadge() {
  return (
    <span className="unavailable-badge">
      <span aria-hidden="true">⊘ </span>Unavailable
    </span>
  )
}
