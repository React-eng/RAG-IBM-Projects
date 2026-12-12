// The ideas x versions grid: the whole history of every idea at a glance.
//
// Cell colour  = commitment of the best-matching sentence (must / should / maybe / out of scope),
// Cell opacity = retrieval score (how clearly the version states it),
// Cell glyph   = what changed since the previous version (introduced, softened, removed...).

import type { DocVersion, IdeaResult } from '../api'
import { COMMITMENT_META, EVENT_META } from '../events'

interface Props {
  versions: DocVersion[]
  ideas: IdeaResult[]
  selected: { ideaId: string; version: number } | null
  onSelect: (ideaId: string, version: number) => void
}

export function Heatmap({ versions, ideas, selected, onSelect }: Props) {
  return (
    <div className="heatmap-wrap">
      <table className="heatmap">
        <thead>
          <tr>
            <th scope="col" className="idea-col">Idea</th>
            {versions.map((v, i) => (
              <th scope="col" key={v.id} title={[v.date, v.note].filter(Boolean).join(' · ')}>
                <span className="vlabel">{v.label}</span>
                {v.date && <span className="vdate">{v.date.slice(5)}</span>}
                <span className="sr-only">version {i + 1}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ideas.map((idea) => (
            <tr key={idea.id}>
              <th scope="row" className="idea-col">
                <button className="link" onClick={() => onSelect(idea.id, latestInteresting(idea))}>
                  {idea.text}
                </button>
              </th>
              {idea.cells.map((cell) => {
                const ev = EVENT_META[cell.event]
                const com = cell.present && cell.commitment ? COMMITMENT_META[cell.commitment] : null
                const isSel = selected?.ideaId === idea.id && selected.version === cell.version
                // Opacity grows with the score so faint matches look faint.
                const strength = cell.present ? 0.45 + Math.min(cell.score, 0.8) * 0.7 : 1
                const label = `${idea.text}, ${versions[cell.version].label}: ${ev.label}` +
                  (com ? `, ${com.label}` : '') + `, score ${cell.score.toFixed(2)}`
                return (
                  <td key={cell.version}>
                    <button
                      className={`cell ${com ? com.className : 'c-absent'} ${isSel ? 'sel' : ''} ev-${cell.event}`}
                      style={{ opacity: strength }}
                      aria-label={label}
                      title={label}
                      onClick={() => onSelect(idea.id, cell.version)}
                    >
                      {ev.glyph}
                    </button>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** When an idea row is clicked, jump to its most recent non-steady event. */
function latestInteresting(idea: IdeaResult): number {
  for (let i = idea.cells.length - 1; i >= 0; i--) {
    const e = idea.cells[i].event
    if (e !== 'steady' && e !== 'absent') return i
  }
  return idea.cells.length - 1
}

export function Legend() {
  return (
    <div className="legend" aria-label="Legend">
      {(['must', 'should', 'stated', 'maybe', 'excluded'] as const).map((c) => (
        <span key={c}><i className={`swatch ${COMMITMENT_META[c].className}`} />{COMMITMENT_META[c].label}</span>
      ))}
      <span><i className="swatch c-absent" />not stated</span>
      <span className="sep" />
      {(['introduced', 'softened', 'firmed', 'excluded', 'moved', 'reworded', 'removed', 'returned'] as const).map((e) => (
        <span key={e} title={EVENT_META[e].help}><b>{EVENT_META[e].glyph}</b> {EVENT_META[e].label.toLowerCase()}</span>
      ))}
    </div>
  )
}
