// The ideas being tracked. Each is a short phrase in plain words; it's used
// as a retrieval query against every version, so describe the *idea*, not
// the exact sentence ("offline maps", not "The app must work fully offline").

import type { Idea } from '../api'

interface Props {
  ideas: Idea[]
  selectedId: string | null
  onChange: (ideas: Idea[]) => void
  onSelect: (id: string) => void
}

let counter = 100
const newId = () => `i${++counter}`

export function IdeaList({ ideas, selectedId, onChange, onSelect }: Props) {
  const update = (id: string, text: string) => onChange(ideas.map((i) => (i.id === id ? { ...i, text } : i)))
  const remove = (id: string) => onChange(ideas.filter((i) => i.id !== id))
  const add = () => {
    const idea = { id: newId(), text: '' }
    onChange([...ideas, idea])
    onSelect(idea.id)
  }

  return (
    <section className="panel ideas">
      <h2>Ideas to follow</h2>
      <ul>
        {ideas.map((idea) => (
          <li key={idea.id} className={idea.id === selectedId ? 'selected' : undefined}>
            <input
              value={idea.text}
              placeholder="e.g. dark mode"
              aria-label="Idea"
              autoFocus={idea.text === ''} // focus a freshly added idea
              onFocus={() => onSelect(idea.id)}
              onChange={(e) => update(idea.id, e.target.value)}
            />
            <button className="icon" aria-label={`Remove ${idea.text || 'idea'}`} onClick={() => remove(idea.id)}>×</button>
          </li>
        ))}
      </ul>
      <button onClick={add} disabled={ideas.length >= 20}>+ Add idea</button>
    </section>
  )
}
