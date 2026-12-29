export type Paper = {
  id: number
  original_name: string
  title: string | null
  page_count: number
  pages_without_text?: number
  status: string
  created_at?: string
}

export type Run = {
  id: number
  paper_id: number
  status: string
  created_at?: string
}

export type Log = {
  agent: string
  status: string
  error: string | null
  started_at: string
  finished_at: string | null
}

export type Evidence = {
  chunk_id?: number
  page: number
  quote: string
  relevance?: number
} | null

export type SearchHit = {
  chunk_id: number
  page: number
  text: string
  score: number
}

export type Result = {
  coverage?: { chunks_read: number; chunks_total: number }
  analysis?: Record<string, string | string[]>
  methodology?: Record<string, string | string[]>
  claims?: { claim: string; status: string; evidence: Evidence }[]
  reproducibility?: {
    score: number | null
    items: { field: string; status: string; evidence: Evidence }[]
  }
  review?: {
    observations: { text: string; kind: string; evidence: Evidence }[]
    future_directions: string[]
  }
}
