import { describeEdit, type Edit } from '../diff'

/** Something an edit did to the test suite. */
export interface LogEvent {
  id: number
  time: string
  edit: Edit
  broke: string[] // questions that went from pass to not-pass
  fixed: string[] // questions that went from not-pass to pass
  /** The draft before this edit, so the latest edit can be reverted. */
  before: string
}

interface Props {
  events: LogEvent[]
  onRevert: (e: LogEvent) => void
}

/**
 * The "blame" view: every edit that changed a test's outcome, newest first.
 * Like a CI history, but per edit instead of per commit.
 */
export function EditLog({ events, onRevert }: Props) {
  if (!events.length) {
    return <p className="hint">Edits that break or fix a test show up here.</p>
  }
  return (
    <ol className="log">
      {events.map((e, i) => (
        <li key={e.id} className={e.broke.length ? 'log-broke' : 'log-fixed'}>
          <div className="log-head">
            <time>{e.time}</time>
            <span className="log-edit">{describeEdit(e.edit)}</span>
            {i === 0 && e.broke.length > 0 && (
              <button className="link" onClick={() => onRevert(e)}>
                Undo this edit
              </button>
            )}
          </div>
          {e.broke.map((q) => (
            <div key={'b' + q} className="log-line">✗ broke “{q}”</div>
          ))}
          {e.fixed.map((q) => (
            <div key={'f' + q} className="log-line">✓ fixed “{q}”</div>
          ))}
        </li>
      ))}
    </ol>
  )
}
