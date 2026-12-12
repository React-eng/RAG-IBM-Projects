// Typed client for the FastAPI backend (see backend/main.py).

export interface Health {
  status: string
  mode: 'local' | 'watsonx'
  embedder: string
  answerer: string
}

export interface UploadedDoc {
  doc_id: string
  filename: string
  pages: number
  chunks: number
}

export interface Source {
  page: number
  snippet: string
  score: number
}

export interface AnswerResponse {
  answer: string
  sources: Source[]
}

// ---------- Accessibility preview types (see backend/pdf_accessibility.py) ----------

/** One tag in the PDF structure tree: the PDF's equivalent of a DOM element. */
export interface TagNode {
  id: string
  role: string // as written in the PDF, may be a custom tag
  stdRole: string // after RoleMap, e.g. "H1", "Table", "Figure"
  page: number | null
  text: string
  alt: string | null
  actualText: string | null
  lang: string | null
  attrs: Record<string, string | number>
  children: TagNode[]
  /** Text runs and child tags in reading order. */
  content: ({ text: string } | { nodeId: string })[]
}

export type Severity = 'error' | 'warning' | 'info'

export interface A11yIssue {
  severity: Severity
  rule: string
  message: string
  nodeId: string | null
}

export interface A11yReport {
  docId: string
  filename: string
  pages: number
  tagged: boolean
  meta: { title: string | null; lang: string | null; marked: boolean; display_doc_title: boolean }
  tree: TagNode | null
  issues: A11yIssue[]
  counts: Record<Severity, number>
  untaggedChars: number
}

export interface DiffOp {
  op: 'equal' | 'replace' | 'insert' | 'delete'
  before: string[]
  after: string[]
}

export interface A11yDiff {
  before: { filename: string; counts: Record<Severity, number> }
  after: { filename: string; counts: Record<Severity, number> }
  ops: DiffOp[]
  fixedIssues: A11yIssue[]
  newIssues: A11yIssue[]
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail ?? `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),

  upload: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<UploadedDoc>('/api/documents', { method: 'POST', body: form })
  },

  ask: (docId: string, question: string) =>
    request<AnswerResponse>('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_id: docId, question }),
    }),

  summarize: (docId: string) =>
    request<AnswerResponse>(`/api/documents/${docId}/summary`, { method: 'POST' }),

  analyzeA11y: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<A11yReport>('/api/a11y/documents', { method: 'POST', body: form })
  },

  diffA11y: (beforeId: string, afterId: string) =>
    request<A11yDiff>('/api/a11y/diff', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ before_id: beforeId, after_id: afterId }),
    }),
}
