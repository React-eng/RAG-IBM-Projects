import { useMemo, useState } from 'react'
import type { Doc } from '../api'

interface Props {
  docs: Doc[]
  onPick: (id: number) => void
}

/** Lets you choose the document you EXPECTED the search to return. */
export function ExpectedPicker({ docs, onPick }: Props) {
  const [filter, setFilter] = useState('')
  const shown = useMemo(() => {
    const f = filter.toLowerCase()
    return docs.filter((d) => !f || d.text.toLowerCase().includes(f) || d.topic.includes(f))
  }, [docs, filter])

  return (
    <div className="picker">
      <input
        className="filter"
        placeholder="Filter documents by word or topic…"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        aria-label="Filter documents"
      />
      <ul>
        {shown.map((d) => (
          <li key={d.id}>
            <button onClick={() => onPick(d.id)}>
              <span className="topic">{d.topic}</span> {d.text}
            </button>
          </li>
        ))}
        {shown.length === 0 && <li className="muted">No documents match.</li>}
      </ul>
    </div>
  )
}
