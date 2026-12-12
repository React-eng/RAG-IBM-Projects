import { useEffect, useMemo, useRef } from 'react'
import type { Span } from '../api'

/** Kinds of highlight, from weakest to strongest. When ranges overlap, the
 *  stronger kind wins (an answer sentence inside an evidence passage shows as
 *  "answer"). */
export type MarkKind = 'evidence' | 'guess' | 'buried' | 'conflict' | 'answer'
const PRIORITY: MarkKind[] = ['evidence', 'guess', 'buried', 'conflict', 'answer']

export interface Mark extends Span {
  kind: MarkKind
}

interface Props {
  value: string
  onChange: (v: string) => void
  marks: Mark[]
}

/**
 * A plain <textarea> with highlights drawn *behind* it.
 *
 * Textareas can't style parts of their text, so we render a "backdrop" div
 * with exactly the same font, padding and wrapping, containing the same text
 * with <mark> elements. The textarea on top has a transparent background, so
 * the coloured marks show through under the real, editable text. The two are
 * kept scrolled together.
 */
export function DraftEditor({ value, onChange, marks }: Props) {
  const areaRef = useRef<HTMLTextAreaElement>(null)
  const backRef = useRef<HTMLDivElement>(null)

  const segments = useMemo(() => toSegments(value, marks), [value, marks])

  // When the highlighted test changes, scroll its first mark into view.
  const firstMark = marks.length ? Math.min(...marks.map((m) => m.start)) : -1
  useEffect(() => {
    const back = backRef.current
    const area = areaRef.current
    if (!back || !area || firstMark < 0) return
    const el = back.querySelector('mark')
    if (!el) return
    const top = (el as HTMLElement).offsetTop
    if (top < area.scrollTop || top > area.scrollTop + area.clientHeight - 40) {
      area.scrollTop = Math.max(0, top - 80)
      back.scrollTop = area.scrollTop
    }
  }, [firstMark])

  return (
    <div className="editor">
      <div className="editor-backdrop" ref={backRef} aria-hidden="true">
        {segments.map((s, i) =>
          s.kind ? (
            <mark key={i} className={`m-${s.kind}`}>
              {s.text}
            </mark>
          ) : (
            <span key={i}>{s.text}</span>
          ),
        )}
        {/* A trailing newline in a textarea adds a line; mirror that. */}
        {'\n '}
      </div>
      <textarea
        ref={areaRef}
        className="editor-input"
        value={value}
        spellCheck
        aria-label="Draft"
        onChange={(e) => onChange(e.target.value)}
        onScroll={(e) => {
          if (backRef.current) backRef.current.scrollTop = e.currentTarget.scrollTop
        }}
      />
    </div>
  )
}

/** Cut the text at every mark boundary and give each piece its strongest kind. */
function toSegments(text: string, marks: Mark[]): { text: string; kind: MarkKind | null }[] {
  const valid = marks.filter((m) => m.start < m.end && m.end <= text.length)
  const cuts = new Set([0, text.length])
  for (const m of valid) {
    cuts.add(m.start)
    cuts.add(m.end)
  }
  const points = [...cuts].sort((a, b) => a - b)
  const out: { text: string; kind: MarkKind | null }[] = []
  for (let i = 0; i < points.length - 1; i++) {
    const [a, b] = [points[i], points[i + 1]]
    let kind: MarkKind | null = null
    for (const m of valid) {
      if (m.start <= a && m.end >= b && (!kind || PRIORITY.indexOf(m.kind) > PRIORITY.indexOf(kind))) {
        kind = m.kind
      }
    }
    out.push({ text: text.slice(a, b), kind })
  }
  return out
}
