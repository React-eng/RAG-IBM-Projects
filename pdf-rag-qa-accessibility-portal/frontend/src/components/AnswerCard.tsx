import { useState } from 'react'
import type { Source } from '../api'

export interface Turn {
  id: number
  question: string
  answer?: string
  sources?: Source[]
  error?: string
}

/** One question + answer, with expandable page citations. */
export function AnswerCard({ turn }: { turn: Turn }) {
  const [open, setOpen] = useState(false)

  return (
    <article className="turn">
      <p className="turn__q">{turn.question}</p>
      {turn.error ? (
        <p className="turn__error">{turn.error}</p>
      ) : turn.answer === undefined ? (
        <p className="turn__loading">Thinking…</p>
      ) : (
        <>
          <p className="turn__a">{turn.answer}</p>
          {turn.sources && turn.sources.length > 0 && (
            <div className="sources">
              <button className="link" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
                {open ? 'Hide' : 'Show'} sources (pages {[...new Set(turn.sources.map((s) => s.page))].join(', ')})
              </button>
              {open && (
                <ul>
                  {turn.sources.map((s, i) => (
                    <li key={i}>
                      <span className="badge">p. {s.page}</span> {s.snippet}…
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </>
      )}
    </article>
  )
}
