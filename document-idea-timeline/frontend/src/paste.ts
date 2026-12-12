// Parse pasted versions. Each version starts with a marker line:
//
//   === v1 ===
//   ...text...
//   === v2 (after review) ===
//   ...text...
//
// Text before the first marker is ignored. This keeps "paste mode" usable for
// documents that don't live in git (Google Doc exports, saved drafts...).

import type { DocVersion } from './api'

const MARKER = /^===\s*(.+?)\s*===\s*$/

export function parsePasted(raw: string): DocVersion[] {
  const versions: DocVersion[] = []
  let current: { label: string; lines: string[] } | null = null
  const push = () => {
    if (current && current.lines.join('').trim()) {
      versions.push({
        id: `p${versions.length + 1}`,
        label: current.label.slice(0, 60),
        text: current.lines.join('\n').trim() + '\n',
      })
    }
  }
  for (const line of raw.split('\n')) {
    const m = MARKER.exec(line)
    if (m) {
      push()
      current = { label: m[1], lines: [] }
    } else if (current) {
      current.lines.push(line)
    }
  }
  push()
  return versions
}

/** Turn versions back into paste format (used to pre-fill the paste box). */
export function toPasteFormat(versions: DocVersion[]): string {
  return versions.map((v) => `=== ${v.label} ===\n${v.text.trimEnd()}\n`).join('\n')
}
