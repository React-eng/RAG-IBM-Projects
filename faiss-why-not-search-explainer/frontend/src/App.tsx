import { useEffect, useState } from 'react'
import { api, type Doc, type Hit, type Info, type WhyNot } from './api'
import { useDebounced } from './useDebounced'
import { ResultList } from './components/ResultList'
import { ExpectedPicker } from './components/ExpectedPicker'
import { WhyNotPanel } from './components/WhyNotPanel'
import './App.css'

export default function App() {
  const [query, setQuery] = useState('car brakes squeaking')
  const [k, setK] = useState(3)
  const [info, setInfo] = useState<Info | null>(null)
  const [docs, setDocs] = useState<Doc[]>([])
  const [hits, setHits] = useState<Hit[]>([])
  const [pinnedId, setPinnedId] = useState<number | null>(null)
  const [whyNot, setWhyNot] = useState<WhyNot | null>(null)
  const [error, setError] = useState<string | null>(null)

  const q = useDebounced(query.trim())

  // Load backend info and the full document list once.
  useEffect(() => {
    const ctl = new AbortController()
    Promise.all([api.info(ctl.signal), api.docs(ctl.signal)])
      .then(([i, d]) => {
        setInfo(i)
        setDocs(d)
      })
      .catch((e: Error) => e.name !== 'AbortError' && setError('Backend not reachable on :8010. Is uvicorn running?'))
    return () => ctl.abort()
  }, [])

  // Search as you type. AbortController cancels the previous request so late answers can't overwrite newer ones.
  useEffect(() => {
    if (!q) return setHits([])
    const ctl = new AbortController()
    api
      .search(q, k, ctl.signal)
      .then((h) => {
        setHits(h)
        setError(null)
      })
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => ctl.abort()
  }, [q, k])

  // Re-explain the pinned document whenever the query or k changes.
  useEffect(() => {
    if (!q || pinnedId === null) return setWhyNot(null)
    const ctl = new AbortController()
    api
      .whyNot(q, pinnedId, k, ctl.signal)
      .then(setWhyNot)
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => ctl.abort()
  }, [q, k, pinnedId])

  const addWord = (w: string) => setQuery((cur) => `${cur.trim()} ${w}`)
  const removeWord = (w: string) =>
    setQuery((cur) => cur.split(/\s+/).filter((x) => x.replace(/[^\w'.-]/g, '') !== w).join(' '))

  return (
    <div className="app">
      <header>
        <div>
          <h1>Why-Not Search</h1>
          <p className="sub">Semantic search with FAISS, plus an answer to “why isn’t the result I expected here?”</p>
        </div>
        {info && (
          <span className="pill" title={info.index}>
            {info.embedder === 'minilm' ? 'MiniLM embeddings' : 'LSA fallback embeddings'} · {info.index} · {info.docs} docs
          </span>
        )}
      </header>

      <div className="searchbar">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search the posts…"
          aria-label="Search query"
          autoFocus
        />
        <label>
          top
          <select value={k} onChange={(e) => setK(Number(e.target.value))}>
            {[3, 5, 10].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
      </div>
      {error && <p className="error">{error}</p>}

      <main>
        <section>
          <h2>Results</h2>
          <ResultList hits={hits} pinnedId={pinnedId} onPin={setPinnedId} />
        </section>
        <section>
          <h2>Expected something else?</h2>
          {whyNot && pinnedId !== null ? (
            <WhyNotPanel data={whyNot} onAddWord={addWord} onRemoveWord={removeWord} onClear={() => setPinnedId(null)} />
          ) : (
            <>
              <p className="muted">Pick the post you thought the search would find.</p>
              <ExpectedPicker docs={docs} onPick={setPinnedId} />
            </>
          )}
        </section>
      </main>
    </div>
  )
}
