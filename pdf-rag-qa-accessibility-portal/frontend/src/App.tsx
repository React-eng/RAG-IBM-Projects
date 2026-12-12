import { useEffect, useState } from 'react'
import { api, type A11yReport, type Health, type UploadedDoc } from './api'
import { AccessibilityPanel } from './accessibility/AccessibilityPanel'
import { AskPanel } from './components/AskPanel'
import { UploadZone } from './components/UploadZone'

type Tab = 'a11y' | 'ask'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [tab, setTab] = useState<Tab>('a11y')
  const [uploading, setUploading] = useState(false)
  const [filename, setFilename] = useState<string | null>(null)
  const [doc, setDoc] = useState<UploadedDoc | null>(null)
  const [docError, setDocError] = useState<string | null>(null)
  const [report, setReport] = useState<A11yReport | null>(null)
  const [reportError, setReportError] = useState<string | null>(null)

  useEffect(() => {
    api.health().then(setHealth).catch(() => setBackendDown(true))
  }, [])

  // One upload feeds both features. They run in parallel and fail independently:
  // a scanned PDF can still show its (missing) tags even if there's no text for Q&A.
  const handleFile = async (file: File) => {
    setUploading(true)
    setFilename(file.name)
    setDoc(null)
    setReport(null)
    setDocError(null)
    setReportError(null)
    const [rag, a11y] = await Promise.allSettled([api.upload(file), api.analyzeA11y(file)])
    if (rag.status === 'fulfilled') setDoc(rag.value)
    else setDocError((rag.reason as Error).message)
    if (a11y.status === 'fulfilled') setReport(a11y.value)
    else setReportError((a11y.reason as Error).message)
    setUploading(false)
  }

  return (
    <main className="app">
      <header className="app__header">
        <h1>PDF Accessibility & Q&A Portal</h1>
        <p>See a PDF's tags as live HTML, check them the way a screen reader would, and ask questions about the content.</p>
        {health && <span className={`mode mode--${health.mode}`}>Q&A: {health.mode === 'watsonx' ? 'IBM watsonx.ai' : 'local mode (no API key)'}</span>}
        {backendDown && (
          <p className="turn__error">
            Can't reach the backend. Start it with <code>uvicorn main:app --reload --port 8000</code> in the backend folder.
          </p>
        )}
      </header>

      <UploadZone busy={uploading} onFile={handleFile} />

      {filename && !uploading && (
        <>
          <div className="tabs" role="tablist">
            <button role="tab" aria-selected={tab === 'a11y'} className={`tab ${tab === 'a11y' ? 'is-active' : ''}`} onClick={() => setTab('a11y')}>
              Accessibility preview
              {report && report.counts.error > 0 && <span className="pill pill--error">{report.counts.error}</span>}
            </button>
            <button role="tab" aria-selected={tab === 'ask'} className={`tab ${tab === 'ask' ? 'is-active' : ''}`} onClick={() => setTab('ask')}>
              Ask & summarize
            </button>
          </div>

          {tab === 'a11y' && (report ? <AccessibilityPanel key={report.docId} report={report} /> : <p className="turn__error">{reportError}</p>)}
          {tab === 'ask' && (doc ? <AskPanel key={doc.doc_id} doc={doc} /> : <p className="turn__error">{docError}</p>)}
        </>
      )}
    </main>
  )
}
