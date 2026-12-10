/**
 * Display formatting only. Nothing here calculates a price or total: the API does that
 * (FR13, CLAUDE.md money rules).
 */

/** "3.4" / "3.40" from the API -> "£3.40". Formats the string; doesn't do arithmetic. */
export function formatMoney(value: string): string {
  const match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim())
  if (!match) return `£${value}`
  const [, sign, pounds, pence = ''] = match
  const groupedPounds = pounds.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  return `${sign}£${groupedPounds}.${pence.padEnd(2, '0')}`
}

/** "m:ss" for a countdown in whole seconds (admin login lockout, ui-design §7.1). */
export function formatCountdown(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

export function pluralise(count: number, singular: string, plural = `${singular}s`): string {
  return `${count} ${count === 1 ? singular : plural}`
}

/** Plain-English reason for a basket/checkout problem from the API. */
export function problemText(problem: { name: string; reason: string }): string {
  if (problem.reason === 'unavailable') return `${problem.name} is no longer available`
  return `${problem.name} can't be ordered right now`
}
