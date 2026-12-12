import { useEffect, useMemo, useState } from 'react'
import type { A11yReport, TagNode } from '../api'
import { CompareView } from './CompareView'
import { IssuesList } from './IssuesList'
import { NodeDetails } from './NodeDetails'
import { ReadingOrderView } from './ReadingOrderView'
import { SemanticPreview } from './SemanticPreview'
import { TagTree } from './TagTree'
import { allText, indexTree, issuesByNode, parentMap, readingOrder } from './tree'

type View = 'html' | 'reading' | 'compare'

const notesKey = (filename: string) => `a11y-notes:${filename}`

function loadNotes(filename: string): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(notesKey(filename)) ?? '{}')
  } catch {
    return {}
  }
}

function initialExpanded(root: TagNode | null, depth = 2): Set<string> {
  const set = new Set<string>()
  const visit = (n: TagNode, d: number) => {
    if (d < depth) {
      set.add(n.id)
      n.children.forEach((c) => visit(c, d + 1))
    }
  }
  root?.children.forEach((c) => visit(c, 0))
  return set
}

export function AccessibilityPanel({ report }: { report: A11yReport }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [expanded, setExpanded] = useState(() => initialExpanded(report.tree))
  const [view, setView] = useState<View>('html')
  const [showTags, setShowTags] = useState(true)
  const [notes, setNotes] = useState<Record<string, string>>(() => loadNotes(report.filename))

  const byId = useMemo(() => indexTree(report.tree), [report.tree])
  const parents = useMemo(() => parentMap(report.tree), [report.tree])
  const issueMap = useMemo(() => issuesByNode(report.issues), [report.issues])
  const reading = useMemo(() => readingOrder(report.tree), [report.tree])
  const selected = selectedId ? byId.get(selectedId) ?? null : null

  useEffect(() => {
    try {
      localStorage.setItem(notesKey(report.filename), JSON.stringify(notes))
    } catch {
      /* storage can be unavailable; notes still live in memory */
    }
  }, [notes, report.filename])

  // Selecting from anywhere (preview, issue, reading order) opens that tag's ancestors in the tree.
  const select = (id: string) => {
    setSelectedId(id)
    setExpanded((prev) => {
      const next = new Set(prev)
      for (let p = parents.get(id); p; p = parents.get(p)) next.add(p)
      return next
    })
  }

  const toggle = (id: string) =>
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const exportChecklist = () => {
    const lines = [
      `# Remediation checklist: ${report.filename}`,
      '',
      `Errors: ${report.counts.error} · Warnings: ${report.counts.warning} · Info: ${report.counts.info}`,
      '',
      '## Issues',
      ...report.issues.map((i) => `- [ ] **${i.severity.toUpperCase()}** ${i.rule}: ${i.message}${i.nodeId && notes[i.nodeId] ? `\n  - Human note: ${notes[i.nodeId]}` : ''}`),
      '',
      '## Human review notes',
      ...Object.entries(notes)
        .filter(([, v]) => v.trim())
        .map(([id, v]) => {
          const n = byId.get(id)
          return `- <${n?.role ?? '?'}> page ${n?.page ?? '?'} "${n ? allText(n).slice(0, 60) : ''}": ${v}`
        }),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/markdown' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${report.filename.replace(/\.pdf$/i, '')}-remediation-checklist.md`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  const noteCount = Object.values(notes).filter((v) => v.trim()).length

  return (
    <section className="a11y">
      <div className="a11y__summary">
        <div className="stat">
          <span className="stat__label">Tagged</span>
          <span className={`stat__value ${report.tagged ? 'ok' : 'bad'}`}>{report.tagged ? 'Yes' : 'No'}</span>
        </div>
        <div className="stat">
          <span className="stat__label">Errors</span>
          <span className={`stat__value ${report.counts.error ? 'bad' : 'ok'}`}>{report.counts.error}</span>
        </div>
        <div className="stat">
          <span className="stat__label">Warnings</span>
          <span className="stat__value">{report.counts.warning}</span>
        </div>
        <div className="stat">
          <span className="stat__label">Language</span>
          <span className="stat__value">{report.meta.lang ?? '—'}</span>
        </div>
        <div className="stat stat--wide">
          <span className="stat__label">Title</span>
          <span className="stat__value small">{report.meta.title ?? '—'}</span>
        </div>
        <button className="secondary" onClick={exportChecklist}>
          Export checklist{noteCount ? ` (${noteCount} notes)` : ''}
        </button>
      </div>

      {!report.tree ? (
        <IssuesList issues={report.issues} onSelect={select} />
      ) : (
        <>
          <div className="a11y__grid">
            <aside className="panel">
              <h3>Tag tree</h3>
              <TagTree root={report.tree} selectedId={selectedId} expanded={expanded} issues={issueMap} onSelect={select} onToggle={toggle} />
            </aside>

            <div className="panel">
              <div className="tabs tabs--small" role="tablist">
                {([['html', 'HTML preview'], ['reading', 'Screen reader order'], ['compare', 'Compare versions']] as const).map(([key, label]) => (
                  <button key={key} role="tab" aria-selected={view === key} className={`tab ${view === key ? 'is-active' : ''}`} onClick={() => setView(key)}>
                    {label}
                  </button>
                ))}
                {view === 'html' && (
                  <label className="toggle">
                    <input type="checkbox" checked={showTags} onChange={(e) => setShowTags(e.target.checked)} /> Show tags
                  </label>
                )}
              </div>
              {view === 'html' && <SemanticPreview root={report.tree} selectedId={selectedId} showTags={showTags} issues={issueMap} onSelect={select} />}
              {view === 'reading' && <ReadingOrderView items={reading} selectedId={selectedId} onSelect={select} />}
              {view === 'compare' && <CompareView base={report} />}
            </div>
          </div>

          <div className="a11y__bottom">
            <div className="panel">
              <h3>Issues</h3>
              <IssuesList issues={report.issues} onSelect={select} />
            </div>
            <div className="panel">
              <h3>Selected tag</h3>
              {selected ? (
                <NodeDetails
                  node={selected}
                  issues={issueMap.get(selected.id) ?? []}
                  note={notes[selected.id] ?? ''}
                  onNoteChange={(v) => setNotes((prev) => ({ ...prev, [selected.id]: v }))}
                />
              ) : (
                <p className="muted">Click a tag in the tree, the preview, or an issue.</p>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  )
}
