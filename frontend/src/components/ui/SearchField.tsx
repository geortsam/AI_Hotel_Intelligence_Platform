import { useId } from 'react'
import { Search } from 'lucide-react'

import styles from './SearchField.module.css'

export interface SearchFieldProps {
  /** The visible label. Searches are labelled, never placeholder-only. */
  readonly label: string
  readonly value: string
  readonly onChange: (value: string) => void
  readonly placeholder?: string
  /** The server's own bound; typing past it is stopped here rather than refused there. */
  readonly maxLength?: number
  /** Names the landmark, e.g. "Search guests". */
  readonly landmarkLabel?: string
}

/**
 * A labelled search box inside a `role="search"` landmark, answered by the server.
 *
 * The caller debounces: this component only reports what was typed.
 */
export function SearchField({
  label,
  value,
  onChange,
  placeholder,
  maxLength = 100,
  landmarkLabel,
}: SearchFieldProps) {
  const id = useId()
  return (
    <div role="search" className={styles.field} aria-label={landmarkLabel ?? label}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>
      <div className={styles.wrap}>
        <Search className={styles.icon} size={15} aria-hidden="true" />
        <input
          id={id}
          className={styles.input}
          type="search"
          inputMode="search"
          autoComplete="off"
          placeholder={placeholder}
          value={value}
          maxLength={maxLength}
          onChange={(event) => {
            onChange(event.target.value)
          }}
        />
      </div>
    </div>
  )
}
