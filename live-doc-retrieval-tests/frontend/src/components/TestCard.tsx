import type { DocTest, Status, TestResult } from '../api'

export const STATUS_LABEL: Record<Status, string> = {
  pass: 'Pass',
  conflict: 'Conflict',
  buried: 'Buried',
  missing_fact: 'Missing fact',
  no_answer: 'No answer',
}

interface Props {
  test: DocTest
  result?: TestResult
  selected: boolean
  /** Set when the most recent edit flipped this test from pass to fail. */
  brokeByLastEdit: boolean
  onSelect: () => void
  onRemove: () => void
}

/** One test in the list: status badge, question, expected facts and the reason. */
export function TestCard({ test, result, selected, brokeByLastEdit, onSelect, onRemove }: Props) {
  const status = result?.status
  return (
    <li className={`card ${selected ? 'selected' : ''} ${status ?? 'pending'}`}>
      <button className="card-main" onClick={onSelect} aria-pressed={selected}>
        <span className="card-head">
          <span className={`badge ${status ?? 'pending'}`}>{status ? STATUS_LABEL[status] : '…'}</span>
          {brokeByLastEdit && <span className="broke">broken by last edit</span>}
          {result && <span className="score" title="retrieval score of the best passage">{result.score.toFixed(2)}</span>}
        </span>
        <span className="q">{test.question || <em>(no question)</em>}</span>
        {test.expect.length > 0 && (
          <span className="facts">
            {test.expect.map((f) => {
              const fr = result?.facts.find((x) => x.fact === f)
              const cls = !fr ? '' : fr.in_retrieved ? 'ok' : fr.in_draft ? 'warn' : 'bad'
              return (
                <span key={f} className={`fact ${cls}`} title={factTitle(fr)}>
                  {f}
                </span>
              )
            })}
          </span>
        )}
      </button>
      {selected && result && (
        <div className="detail">
          <p>{result.explanation}</p>
          {result.answer && (
            <blockquote>
              <span className="label">A reader would see</span>
              {result.answer.text}
            </blockquote>
          )}
          {result.conflicts.map((c) => (
            <blockquote key={c.start} className="conflict-quote">
              <span className="label">Competing statement ({c.value})</span>
              {c.sentence}
            </blockquote>
          ))}
        </div>
      )}
      <button className="remove" onClick={onRemove} aria-label={`Remove test: ${test.question}`}>
        ×
      </button>
    </li>
  )
}

function factTitle(fr?: TestResult['facts'][number]): string {
  if (!fr) return ''
  if (fr.in_retrieved) return 'Found in the retrieved passage'
  if (fr.in_draft) return 'In the draft, but not where this question looks'
  return 'Not in the draft'
}
