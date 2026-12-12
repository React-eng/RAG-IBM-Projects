import { useEffect, useState } from 'react'

/** Returns `value`, but only after it has stopped changing for `ms` milliseconds.
 *  Used so the tests re-run when you pause typing, not on every single key. */
export function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return debounced
}
