import type { WhyNot } from '../api'

interface Props {
  data: WhyNot
  onAddWord: (word: string) => void
  onRemoveWord: (word: string) => void
  onClear: () => void
}

/** Explains where the expected document landed and what would move it. */
export function WhyNotPanel({ data, onAddWord, onRemoveWord, onClear }: Props) {
  const { doc, rank, total, k, cosine, cutoff_cosine, in_top_k } = data
  // Both markers sit on the same 0 → 1 cosine scale.
  const pct = (c: number) => `${Math.min(100, Math.max(0, c * 100))}%`

  return (
    <section className="whynot" aria-live="polite">
      <div className="whynot-head">
        <span className={in_top_k ? 'badge ok' : 'badge miss'}>
          #{rank} of {total}
        </span>
        <span className="topic">{doc.topic}</span>
        <button className="link" onClick={onClear}>
          Change document
        </button>
      </div>
      <blockquote>{doc.text}</blockquote>
      <p className="verdict">{data.verdict}</p>

      <h3>Distance to the cut-off</h3>
      <div className="gauge" role="img" aria-label={`cosine ${cosine}, top-${k} cut-off ${cutoff_cosine}`}>
        <span className="cut" style={{ left: pct(cutoff_cosine) }} title={`top-${k} cut-off`} />
        <span className={in_top_k ? 'dot ok' : 'dot miss'} style={{ left: pct(cosine) }} />
      </div>
      <div className="gauge-legend">
        <span>this doc: cos {cosine.toFixed(3)}</span>
        <span>#{k} result: cos {cutoff_cosine.toFixed(3)}</span>
      </div>

      {data.attribution.length > 0 && (
        <>
          <h3>What each query word does to it</h3>
          <p className="hint">Each word is removed in turn and the search is run again.</p>
          <div className="chips">
            {data.attribution.map((a) => {
              const kind = a.delta_cosine > 0.005 ? 'helps' : a.delta_cosine < -0.005 ? 'hurts' : 'neutral'
              return (
                <button
                  key={a.word}
                  className={`chip ${kind}`}
                  onClick={() => onRemoveWord(a.word)}
                  title={`Without “${a.word}” it would rank #${a.rank_without}. Click to remove.`}
                >
                  {a.word} <small>{a.delta_cosine > 0 ? '+' : ''}{a.delta_cosine.toFixed(3)}</small>
                </button>
              )
            })}
          </div>
        </>
      )}

      {!in_top_k && data.suggestions.length > 0 && (
        <>
          <h3>Words from the document that would lift it</h3>
          <div className="chips">
            {data.suggestions.map((s) => (
              <button key={s.word} className="chip add" onClick={() => onAddWord(s.word)}>
                + {s.word} <small>→ #{s.new_rank}</small>
              </button>
            ))}
          </div>
        </>
      )}

      {data.blockers.length > 0 && !in_top_k && (
        <>
          <h3>What is beating it</h3>
          <ul className="blockers">
            {data.blockers.map((b) => (
              <li key={b.id}>
                <span className="rank">#{b.rank}</span> <span className="topic">{b.topic}</span> {b.text}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
