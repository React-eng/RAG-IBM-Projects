// Idea Timeline: follow ideas through every version of a document.
//
// Data flow:
//   versions (sample / git / paste) + ideas + relevance bar
//     → debounced POST /api/analyze
//     → grid of cells (one per idea x version) with lifecycle events
//     → Heatmap (overview), Lifecycle (story of one idea), VersionText (citation)

import { useEffect, useMemo, useState } from 'react'
import { analyze, getInfo, getSample, type AnalyzeResponse, type DocVersion, type Idea, type Info } from './api'
import { Heatmap, Legend } from './components/Heatmap'
import { IdeaList } from './components/IdeaList'
import { Lifecycle } from './components/Lifecycle'
import { SourcePicker } from './components/SourcePicker'
import { VersionText } from './components/VersionText'
import { useDebounced } from './useDebounced'

export default function App() {
  const [info, setInfo] = useState<Info | null>(null)
  const [versions, setVersions] = useState<DocVersion[]>([])
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [threshold, setThreshold] = useState<number | null>(null)
  const [result, setResult] = useState<AnalyzeResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<{ ideaId: string; version: number } | null>(null)

  // First load: scoring mode + sample data.
  useEffect(() => {
    Promise.all([getInfo(), getSample()])
      .then(([i, s]) => {
        setInfo(i)
        setThreshold(i.default_threshold)
        setVersions(s.versions)
        setIdeas(s.ideas)
        setSelected({ ideaId: s.ideas[0].id, version: 0 })
      })
      .catch(() => setError('Cannot reach the backend on :8030. Is uvicorn running?'))
  }, [])

  // Re-analyse when inputs settle. Typing in an idea box waits 400 ms;
  // an in-flight request is aborted when a newer one starts.
  const debIdeas = useDebounced(ideas, 400)
  const debThreshold = useDebounced(threshold, 150)
  useEffect(() => {
    if (!versions.length || debThreshold === null) return
    const ctrl = new AbortController()
    analyze(versions, debIdeas.filter((i) => i.text.trim()), debThreshold, ctrl.signal)
      .then((r) => { setResult(r); setError(null) })
      .catch((e) => { if (e.name !== 'AbortError') setError(String(e.message ?? e)) })
    return () => ctrl.abort()
  }, [versions, debIdeas, debThreshold])

  const selIdea = useMemo(
    () => result?.ideas.find((i) => i.id === selected?.ideaId) ?? result?.ideas[0] ?? null,
    [result, selected],
  )
  const selVersion = Math.min(selected?.version ?? versions.length - 1, Math.max(versions.length - 1, 0))
  const selCell = selIdea?.cells[selVersion] ?? null

  const onLoad = (v: DocVersion[], newIdeas?: Idea[]) => {
    setVersions(v)
    if (newIdeas) setIdeas(newIdeas)
    setSelected((s) => ({ ideaId: newIdeas?.[0]?.id ?? s?.ideaId ?? '', version: v.length - 1 }))
  }

  return (
    <div className="app">
      <header>
        <div>
          <h1>Idea Timeline</h1>
          <p className="tagline">Follow ideas through every version of a document: when each one appeared, softened, moved, was ruled out or quietly disappeared.</p>
        </div>
        {info && (
          <span className={`mode ${info.mode}`} title="Scoring mode of the backend">
            {info.mode === 'hybrid' ? 'Hybrid: MiniLM + TF-IDF' : 'Lexical: TF-IDF'}
          </span>
        )}
      </header>

      {error && <p className="error banner" role="alert">{error}</p>}

      <div className="layout">
        <aside>
          <SourcePicker versions={versions} onLoad={onLoad} />
          <IdeaList
            ideas={ideas}
            selectedId={selIdea?.id ?? null}
            onChange={setIdeas}
            onSelect={(id) => setSelected({ ideaId: id, version: selVersion })}
          />
          {threshold !== null && (
            <section className="panel">
              <label className="bar">
                Relevance bar <b>{threshold.toFixed(2)}</b>
                <input
                  type="range" min={0.05} max={0.8} step={0.01} value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                />
              </label>
              <p className="muted small">
                A version "states" an idea when its best passage scores above this bar.
                Lower it to catch loose paraphrases; raise it to cut false matches.
              </p>
            </section>
          )}
        </aside>

        <main>
          <section className="panel">
            <div className="grid-head">
              <h2>{versions.length} versions × {result?.ideas.length ?? 0} ideas</h2>
              {result && <span className="muted small">analysed in {result.ms} ms</span>}
            </div>
            {result && (
              <Heatmap
                versions={versions}
                ideas={result.ideas}
                selected={selIdea ? { ideaId: selIdea.id, version: selVersion } : null}
                onSelect={(ideaId, version) => setSelected({ ideaId, version })}
              />
            )}
            <Legend />
          </section>

          <div className="detail">
            {selIdea && (
              <Lifecycle
                idea={selIdea}
                versions={versions}
                selectedVersion={selVersion}
                onSelectVersion={(v) => setSelected({ ideaId: selIdea.id, version: v })}
              />
            )}
            {versions[selVersion] && <VersionText version={versions[selVersion]} cell={selCell} />}
          </div>
        </main>
      </div>
    </div>
  )
}
