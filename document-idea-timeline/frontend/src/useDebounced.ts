import { useEffect, useState } from 'react'

/** Returns `value`, but only after it has stopped changing for `ms` milliseconds.
 *  Used so typing in an idea box re-runs the analysis once, not per keystroke. */
export function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return debounced
}
