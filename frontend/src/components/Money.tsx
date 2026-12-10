import { formatMoney } from '../lib/format'

/** Shows a two-decimal money string from the API as £x.xx. Formats only, never calculates. */
export function Money({ value, className }: { value: string; className?: string }) {
  return <span className={className ?? 'money'}>{formatMoney(value)}</span>
}
