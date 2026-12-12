import type { Hit } from '../api'

interface Props {
  hits: Hit[]
  pinnedId: number | null
  onPin: (id: number) => void
}

/** Top-k FAISS results. A bar shows cosine similarity (0 → 1). */
export function ResultList({ hits, pinnedId, onPin }: Props) {
  if (hits.length === 0) return <p className="muted">Type a query to search.</p>
  return (
    <ol className="results">
      {hits.map((h) => (
        <li key={h.id} className={h.id === pinnedId ? 'hit pinned' : 'hit'}>
          <div className="hit-head">
            <span className="rank">#{h.rank}</span>
            <span className="topic">{h.topic}</span>
            <span className="score" title={`squared L2 distance ${h.distance}`}>
              cos {h.cosine.toFixed(3)}
            </span>
          </div>
          <div className="bar">
            <span style={{ width: `${Math.max(0, h.cosine) * 100}%` }} />
          </div>
          <p>{h.text}</p>
          {h.id !== pinnedId && (
            <button className="link" onClick={() => onPin(h.id)}>
              Explain this one
            </button>
          )}
        </li>
      ))}
    </ol>
  )
}
