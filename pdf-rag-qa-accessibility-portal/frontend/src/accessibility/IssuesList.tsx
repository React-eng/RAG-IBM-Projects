import { useState } from 'react'
import type { A11yIssue, Severity } from '../api'

interface Props {
  issues: A11yIssue[]
  onSelect: (id: string) => void
}

const LABEL: Record<Severity, string> = { error: 'Errors', warning: 'Warnings', info: 'Info' }

/** Acrobat-style checker results. Clicking one jumps to the tag in the tree and preview. */
export function IssuesList({ issues, onSelect }: Props) {
  const [filter, setFilter] = useState<Severity | 'all'>('all')
  const shown = issues.filter((i) => filter === 'all' || i.severity === filter)

  if (!issues.length) return <p className="ok">No issues found by these checks. Still do a human review of alt text and table meaning.</p>

  return (
    <div className="issues">
      <div className="chips" role="group" aria-label="Filter issues">
        {(['all', 'error', 'warning', 'info'] as const).map((s) => (
          <button key={s} className={`chip ${filter === s ? 'is-active' : ''}`} onClick={() => setFilter(s)}>
            {s === 'all' ? `All (${issues.length})` : `${LABEL[s]} (${issues.filter((i) => i.severity === s).length})`}
          </button>
        ))}
      </div>
      <ul>
        {shown.map((issue, i) => (
          <li key={i} className={`issue issue--${issue.severity}`}>
            <span className="issue__rule">{issue.rule}</span>
            <span>{issue.message}</span>
            {issue.nodeId && (
              <button className="link" onClick={() => onSelect(issue.nodeId!)}>
                Show tag
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
