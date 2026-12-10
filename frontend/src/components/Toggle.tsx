import { Spinner } from './Spinner'

interface Props {
  checked: boolean
  onChange: (checked: boolean) => void
  /** Accessible name, e.g. "Porridge available". */
  label: string
  busy?: boolean
  disabled?: boolean
}

/**
 * On/off switch (UC-14). The state is also shown as text ("On"/"Off"), not colour alone
 * (ui-design §8). While `busy` the switch is disabled and shows a spinner.
 */
export function Toggle({ checked, onChange, label, busy = false, disabled = false }: Props) {
  return (
    <span className="toggle">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        aria-busy={busy || undefined}
        className={`toggle__switch${checked ? ' toggle__switch--on' : ''}`}
        disabled={disabled || busy}
        onClick={() => onChange(!checked)}
      >
        <span className="toggle__thumb" aria-hidden="true" />
      </button>
      <span className="toggle__text" aria-hidden="true">
        {checked ? 'On' : 'Off'}
      </span>
      {busy && <Spinner />}
    </span>
  )
}
