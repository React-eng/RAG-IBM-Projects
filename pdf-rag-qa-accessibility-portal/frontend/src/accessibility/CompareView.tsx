import { useState } from 'react'
import { api, type A11yDiff, type A11yReport } from '../api'

interface Props {
  base: A11yReport
}

/**
 * Upload the remediated version and see what changed in the tag tree,
 * the same idea as React diffing the old and new virtual DOM.
 */
export function CompareView({ base }: Props) {
  const [diff, setDiff] = useState<A11yDiff | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showSame, setShowSame] = useState(false)

  const handleFile = async (file: File) => {
    setBusy(true)
    setError(null)
    try {
      const after = await api.analyzeA11y(file)
      setDiff(await api.diffA11y(base.docId, after.docId))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="compare">
      <label className="compare__pick">
        <span>{busy ? 'Comparing…' : `Pick the remediated version of ${base.filename}`}</span>
        <input type="file" accept="application/pdf" disabled={busy} onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])} />
      </label>
      {error && <p className="turn__error">{error}</p>}

      {diff && (
        <>
          <div className="compare__summary">
            {(['error', 'warning'] as const).map((s) => (
              <div key={s} className="stat">
                <span className="stat__label">{s === 'error' ? 'Errors' : 'Warnings'}</span>
                <span className="stat__value">
                  {diff.before.counts[s]} → {diff.after.counts[s]}
                </span>
              </div>
            ))}
            <div className="stat">
              <span className="stat__label">Fixed</span>
              <span className="stat__value ok">{diff.fixedIssues.length}</span>
            </div>
            <div className="stat">
              <span className="stat__label">New</span>
              <span className={`stat__value ${diff.newIssues.length ? 'bad' : ''}`}>{diff.newIssues.length}</span>
            </div>
          </div>

          {diff.fixedIssues.length > 0 && (
            <ul className="compare__list">
              {diff.fixedIssues.map((i, k) => <li key={k} className="ok">✓ {i.message}</li>)}
            </ul>
          )}
          {diff.newIssues.length > 0 && (
            <ul className="compare__list">
              {diff.newIssues.map((i, k) => <li key={k} className="bad">✗ {i.message}</li>)}
            </ul>
          )}

          <label className="toggle">
            <input type="checkbox" checked={showSame} onChange={(e) => setShowSame(e.target.checked)} /> Show unchanged tags
          </label>
          <pre className="diff" aria-label="Tag tree changes">
            {diff.ops.flatMap((op, i) => {
              if (op.op === 'equal') return showSame ? op.before.map((l, k) => <div key={`${i}-${k}`} className="diff__same">  {l}</div>) : [<div key={i} className="diff__fold">  … {op.before.length} unchanged tags</div>]
              return [
                ...op.before.map((l, k) => <div key={`${i}-b${k}`} className="diff__del">- {l}</div>),
                ...op.after.map((l, k) => <div key={`${i}-a${k}`} className="diff__add">+ {l}</div>),
              ]
            })}
          </pre>
        </>
      )}
    </div>
  )
}
