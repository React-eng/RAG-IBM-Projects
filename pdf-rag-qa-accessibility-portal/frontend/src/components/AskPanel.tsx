import { useRef, useState, type FormEvent } from 'react'
import { api, type UploadedDoc } from '../api'
import { AnswerCard, type Turn } from './AnswerCard'

/** The original RAG feature: ask questions about the PDF or summarize it. */
export function AskPanel({ doc }: { doc: UploadedDoc }) {
  const [question, setQuestion] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const nextId = useRef(1)

  // Adds a pending turn, then fills it in when the backend answers.
  const run = async (label: string, call: () => ReturnType<typeof api.ask>) => {
    const id = nextId.current++
    setTurns((t) => [{ id, question: label }, ...t])
    try {
      const res = await call()
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, ...res } : x)))
    } catch (e) {
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, error: (e as Error).message } : x)))
    }
  }

  const handleAsk = (e: FormEvent) => {
    e.preventDefault()
    const q = question.trim()
    if (q.length < 2) return
    setQuestion('')
    run(q, () => api.ask(doc.doc_id, q))
  }

  const busy = turns.some((t) => t.answer === undefined && !t.error)

  return (
    <section className="doc">
      <div className="doc__meta">
        <strong>{doc.filename}</strong>
        <span>
          {doc.pages} pages · {doc.chunks} chunks indexed
        </span>
      </div>

      <form className="ask" onSubmit={handleAsk}>
        <input type="search" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask something about this PDF…" aria-label="Question" />
        <button type="submit" disabled={busy || question.trim().length < 2}>
          Ask
        </button>
        <button type="button" className="secondary" disabled={busy} onClick={() => run('Summarize this document', () => api.summarize(doc.doc_id))}>
          Summarize
        </button>
      </form>

      <div className="turns">
        {turns.map((t) => (
          <AnswerCard key={t.id} turn={t} />
        ))}
      </div>
    </section>
  )
}
