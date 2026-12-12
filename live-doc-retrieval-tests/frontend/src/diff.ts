// A tiny text diff, good enough to describe "what did this edit change?".
//
// Between two test runs the user usually made one contiguous edit (typed,
// deleted or pasted in one place), so trimming the common prefix and suffix
// leaves exactly the removed and added text. No diff library needed.

export interface Edit {
  /** Where the edit starts in the old text. */
  at: number
  removed: string
  added: string
}

export function diffEdit(before: string, after: string): Edit {
  let start = 0
  const max = Math.min(before.length, after.length)
  while (start < max && before[start] === after[start]) start++

  let endB = before.length
  let endA = after.length
  while (endB > start && endA > start && before[endB - 1] === after[endA - 1]) {
    endB--
    endA--
  }
  return { at: start, removed: before.slice(start, endB), added: after.slice(start, endA) }
}

/** Short, single-line label for an edit, e.g.  − "3 weeks"  + "3 wks". */
export function describeEdit(e: Edit, max = 48): string {
  const clip = (s: string) => {
    const one = s.replace(/\s+/g, ' ').trim()
    return one.length > max ? one.slice(0, max - 1) + '…' : one
  }
  const parts: string[] = []
  if (e.removed.trim()) parts.push(`removed “${clip(e.removed)}”`)
  if (e.added.trim()) parts.push(`added “${clip(e.added)}”`)
  return parts.join(' · ') || 'whitespace change'
}
