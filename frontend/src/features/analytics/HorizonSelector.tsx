import { useId } from 'react'

import styles from '@/features/dashboard/PeriodSelector.module.css'
import { SERVED_HORIZONS, type ServedHorizon } from '@/types/ml'

import own from './HorizonSelector.module.css'

export interface HorizonSelectorProps {
  readonly value: ServedHorizon
  readonly onChange: (horizon: ServedHorizon) => void
}

/**
 * How far ahead the demand estimate is made: 7, 14 or 28 days (R2.4).
 *
 * The same control as `PeriodSelector`, for the same reasons -- native radio inputs in a
 * `<fieldset>` named by a visually hidden `<legend>`, so the keyboard contract and the
 * announcements come from the platform rather than from hand-written ARIA -- and the same
 * styles, so the two choices on the analytics screen look like one family.
 *
 * Each option is a different model, not a different setting of one model: the server holds one
 * approved model per horizon, and the panel names the model that answered.
 */
export function HorizonSelector({ value, onChange }: HorizonSelectorProps) {
  const name = useId()

  return (
    <div className={own.selector}>
      <fieldset className={styles.group}>
        <legend className={styles.legend}>Forecast horizon</legend>
        <div className={styles.options}>
          {SERVED_HORIZONS.map((horizon) => (
            <label key={horizon} className={styles.option}>
              <input
                type="radio"
                className={styles.input}
                name={name}
                value={horizon}
                checked={value === horizon}
                onChange={() => {
                  onChange(horizon)
                }}
              />
              <span className={styles.optionLabel}>{horizon} days</span>
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  )
}
