import { useEffect, useMemo, useRef, useState } from 'react'
import { getInfo, getSample, runTests, type DocTest, type Info, type RunResponse, type Status } from './api'
import { AddTestForm } from './components/AddTestForm'
import { DraftEditor, type Mark } from './components/DraftEditor'
import { EditLog, type LogEvent } from './components/EditLog'
import { STATUS_LABEL, TestCard } from './components/TestCard'
import { diffEdit } from './diff'
import { useDebounced } from './useDebounced'
import './App.css'

/** What the previous successful run looked at, so the next run can tell
 *  which tests an edit broke or fixed. */
interface Snapshot {
  draft: string
  testsKey: string
  threshold: number
  status: Map<string, Status>
}

export default function App() {
  const [info, setInfo] = useState<Info | null>(null)
  const [draft, setDraft] = useState('')
  const [tests, setTests] = useState<DocTest[]>([])
  const [threshold, setThreshold] = useState<number | null>(null)
  const [run, setRun] = useState<RunResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [events, setEvents] = useState<LogEvent[]>([])
  const last = useRef<Snapshot | null>(null)
  const eventId = useRef(0)

  // Load the scoring mode and the sample draft once.
  useEffect(() => {
    Promise.all([getInfo(), getSample()])
      .then(([i, s]) => {
        setInfo(i)
        setThreshold(i.default_threshold)
        setDraft(s.draft)
        setTests(s.tests)
        setSelectedId(s.tests[0]?.id ?? null)
      })
      .catch(() => setError('Cannot reach the API on :8020. Is the backend running?'))
  }, [])

  // Re-run the suite 350 ms after the last keystroke. Older in-flight runs are
  // aborted so a slow response can never overwrite a newer one.
  const input = useDebounced({ draft, tests, threshold }, 350)
  useEffect(() => {
    if (input.threshold === null) return
    const ctrl = new AbortController()
    const testsKey = JSON.stringify(input.tests)
    const bar = input.threshold
    runTests(input.draft, input.tests, bar, ctrl.signal)
      .then((res) => {
        setError(null)
        setRun(res)
        const status = new Map(res.results.map((r) => [r.id, r.status]))
        const prev = last.current
        // Only a change to the DRAFT (same tests, same bar) is blamed on an edit.
        if (prev && prev.draft !== input.draft && prev.testsKey === testsKey && prev.threshold === bar) {
          const broke: DocTest[] = []
          const fixed: DocTest[] = []
          for (const t of input.tests) {
            const before = prev.status.get(t.id)
            const after = status.get(t.id)
            if (before === 'pass' && after !== 'pass') broke.push(t)
            if (before && before !== 'pass' && after === 'pass') fixed.push(t)
          }
          if (broke.length || fixed.length) {
            const ev: LogEvent = {
              id: ++eventId.current,
              time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
              edit: diffEdit(prev.draft, input.draft),
              broke: broke.map((t) => t.question),
              fixed: fixed.map((t) => t.question),
              before: prev.draft,
            }
            setEvents((evs) => [ev, ...evs].slice(0, 30))
          }
        }
        last.current = { draft: input.draft, testsKey, threshold: bar, status }
      })
      .catch((e: unknown) => {
        if ((e as Error).name !== 'AbortError') setError(`Run failed: ${(e as Error).message}`)
      })
    return () => ctrl.abort()
  }, [input])

  const resultById = useMemo(() => new Map(run?.results.map((r) => [r.id, r]) ?? []), [run])
  const selected = selectedId ? resultById.get(selectedId) : undefined

  // Highlights in the editor for the selected test.
  const marks = useMemo<Mark[]>(() => {
    if (!selected) return []
    const m: Mark[] = selected.evidence.map((e) => ({ start: e.start, end: e.end, kind: 'evidence' }))
    if (selected.best_guess) m.push({ ...selected.best_guess, kind: 'guess' })
    if (selected.answer) m.push({ start: selected.answer.start, end: selected.answer.end, kind: 'answer' })
    for (const c of selected.conflicts) m.push({ start: c.start, end: c.end, kind: 'conflict' })
    for (const f of selected.facts) if (f.where && !f.in_retrieved) m.push({ ...f.where, kind: 'buried' })
    return m
  }, [selected])

  // Tests broken by the latest edit that are still failing.
  const brokenNow = useMemo(() => {
    const latest = events[0]
    if (!latest) return new Set<string>()
    return new Set(
      tests.filter((t) => latest.broke.includes(t.question) && resultById.get(t.id)?.status !== 'pass').map((t) => t.id),
    )
  }, [events, tests, resultById])

  const counts = useMemo(() => {
    const c: Partial<Record<Status, number>> = {}
    for (const r of run?.results ?? []) c[r.status] = (c[r.status] ?? 0) + 1
    return c
  }, [run])
  const passing = counts.pass ?? 0

  return (
    <div className="app">
      <header>
        <div>
          <h1>Live Doc Tests</h1>
          <p className="sub">Unit tests for a help article: each question is retrieved like a RAG chatbot would, on every edit.</p>
        </div>
        <div className="header-right">
          {info && (
            <span className="pill" title="Scoring mode. Install fastembed for MiniLM embeddings.">
              {info.mode === 'lexical' ? 'Lexical (TF-IDF)' : 'Hybrid: MiniLM + TF-IDF'}
              {run && ` · ${run.ms} ms`}
            </span>
          )}
        </div>
      </header>

      {error && <p className="error">{error}</p>}

      <section className="summary" aria-live="polite">
        <strong className={passing === tests.length && tests.length ? 'all-pass' : ''}>
          {passing}/{tests.length} passing
        </strong>
        {(Object.keys(STATUS_LABEL) as Status[])
          .filter((s) => s !== 'pass' && counts[s])
          .map((s) => (
            <span key={s} className={`badge ${s}`}>
              {counts[s]} {STATUS_LABEL[s].toLowerCase()}
            </span>
          ))}
        {threshold !== null && (
          <label className="bar-slider" title="Minimum retrieval score for a passage to count as relevant">
            Relevance bar
            <input
              type="range"
              min={0.02}
              max={0.8}
              step={0.01}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
            <output>{threshold.toFixed(2)}</output>
          </label>
        )}
      </section>

      <main>
        <section className="left">
          <h2>Draft</h2>
          <DraftEditor value={draft} onChange={setDraft} marks={marks} />
          <div className="legend">
            <span><i className="m-evidence" /> retrieved passage</span>
            <span><i className="m-answer" /> answer sentence</span>
            <span><i className="m-conflict" /> competing number</span>
            <span><i className="m-buried" /> fact outside retrieval</span>
          </div>
        </section>

        <section className="right">
          <h2>Tests</h2>
          <ul className="cards">
            {tests.map((t) => (
              <TestCard
                key={t.id}
                test={t}
                result={resultById.get(t.id)}
                selected={t.id === selectedId}
                brokeByLastEdit={brokenNow.has(t.id)}
                onSelect={() => setSelectedId(t.id === selectedId ? null : t.id)}
                onRemove={() => setTests((ts) => ts.filter((x) => x.id !== t.id))}
              />
            ))}
          </ul>
          <AddTestForm
            onAdd={(t) => {
              setTests((ts) => [...ts, t])
              setSelectedId(t.id)
            }}
          />
          <h2>Edit log</h2>
          <EditLog events={events} onRevert={(e) => setDraft(e.before)} />
        </section>
      </main>
    </div>
  )
}
