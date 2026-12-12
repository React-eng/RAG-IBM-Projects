// Typed client for the FastAPI backend. Vite proxies /api to http://localhost:8010.

export interface Doc {
  id: number
  topic: string
  text: string
}

export interface Hit extends Doc {
  rank: number
  /** squared L2 distance from FAISS (vectors are unit length, so 0 = identical, 4 = opposite) */
  distance: number
  /** cosine similarity = 1 - distance / 2 */
  cosine: number
}

export interface Attribution {
  word: string
  /** > 0: this word pulls the expected doc closer; < 0: it pushes it away */
  delta_cosine: number
  rank_without: number
}

export interface Suggestion {
  word: string
  new_rank: number
  new_cosine: number
}

export interface WhyNot {
  doc: Hit
  k: number
  in_top_k: boolean
  rank: number
  total: number
  cosine: number
  cutoff_cosine: number
  gap: number
  attribution: Attribution[]
  suggestions: Suggestion[]
  blockers: Hit[]
  verdict: string
}

export interface Info {
  embedder: 'minilm' | 'lsa'
  index: string
  docs: number
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json() as Promise<T>
}

export const api = {
  info: (signal?: AbortSignal) => fetch('/api/info', { signal }).then(json<Info>),
  docs: (signal?: AbortSignal) => fetch('/api/docs', { signal }).then(json<Doc[]>),
  search: (q: string, k: number, signal?: AbortSignal) =>
    fetch(`/api/search?q=${encodeURIComponent(q)}&k=${k}`, { signal }).then(json<Hit[]>),
  whyNot: (query: string, docId: number, k: number, signal?: AbortSignal) =>
    fetch('/api/why-not', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, doc_id: docId, k }),
      signal,
    }).then(json<WhyNot>),
}
