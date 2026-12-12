import type { ReadingItem } from './tree'

interface Props {
  items: ReadingItem[]
  selectedId: string | null
  onSelect: (id: string) => void
}

/** What a screen reader would announce, top to bottom. Good for a product owner who doesn't use one. */
export function ReadingOrderView({ items, selectedId, onSelect }: Props) {
  if (!items.length) return <p className="muted">Nothing to read. The PDF has no tagged content.</p>
  return (
    <ol className="reading">
      {items.map((item, i) => (
        <li
          key={`${item.nodeId}-${i}`}
          className={`${selectedId === item.nodeId ? 'is-selected' : ''} ${item.missing ? 'is-missing' : ''}`}
          onClick={() => onSelect(item.nodeId)}
        >
          <span className="reading__kind">{item.kind}</span>
          <span>{item.text}</span>
        </li>
      ))}
    </ol>
  )
}
