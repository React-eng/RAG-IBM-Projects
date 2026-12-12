import { useState, type FormEvent } from 'react'
import type { DocTest } from '../api'

/** Add a test: the question, plus comma-separated facts the answer must contain. */
export function AddTestForm({ onAdd }: { onAdd: (t: DocTest) => void }) {
  const [question, setQuestion] = useState('')
  const [expect, setExpect] = useState('')

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!question.trim()) return
    onAdd({
      id: crypto.randomUUID(),
      question: question.trim(),
      expect: expect.split(',').map((s) => s.trim()).filter(Boolean),
    })
    setQuestion('')
    setExpect('')
  }

  return (
    <form className="add" onSubmit={submit}>
      <input
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        placeholder="A question readers will ask…"
        aria-label="Question"
      />
      <input
        value={expect}
        onChange={(e) => setExpect(e.target.value)}
        placeholder="Must mention (comma-separated, optional) e.g. 30 days, $6"
        aria-label="Expected facts"
      />
      <button type="submit" disabled={!question.trim()}>
        Add test
      </button>
    </form>
  )
}
