// Typed client for the FastAPI backend (see backend/main.py).
// The Vite dev server proxies /api to http://localhost:8030.

/** One saved version of the document (a commit, a draft, a snapshot). */
export interface DocVersion {
  id: string
  label: string
  text: string
  date?: string | null
  /** Commit subject or a short note about what changed. */
  note?: string | null
}

/** An idea to follow through the versions, written in plain words. */
export interface Idea {
  id: string
  text: string
}

/** How firmly the best-matching sentence states the idea. */
export type Commitment = 'must' | 'should' | 'stated' | 'maybe' | 'excluded'

/** What happened to the idea in this version, compared with the previous one. */
export type EventKind =
  | 'introduced' | 'returned' | 'removed' | 'excluded' | 'softened' | 'firmed'
  | 'moved' | 'reworded' | 'edited' | 'steady' | 'absent'

export interface Span {
  start: number
  end: number
}

export interface DiffOp {
  op: 'eq' | 'del' | 'ins'
  text: string
}

/** One cell of the ideas x versions grid. */
export interface Cell {
  version: number
  /** True when the best passage clears the relevance bar. */
  present: boolean
  /** Retrieval score of the best passage in this version (0..1). */
  score: number
  heading?: string
  passage?: Span
  /** Sentence inside the passage that carries the idea. */
  sentence?: Span & { text: string }
  commitment?: Commitment
  event: EventKind
  notes: string[]
  /** Word diff against `diff_from` (the previous version where it was present). */
  diff?: DiffOp[]
  diff_from?: number
  /** For removed / absent cells: where and how the idea was last stated. */
  last_seen?: { version: number; text: string }
}

export interface IdeaResult {
  id: string
  text: string
  summary: string
  cells: Cell[]
}

export interface AnalyzeResponse {
  ideas: IdeaResult[]
  threshold: number
  mode: string
  ms: number
}

export interface Info {
  mode: 'lexical' | 'hybrid'
  default_threshold: number
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    // FastAPI puts user-facing errors in {detail}
    const body = await res.json().catch(() => null)
    const detail = body && typeof body.detail === 'string' ? body.detail : `${res.status} ${res.statusText}`
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const getInfo = () => fetch('/api/info').then(json<Info>)

export const getSample = () => fetch('/api/sample').then(json<{ versions: DocVersion[]; ideas: Idea[] }>)

export function getGitVersions(repo: string, file: string, maxVersions: number): Promise<{ versions: DocVersion[] }> {
  return fetch('/api/git', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ repo, file, max_versions: maxVersions }),
  }).then(json<{ versions: DocVersion[] }>)
}

export function analyze(
  versions: DocVersion[],
  ideas: Idea[],
  threshold: number,
  signal: AbortSignal,
): Promise<AnalyzeResponse> {
  return fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ versions, ideas, threshold }),
    signal,
  }).then(json<AnalyzeResponse>)
}
