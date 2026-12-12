import { useRef, useState, type DragEvent } from 'react'

interface Props {
  busy: boolean
  onFile: (file: File) => void
}

/** Drag-and-drop PDF upload (replaces the lab's gr.File input). */
export function UploadZone({ busy, onFile }: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) onFile(file)
  }

  return (
    <div
      className={`upload ${dragging ? 'upload--active' : ''}`}
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      onClick={() => inputRef.current?.click()}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
      aria-label="Upload a PDF"
    >
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) onFile(file)
          e.target.value = ''
        }}
      />
      <strong>{busy ? 'Reading and indexing your PDF…' : 'Drop a PDF here or click to browse'}</strong>
      <span>Max 20 MB. Text PDFs work best (scanned images need OCR first).</span>
    </div>
  )
}
