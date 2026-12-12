import { useEffect, useRef } from 'react'
import type { A11yIssue, TagNode } from '../api'
import { allText } from './tree'

interface Props {
  root: TagNode
  selectedId: string | null
  expanded: Set<string>
  issues: Map<string, A11yIssue[]>
  onSelect: (id: string) => void
  onToggle: (id: string) => void
}

/** The PDF's tag tree, like the Elements panel in browser DevTools. */
export function TagTree({ root, ...props }: Props) {
  return (
    <ul className="tree" role="tree" aria-label="PDF tag tree">
      {root.children.map((c) => (
        <TreeRow key={c.id} node={c} depth={0} {...props} />
      ))}
    </ul>
  )
}

function TreeRow({ node, depth, selectedId, expanded, issues, onSelect, onToggle }: Omit<Props, 'root'> & { node: TagNode; depth: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const isOpen = expanded.has(node.id)
  const selected = selectedId === node.id
  const nodeIssues = issues.get(node.id) ?? []
  const worst = nodeIssues.some((i) => i.severity === 'error') ? 'error' : nodeIssues.length ? 'warning' : null
  const preview = node.stdRole === 'Figure' ? node.alt ?? '' : allText(node)

  useEffect(() => {
    if (selected) ref.current?.scrollIntoView({ block: 'nearest' })
  }, [selected])

  return (
    <li role="treeitem" aria-expanded={node.children.length ? isOpen : undefined} aria-selected={selected}>
      <div ref={ref} className={`tree__row ${selected ? 'is-selected' : ''}`} style={{ paddingLeft: 6 + depth * 14 }} onClick={() => onSelect(node.id)}>
        <button
          className="tree__twisty"
          aria-label={isOpen ? 'Collapse' : 'Expand'}
          style={{ visibility: node.children.length ? 'visible' : 'hidden' }}
          onClick={(e) => {
            e.stopPropagation()
            onToggle(node.id)
          }}
        >
          {isOpen ? '▾' : '▸'}
        </button>
        <span className={`tag tag--${node.stdRole.toLowerCase()}`}>
          &lt;{node.role}
          {node.role !== node.stdRole && <em> → {node.stdRole}</em>}&gt;
        </span>
        <span className="tree__text">{preview.slice(0, 60)}</span>
        {worst && <span className={`dot dot--${worst}`} title={nodeIssues.map((i) => i.message).join('\n')} />}
      </div>
      {isOpen && node.children.length > 0 && (
        <ul role="group">
          {node.children.map((c) => (
            <TreeRow key={c.id} node={c} depth={depth + 1} selectedId={selectedId} expanded={expanded} issues={issues} onSelect={onSelect} onToggle={onToggle} />
          ))}
        </ul>
      )}
    </li>
  )
}
