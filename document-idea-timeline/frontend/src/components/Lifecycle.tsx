// Detail for one idea: a one-line story, then every notable change as a
// timeline entry with the exact sentence and a word diff.

import type { DiffOp, DocVersion, IdeaResult } from '../api'
import { COMMITMENT_META, EVENT_META, NOTABLE } from '../events'

interface Props {
  idea: IdeaResult
  versions: DocVersion[]
  selectedVersion: number
  onSelectVersion: (v: number) => void
}

export function Lifecycle({ idea, versions, selectedVersion, onSelectVersion }: Props) {
  const events = idea.cells.filter((c) => NOTABLE.includes(c.event))
  const last = idea.cells[idea.cells.length - 1]
  // If the idea is gone or ruled out in the latest version, offer back the last
  // wording that still *committed* to it ("nice-to-have if time allows"), not
  // the sentence that ruled it out: that's the text you'd want to restore.
  const lost = !last.present || last.commitment === 'excluded'
  const lastCommitted = lost
    ? [...idea.cells].reverse().find((c) => c.present && c.commitment !== 'excluded' && c.sentence)
    : undefined
  const lostWording = lastCommitted?.sentence
    ? { version: lastCommitted.version, text: lastCommitted.sentence.text }
    : null

  return (
    <section className="panel lifecycle" aria-live="polite">
      <h2>“{idea.text}”</h2>
      <p className="summary">{idea.summary}</p>

      {lostWording && (
        <div className="recover">
          <span>
            Last committed wording (<b>{versions[lostWording.version].label}</b>): “{lostWording.text}”
          </span>
          <button onClick={() => navigator.clipboard?.writeText(lostWording.text)}>Copy wording</button>
        </div>
      )}

      {events.length === 0 && <p className="muted">No version states this clearly. Try other words, or lower the relevance bar.</p>}

      <ol className="events">
        {events.map((c) => {
          const v = versions[c.version]
          const ev = EVENT_META[c.event]
          return (
            <li key={c.version} className={c.version === selectedVersion ? 'current' : undefined}>
              <button className="event-head" onClick={() => onSelectVersion(c.version)}>
                <span className={`badge ev-${c.event}`}>{ev.glyph} {ev.label}</span>
                <span className="when">{v.label}{v.date ? ` · ${v.date}` : ''}</span>
                {c.present && c.commitment && (
                  <span className={`pill ${COMMITMENT_META[c.commitment].className}`}>{COMMITMENT_META[c.commitment].label}</span>
                )}
              </button>
              {v.note && <div className="note">{v.note}</div>}
              {c.present && c.diff ? (
                <blockquote><Diff ops={c.diff} /></blockquote>
              ) : c.present && c.sentence ? (
                <blockquote>{c.sentence.text}</blockquote>
              ) : c.last_seen ? (
                <blockquote className="gone">Was: {c.last_seen.text}</blockquote>
              ) : null}
              {c.notes.map((n) => <div key={n} className="why">{n}</div>)}
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function Diff({ ops }: { ops: DiffOp[] }) {
  return (
    <>
      {ops.map((o, i) =>
        o.op === 'eq' ? <span key={i}>{o.text}</span>
          : o.op === 'del' ? <del key={i}>{o.text}</del>
            : <ins key={i}>{o.text}</ins>,
      )}
    </>
  )
}
