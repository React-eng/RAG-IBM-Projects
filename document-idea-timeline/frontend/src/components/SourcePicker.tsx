// Where the versions come from: the built-in sample, a file's git history,
// or versions pasted by hand.

import { useState } from 'react'
import { getGitVersions, getSample, type DocVersion, type Idea } from '../api'
import { parsePasted, toPasteFormat } from '../paste'

type Tab = 'sample' | 'git' | 'paste'

interface Props {
  versions: DocVersion[]
  onLoad: (versions: DocVersion[], ideas?: Idea[]) => void
}

export function SourcePicker({ versions, onLoad }: Props) {
  const [tab, setTab] = useState<Tab>('sample')
  const [repo, setRepo] = useState('../..')
  const [file, setFile] = useState('README.md')
  const [max, setMax] = useState(15)
  const [pasted, setPasted] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async (fn: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  const loadSample = () => run(async () => {
    const s = await getSample()
    onLoad(s.versions, s.ideas)
  })

  const loadGit = () => run(async () => {
    const g = await getGitVersions(repo, file, max)
    onLoad(g.versions)
  })

  const loadPaste = () => run(async () => {
    const v = parsePasted(pasted)
    if (v.length < 2) throw new Error('Paste at least two versions, each starting with a line like === v1 ===')
    onLoad(v)
  })

  return (
    <section className="panel source">
      <div className="tabs" role="tablist">
        {(['sample', 'git', 'paste'] as Tab[]).map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            className={tab === t ? 'tab active' : 'tab'}
            onClick={() => {
              setTab(t)
              // pre-fill the paste box with whatever is loaded, as an example
              if (t === 'paste' && !pasted) setPasted(toPasteFormat(versions))
            }}
          >
            {t === 'sample' ? 'Sample spec' : t === 'git' ? 'File in git' : 'Paste versions'}
          </button>
        ))}
      </div>

      {tab === 'sample' && (
        <div className="source-body">
          <p>Eight versions of a fictional hiking-app spec, written to show every kind of change.</p>
          <button onClick={loadSample} disabled={busy}>Reload sample</button>
        </div>
      )}

      {tab === 'git' && (
        <form className="source-body" onSubmit={(e) => { e.preventDefault(); loadGit() }}>
          <label>
            Repository folder <small>(absolute, or relative to backend/)</small>
            <input value={repo} onChange={(e) => setRepo(e.target.value)} spellCheck={false} />
          </label>
          <label>
            File <small>(relative to that folder)</small>
            <input value={file} onChange={(e) => setFile(e.target.value)} spellCheck={false} />
          </label>
          <label className="inline">
            Last
            <input type="number" min={2} max={40} value={max} onChange={(e) => setMax(Number(e.target.value))} />
            commits
          </label>
          <button type="submit" disabled={busy}>Load history</button>
        </form>
      )}

      {tab === 'paste' && (
        <div className="source-body">
          <textarea
            value={pasted}
            onChange={(e) => setPasted(e.target.value)}
            rows={8}
            spellCheck={false}
            aria-label="Pasted versions"
            placeholder={'=== v1 ===\nfirst version…\n=== v2 ===\nsecond version…'}
          />
          <button onClick={loadPaste} disabled={busy}>Use these versions</button>
        </div>
      )}

      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
