// Typed client for the FastAPI backend (see backend/main.py).
// The Vite dev server proxies /api to http://localhost:8020.

/** One doc test: a question a reader will ask + facts a correct answer must contain. */
export interface DocTest {
  id: string
  question: string
  expect: string[]
}

export type Status = 'pass' | 'conflict' | 'buried' | 'missing_fact' | 'no_answer'

export interface Span {
  start: number
  end: number
}

export interface TestResult {
  id: string
  status: Status
  /** Retrieval score of the best passage for this question (0..1). */
  score: number
  /** The passages a RAG chatbot would retrieve for this question (top-k above the bar). */
  evidence: (Span & { chunk_id: number; score: number })[]
  /** When nothing clears the bar: the closest passage, for context. */
  best_guess: (Span & { chunk_id: number }) | null
  /** The sentence a reader would most likely be shown as the answer. */
  answer: (Span & { text: string }) | null
  facts: { fact: string; in_retrieved: boolean; in_draft: boolean; where: Span | null }[]
  conflicts: (Span & { chunk_id: number; value: string; sentence: string })[]
  explanation: string
}

export interface RunResponse {
  chunks: (Span & { id: number; heading: string })[]
  results: TestResult[]
  threshold: number
  mode: string
  ms: number
}

export interface Info {
  mode: string
  default_threshold: number
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json() as Promise<T>
}

export const getInfo = () => fetch('/api/info').then(json<Info>)

export const getSample = () => fetch('/api/sample').then(json<{ draft: string; tests: DocTest[] }>)

export function runTests(
  draft: string,
  tests: DocTest[],
  threshold: number,
  signal: AbortSignal,
): Promise<RunResponse> {
  return fetch('/api/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ draft, tests, threshold }),
    signal,
  }).then(json<RunResponse>)
}
