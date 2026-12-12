// The full text of one version, with the retrieved passage and the
// idea-carrying sentence highlighted: this is the "citation" for the cell.

import { useEffect, useRef } from 'react'
import type { Cell, DocVersion } from '../api'

interface Props {
  version: DocVersion
  cell: Cell | null
}

export function VersionText({ version, cell }: Props) {
  const markRef = useRef<HTMLElement>(null)
  useEffect(() => {
    markRef.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [version.id, cell?.sentence?.start])

  const text = version.text
  // Only highlight when the idea is actually present; for absent cells the
  // "best passage" is just the least-bad match and would mislead.
  const p = cell?.present ? cell.passage : undefined
  const s = cell?.present ? cell.sentence : undefined

  let body: React.ReactNode = text
  if (p && s) {
    body = (
      <>
        {text.slice(0, p.start)}
        <span className="passage">
          {text.slice(p.start, s.start)}
          <mark ref={markRef}>{text.slice(s.start, s.end)}</mark>
          {text.slice(s.end, p.end)}
        </span>
        {text.slice(p.end)}
      </>
    )
  }

  return (
    <section className="panel version-text">
      <h2>
        {version.label}
        {version.date && <small> · {version.date}</small>}
        {version.note && <small> · {version.note}</small>}
      </h2>
      {cell && !cell.present && (
        <p className="muted">The idea isn't stated in this version (best match {cell.score.toFixed(2)} is under the bar).</p>
      )}
      <pre>{body}</pre>
    </section>
  )
}
