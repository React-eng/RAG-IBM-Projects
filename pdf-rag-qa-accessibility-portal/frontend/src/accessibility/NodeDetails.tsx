import type { A11yIssue, TagNode } from '../api'
import { allText } from './tree'

interface Props {
  node: TagNode
  issues: A11yIssue[]
  note: string
  onNoteChange: (value: string) => void
}

const NOTE_HINT: Record<string, string> = {
  Figure: 'Proposed alt text. Describe what the image means, not what it looks like (e.g. the trend in a chart).',
  Table: 'Describe the table: what each row is, which cells are headers, and any merged cells.',
  Formula: 'Proposed alt text for the formula, read out loud.',
  Link: 'Proposed link text that makes sense on its own.',
}

/** Selected tag details plus the human part: a remediator's note or proposed alt text. */
export function NodeDetails({ node, issues, note, onNoteChange }: Props) {
  const hint = NOTE_HINT[node.stdRole] ?? 'Remediation note for this tag (what to change in Acrobat or Equidox).'
  return (
    <div className="details">
      <dl>
        <dt>Tag</dt>
        <dd>
          &lt;{node.role}&gt;{node.role !== node.stdRole && ` mapped to <${node.stdRole}>`}
        </dd>
        {node.page && (
          <>
            <dt>Page</dt>
            <dd>{node.page}</dd>
          </>
        )}
        {node.alt !== null && (
          <>
            <dt>Alt text</dt>
            <dd>{node.alt || <em>empty</em>}</dd>
          </>
        )}
        {node.actualText && (
          <>
            <dt>Actual text</dt>
            <dd>{node.actualText}</dd>
          </>
        )}
        {Object.keys(node.attrs).length > 0 && (
          <>
            <dt>Attributes</dt>
            <dd>{Object.entries(node.attrs).map(([k, v]) => `${k}=${v}`).join(', ')}</dd>
          </>
        )}
        <dt>Text</dt>
        <dd className="details__text">{allText(node).slice(0, 400) || <em>none</em>}</dd>
      </dl>
      {issues.length > 0 && (
        <ul className="details__issues">
          {issues.map((i, k) => (
            <li key={k} className={`issue issue--${i.severity}`}>{i.message}</li>
          ))}
        </ul>
      )}
      <label className="note">
        <span>Human review</span>
        <textarea rows={3} value={note} placeholder={hint} onChange={(e) => onNoteChange(e.target.value)} />
      </label>
    </div>
  )
}
