import { createElement, useEffect, useRef, type ReactNode } from 'react'
import type { A11yIssue, TagNode } from '../api'
import { contentOf } from './tree'

/**
 * Renders the PDF tag tree as live semantic HTML, the same idea as React turning
 * a virtual DOM into real DOM. What you see here is roughly what "export to HTML"
 * and a screen reader get, not what the page looks like.
 */

const INLINE = new Set(['Span', 'Lbl', 'LBody', 'Link', 'Reference', 'Quote', 'Code', 'Em', 'Strong', 'Sub', 'Formula'])

function tagFor(n: TagNode, parent: TagNode | null): string {
  const r = n.stdRole
  if (/^H[1-6]$/.test(r)) return r.toLowerCase()
  switch (r) {
    case 'H': return 'h2'
    case 'Document': return 'article'
    case 'Part': case 'Sect': case 'Art': return 'section'
    case 'P': return 'p'
    case 'L': case 'TOC': return 'ul'
    case 'LI': case 'TOCI': return 'li'
    case 'Table': return 'table'
    case 'THead': return 'thead'
    case 'TBody': return 'tbody'
    case 'TFoot': return 'tfoot'
    case 'TR': return 'tr'
    case 'TH': return 'th'
    case 'TD': return 'td'
    case 'Caption': return parent?.stdRole === 'Table' ? 'caption' : 'figcaption'
    case 'Figure': return 'figure'
    case 'Link': return 'a'
    case 'Note': case 'Aside': return 'aside'
    case 'BlockQuote': return 'blockquote'
    case 'Quote': return 'q'
    case 'Code': return 'code'
    case 'Em': return 'em'
    case 'Strong': return 'strong'
    default:
      // NonStruct, Div, Span, custom tags: inline if they only hold text
      return INLINE.has(r) || n.children.length === 0 || (parent && INLINE.has(parent.stdRole)) ? 'span' : 'div'
  }
}

interface Props {
  root: TagNode
  selectedId: string | null
  showTags: boolean
  issues: Map<string, A11yIssue[]>
  onSelect: (id: string) => void
}

export function SemanticPreview({ root, selectedId, showTags, issues, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const byId = new Map<string, TagNode>()
  const index = (n: TagNode) => {
    byId.set(n.id, n)
    n.children.forEach(index)
  }
  index(root)

  useEffect(() => {
    if (!selectedId) return
    container.current?.querySelector(`[data-node-id="${selectedId}"]`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selectedId])

  const render = (n: TagNode, parent: TagNode | null): ReactNode => {
    if (n.stdRole === 'Artifact') return null
    const tag = tagFor(n, parent)
    const nodeIssues = issues.get(n.id)
    const props: Record<string, unknown> = {
      key: n.id,
      'data-node-id': n.id,
      'data-role': n.role === n.stdRole ? n.stdRole : `${n.role}→${n.stdRole}`,
      lang: n.lang ?? undefined,
      className: [
        'sem',
        selectedId === n.id && 'sem--selected',
        nodeIssues?.some((i) => i.severity === 'error') && 'sem--error',
      ].filter(Boolean).join(' '),
      onClick: (e: MouseEvent) => {
        e.stopPropagation()
        e.preventDefault()
        onSelect(n.id)
      },
    }
    if (tag === 'th') {
      if (n.attrs.Scope) props.scope = String(n.attrs.Scope).toLowerCase()
    }
    if (tag === 'th' || tag === 'td') {
      if (Number(n.attrs.ColSpan) > 1) props.colSpan = Number(n.attrs.ColSpan)
      if (Number(n.attrs.RowSpan) > 1) props.rowSpan = Number(n.attrs.RowSpan)
    }
    if (tag === 'a') props.href = '#'

    if (n.stdRole === 'Figure' || n.stdRole === 'Formula') {
      const alt = n.alt ?? n.actualText
      return createElement(
        tag,
        { ...props, role: 'img', 'aria-label': alt ?? undefined },
        <span className={`figure-box ${alt ? '' : 'figure-box--missing'}`}>
          {alt ? `🖼 alt: “${alt}”` : '🖼 Image with NO alt text. A screen reader will skip it or say "image".'}
        </span>,
      )
    }

    const kids: ReactNode[] = contentOf(n).map((part, i) => {
      if ('text' in part) return n.actualText ? null : <span key={`${n.id}-t${i}`}>{part.text} </span>
      const child = byId.get(part.nodeId)
      return child ? render(child, n) : null
    })
    if (n.actualText) kids.unshift(<span key={`${n.id}-at`}>{n.actualText}</span>)
    return createElement(tag, props, ...kids)
  }

  return (
    <div ref={container} className={`preview ${showTags ? 'preview--tags' : ''}`}>
      {root.children.map((c) => render(c, null))}
    </div>
  )
}
