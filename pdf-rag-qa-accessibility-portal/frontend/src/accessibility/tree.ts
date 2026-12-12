// Helpers for working with the PDF tag tree, the same way you'd work with a DOM tree.
import type { A11yIssue, TagNode } from '../api'

export function indexTree(root: TagNode | null): Map<string, TagNode> {
  const map = new Map<string, TagNode>()
  const visit = (n: TagNode) => {
    map.set(n.id, n)
    n.children.forEach(visit)
  }
  if (root) visit(root)
  return map
}

/** Parent ids for every node, so a selection can expand its ancestors. */
export function parentMap(root: TagNode | null): Map<string, string> {
  const map = new Map<string, string>()
  const visit = (n: TagNode) =>
    n.children.forEach((c) => {
      map.set(c.id, n.id)
      visit(c)
    })
  if (root) visit(root)
  return map
}

export function allText(n: TagNode): string {
  if (n.actualText) return n.actualText
  return [n.text, ...n.children.map(allText)].filter(Boolean).join(' ').trim()
}

export function issuesByNode(issues: A11yIssue[]): Map<string, A11yIssue[]> {
  const map = new Map<string, A11yIssue[]>()
  for (const i of issues) {
    if (!i.nodeId) continue
    map.set(i.nodeId, [...(map.get(i.nodeId) ?? []), i])
  }
  return map
}

export interface ReadingItem {
  nodeId: string
  kind: string // what a screen reader would announce first
  text: string
  missing?: boolean // e.g. a graphic with no alt text
}

/**
 * Linearize the tree the way a screen reader walks it: headings, links and
 * graphics are announced as one unit; tables, lists and containers are entered.
 */
export function readingOrder(root: TagNode | null): ReadingItem[] {
  const out: ReadingItem[] = []
  if (!root) return out
  const byId = indexTree(root)

  const walk = (n: TagNode, ctx: { table?: { row: number; col: number } } = {}) => {
    const r = n.stdRole
    if (r === 'Artifact') return
    if (/^H[1-6]$/.test(r) || r === 'H') {
      out.push({ nodeId: n.id, kind: `Heading level ${r === 'H' ? '?' : r[1]}`, text: allText(n) })
      return
    }
    if (r === 'Figure' || r === 'Formula') {
      const alt = n.alt ?? n.actualText
      out.push({ nodeId: n.id, kind: r === 'Figure' ? 'Graphic' : 'Formula', text: alt ?? 'no alt text', missing: !alt })
      return
    }
    if (r === 'Link') {
      out.push({ nodeId: n.id, kind: 'Link', text: allText(n) || n.alt || 'no link text', missing: !allText(n) && !n.alt })
      return
    }
    if (r === 'Table') {
      const rows = collect(n, 'TR')
      const cols = Math.max(0, ...rows.map((row) => row.children.filter((c) => c.stdRole === 'TH' || c.stdRole === 'TD').length))
      out.push({ nodeId: n.id, kind: 'Table', text: `${rows.length} rows, ${cols} columns` })
      rows.forEach((row, ri) =>
        row.children
          .filter((c) => c.stdRole === 'TH' || c.stdRole === 'TD')
          .forEach((cell, ci) =>
            out.push({
              nodeId: cell.id,
              kind: cell.stdRole === 'TH' ? `Header, row ${ri + 1} col ${ci + 1}` : `Cell, row ${ri + 1} col ${ci + 1}`,
              text: allText(cell) || 'blank',
            }),
          ),
      )
      return
    }
    if (r === 'L') {
      out.push({ nodeId: n.id, kind: 'List', text: `${n.children.filter((c) => c.stdRole === 'LI').length} items` })
    }
    if (r === 'LI') {
      const body = n.children.filter((c) => c.stdRole !== 'Lbl')
      out.push({ nodeId: n.id, kind: 'List item', text: body.map(allText).join(' ') || allText(n) })
      return
    }
    for (const part of contentOf(n)) {
      if ('text' in part) out.push({ nodeId: n.id, kind: 'Text', text: part.text })
      else {
        const child = byId.get(part.nodeId)
        if (child) walk(child, ctx)
      }
    }
  }
  walk(root)
  return out
}

/** Text runs and child tags in reading order (falls back to children if the backend sent no order). */
export function contentOf(n: TagNode): TagNode['content'] {
  return n.content.length ? n.content : n.children.map((c) => ({ nodeId: c.id }))
}

function collect(n: TagNode, role: string): TagNode[] {
  const out: TagNode[] = []
  const visit = (x: TagNode) => {
    if (x.stdRole === role) out.push(x)
    else x.children.forEach(visit)
  }
  n.children.forEach(visit)
  return out
}
