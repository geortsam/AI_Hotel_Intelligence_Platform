import { useEffect, useState } from 'react'

/**
 * The value, once it has stopped changing for `delayMs`.
 *
 * Search boxes that query the server use it so typing "Papadakis" sends one request rather
 * than nine. The first value is returned at once, so a page does not wait on mount.
 */
export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [settled, setSettled] = useState(value)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSettled(value)
    }, delayMs)
    return () => {
      window.clearTimeout(timer)
    }
  }, [value, delayMs])

  return settled
}
