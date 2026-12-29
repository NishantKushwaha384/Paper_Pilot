import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import type { Evidence, Log, Paper, Result, Run, SearchHit } from '../types'

const TABS = [
  'Activity',
  'Overview',
  'Evidence',
  'Reproducibility',
  'Review',
  'Search',
  'Report',
] as const

const STEPS = ['analyst', 'methodology', 'verification', 'reproducibility', 'reviewer'] as const

const STATUS_BADGE: Record<string, string> = {
  supported: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  found: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  completed: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  documented: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  partial: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
  insufficient_evidence: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
  queued: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
  hypothesis: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
  running: 'border-sky-500/30 bg-sky-500/15 text-sky-300',
  contradicted: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
  missing: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
  failed: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
  unverified: 'border-slate-600 bg-slate-800 text-slate-300',
  manual_check: 'border-slate-600 bg-slate-800 text-slate-300',
  not_applicable: 'border-slate-700 bg-slate-800/50 text-slate-400',
}

function badgeClass(value: string) {
  return STATUS_BADGE[value] ?? 'border-slate-700 bg-slate-800 text-slate-300'
}

export default function Workspace() {
  const { id } = useParams()
  const [paper, setPaper] = useState<Paper | null>(null)
  const [paperError, setPaperError] = useState('')
  const [runs, setRuns] = useState<Run[]>([])
  const [tab, setTab] = useState<(typeof TABS)[number]>('Activity')
  const [page, setPage] = useState(1)
  const [runId, setRunId] = useState<number | null>(null)
  const [status, setStatus] = useState('not started')
  const [logs, setLogs] = useState<Log[]>([])
  const [result, setResult] = useState<Result>({})
  const [report, setReport] = useState('')
  const [message, setMessage] = useState('')
  const [copied, setCopied] = useState(false)

  const [searchQuery, setSearchQuery] = useState('')
  const [searchHits, setSearchHits] = useState<SearchHit[] | null>(null)
  const [searching, setSearching] = useState(false)

  const busy = status === 'queued' || status === 'running'
  const needsOcr = paper?.status === 'needs_ocr'
  const fail = (error: Error) => setMessage(error.message)

  useEffect(() => {
    setPaper(null)
    setPaperError('')
    setRuns([])
    setRunId(null)
    setStatus('not started')
    setLogs([])
    setResult({})
    setReport('')
    setMessage('')
    setSearchHits(null)
    setPage(1)

    Promise.all([
      api<Paper>(`/papers/${id}`),
      api<Run[]>(`/runs?paper_id=${id}`),
    ])
      .then(([p, r]) => {
        setPaper(p)
        setRuns(r)
        setRunId(r[0]?.id ?? null)
      })
      .catch((error: Error) => setPaperError(error.message))
  }, [id])

  useEffect(() => {
    if (runId === null) return
    let timer: number | undefined
    let stopped = false

    async function poll() {
      try {
        const [state, data] = await Promise.all([
          api<{ status: string; logs: Log[] }>(`/analysis/${runId}/status`),
          api<Result>(`/analysis/${runId}/result`),
        ])
        const text = state.status === 'completed' ? await api<string>(`/reports/${runId}`) : ''
        if (stopped) return
        setStatus(state.status)
        setLogs(state.logs)
        setResult(data)
        setReport(text)
        if (state.status === 'queued' || state.status === 'running') {
          timer = window.setTimeout(poll, 2000)
        }
      } catch (error) {
        if (!stopped) fail(error as Error)
      }
    }

    void poll()
    return () => {
      stopped = true
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [runId])

  async function start() {
    setMessage('')
    try {
      const run = await api<{ run_id: number }>(`/analysis/${id}/start`, { method: 'POST' })
      setStatus('queued')
      setLogs([])
      setResult({})
      setReport('')
      setRunId(run.run_id)
      setRuns((prev) => [{ id: run.run_id, paper_id: Number(id), status: 'queued' }, ...prev])
      setTab('Activity')
    } catch (error) {
      fail(error as Error)
    }
  }

  async function runSearch(e: React.FormEvent) {
    e.preventDefault()
    const q = searchQuery.trim()
    if (!q) return
    setSearching(true)
    setMessage('')
    try {
      const hits = await api<SearchHit[]>(`/search/${id}?q=${encodeURIComponent(q)}&k=5`)
      setSearchHits(hits)
    } catch (error) {
      fail(error as Error)
    } finally {
      setSearching(false)
    }
  }

  async function copyReport() {
    if (!report) return
    try {
      await navigator.clipboard.writeText(report)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setMessage('Could not copy to clipboard.')
    }
  }

  const cite = (e: Evidence) =>
    e && (
      <blockquote className="mt-2">
        <button
          onClick={() => setPage(e.page)}
          title={`Jump PDF viewer to page ${e.page}`}
          className="block w-full rounded-md border-0 bg-[#f2d55c] px-3 py-2 text-left font-['Source_Serif_4',serif] text-sm text-slate-900 hover:bg-[#f7df79]"
        >
          “{e.quote}”{' '}
          <span className="font-['IBM_Plex_Sans',sans-serif] text-xs font-semibold text-slate-700">
            (page {e.page}
            {e.relevance !== undefined ? ` · ${Math.round(e.relevance * 100)}% match` : ''} — click to view)
          </span>
        </button>
      </blockquote>
    )

  const fields = (data?: Record<string, string | string[]>) =>
    Object.entries(data ?? {})
      .filter(([name]) => name !== 'claims')
      .map(([name, value]) => (
        <div key={name} className="rounded-md border border-slate-800 bg-slate-900/40 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            {name.replaceAll('_', ' ')}
          </p>
          <p className="mt-1 text-sm leading-relaxed text-slate-200">
            {Array.isArray(value) ? value.join('; ') || 'None listed' : value || 'None listed'}
          </p>
        </div>
      ))

  const seconds = (l: Log) => {
    if (!l.finished_at) return ''
    const ms = Date.parse(l.finished_at) - Date.parse(l.started_at)
    return Number.isFinite(ms) ? `${Math.max(0, Math.round(ms / 1000))} s` : ''
  }

  if (paperError) {
    return (
      <main className="space-y-4">
        <Link to="/">← All papers</Link>
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-6 text-rose-200">
          <h2 className="my-0 text-lg">Could not load paper</h2>
          <p className="mt-1 text-sm">{paperError}</p>
        </div>
      </main>
    )
  }

  return (
    <main className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
        <div className="min-w-0">
          <Link to="/" className="text-sm">
            ← All papers
          </Link>
          <h1 className="mt-1 truncate text-2xl">
            {paper ? (paper.title ?? paper.original_name) : 'Loading paper…'}
          </h1>
          {paper && (
            <p className="text-xs text-slate-400">
              {paper.original_name} · {paper.page_count} {paper.page_count === 1 ? 'page' : 'pages'}
              {needsOcr ? ' · Scanned images only (needs OCR)' : ''}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {runs.length > 1 && (
            <select
              aria-label="Select analysis run"
              value={runId ?? ''}
              onChange={(e) => setRunId(Number(e.target.value))}
              className="rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-slate-200"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  Run #{r.id} ({r.status})
                </option>
              ))}
            </select>
          )}
          <button
            onClick={() => void start()}
            disabled={busy || needsOcr || !paper}
            className="border-sky-500/50 bg-sky-600 text-white hover:bg-sky-500"
          >
            {busy ? 'Analysing…' : runId ? 'Re-analyse paper' : 'Analyse paper'}
          </button>
          <span
            role="status"
            className={`rounded-full border px-2.5 py-1 text-xs capitalize ${badgeClass(status)}`}
          >
            {status}
          </span>
        </div>
      </div>

      {needsOcr && (
        <div className="rounded-md border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-200">
          This PDF has no extractable text (scanned images only), so automated analysis and search are disabled.
        </div>
      )}

      {message && (
        <p role="status" className="rounded-md border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          {message}
        </p>
      )}

      <nav className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="min-w-0 space-y-4">
          {tab === 'Activity' && (
            <div className="space-y-3">
              {runId === null ? (
                <div className="rounded-lg border border-slate-800 bg-slate-900/30 p-6 text-sm text-slate-400">
                  No analysis yet. Select <strong>Analyse paper</strong> to run the 5-step pipeline.
                </div>
              ) : (
                <ol className="space-y-2">
                  {STEPS.map((step, index) => {
                    const log = logs.find((l) => l.agent === step)
                    const stepStatus = log?.status ?? 'pending'
                    return (
                      <li
                        key={step}
                        className="rounded-lg border border-slate-800 bg-slate-900/40 px-4 py-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium capitalize text-slate-100">
                            {index + 1}. {step}
                          </span>
                          <div className="flex items-center gap-2">
                            {log && seconds(log) && (
                              <span className="text-xs text-slate-400">{seconds(log)}</span>
                            )}
                            <span
                              className={`rounded-full border px-2 py-0.5 text-xs capitalize ${badgeClass(stepStatus)}`}
                            >
                              {stepStatus}
                            </span>
                          </div>
                        </div>
                        {log?.error && (
                          <p className="mt-2 rounded bg-rose-500/10 p-2 text-xs text-rose-300">
                            {log.error}
                          </p>
                        )}
                      </li>
                    )
                  })}
                </ol>
              )}
            </div>
          )}

          {tab === 'Overview' && (
            <div className="space-y-3">
              {!result.analysis ? (
                <p className="text-sm text-slate-400">Overview will appear once the analyst step completes.</p>
              ) : (
                <>
                  {result.coverage && (
                    <p className="rounded-md border border-slate-800 bg-slate-900/50 px-3 py-2 text-xs text-slate-300">
                      Full-text agents read <strong>{result.coverage.chunks_read}</strong> of{' '}
                      <strong>{result.coverage.chunks_total}</strong> chunks. Overview and methodology are not individually quote-verified.
                    </p>
                  )}
                  <div className="space-y-2">{fields(result.analysis)}</div>
                  {result.methodology && (
                    <>
                      <h2 className="pt-2">Methodology</h2>
                      <div className="space-y-2">{fields(result.methodology)}</div>
                    </>
                  )}
                </>
              )}
            </div>
          )}

          {tab === 'Evidence' && (
            <div className="space-y-3">
              {!result.claims?.length ? (
                <p className="text-sm text-slate-400">Verified claims will appear once the verification step completes.</p>
              ) : (
                <ul className="space-y-3">
                  {result.claims.map((c, i) => (
                    <li key={i} className="rounded-lg border border-slate-800 bg-slate-900/40 p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <p className="flex-1 text-sm font-medium text-slate-100">{c.claim}</p>
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-xs capitalize ${badgeClass(c.status)}`}
                        >
                          {c.status.replaceAll('_', ' ')}
                        </span>
                      </div>
                      {cite(c.evidence)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === 'Reproducibility' && (
            <div className="space-y-3">
              {!result.reproducibility ? (
                <p className="text-sm text-slate-400">Reproducibility checklist will appear once that step completes.</p>
              ) : (
                <>
                  <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-4">
                    <div className="flex items-center justify-between">
                      <h2 className="my-0 text-base">Completeness Score</h2>
                      <span className="text-lg font-semibold text-slate-100">
                        {result.reproducibility.score !== null ? `${result.reproducibility.score}%` : 'Not scored'}
                      </span>
                    </div>
                    {result.reproducibility.score !== null && (
                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className="h-full bg-emerald-400 transition-all"
                          style={{ width: `${result.reproducibility.score}%` }}
                        />
                      </div>
                    )}
                  </div>
                  <ul className="space-y-2">
                    {result.reproducibility.items.map((r) => (
                      <li key={r.field} className="rounded-lg border border-slate-800 bg-slate-900/40 p-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium capitalize text-slate-100">{r.field}</span>
                          <span
                            className={`rounded-full border px-2 py-0.5 text-xs capitalize ${badgeClass(r.status)}`}
                          >
                            {r.status.replaceAll('_', ' ')}
                          </span>
                        </div>
                        {cite(r.evidence)}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}

          {tab === 'Review' && (
            <div className="space-y-4">
              {!result.review ? (
                <p className="text-sm text-slate-400">Critical review will appear once the reviewer step completes.</p>
              ) : (
                <>
                  <ul className="space-y-3">
                    {result.review.observations.map((o, i) => (
                      <li key={i} className="rounded-lg border border-slate-800 bg-slate-900/40 p-4">
                        <span
                          className={`inline-block rounded-full border px-2 py-0.5 text-xs ${badgeClass(o.kind)}`}
                        >
                          {o.kind === 'documented' ? 'Stated in paper' : 'AI hypothesis'}
                        </span>
                        <p className="mt-2 text-sm leading-relaxed text-slate-200">{o.text}</p>
                        {cite(o.evidence)}
                      </li>
                    ))}
                  </ul>
                  {result.review.future_directions.length > 0 && (
                    <div className="rounded-lg border border-slate-800 bg-slate-900/40 p-4">
                      <h2 className="my-0 text-base">Future Directions</h2>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-300">
                        {result.review.future_directions.map((d, i) => (
                          <li key={i}>{d}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {tab === 'Search' && (
            <div className="space-y-3">
              <form onSubmit={(e) => void runSearch(e)} className="flex gap-2">
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search passages semantically (e.g. learning rate, dataset split)…"
                  disabled={needsOcr || searching}
                  className="flex-1 rounded-md border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                />
                <button type="submit" disabled={needsOcr || searching || !searchQuery.trim()}>
                  {searching ? 'Searching…' : 'Search'}
                </button>
              </form>
              {searchHits === null ? (
                <p className="text-sm text-slate-400">
                  Enter a query to search indexed passages in this paper.
                </p>
              ) : searchHits.length === 0 ? (
                <p className="text-sm text-slate-400">No matching passages found.</p>
              ) : (
                <ul className="space-y-2">
                  {searchHits.map((hit) => (
                    <li
                      key={hit.chunk_id}
                      className="rounded-lg border border-slate-800 bg-slate-900/40 p-3"
                    >
                      <div className="flex items-center justify-between text-xs text-slate-400">
                        <span>Match score: {Math.round(hit.score * 100)}%</span>
                        <button onClick={() => setPage(hit.page)} className="px-2 py-0.5 text-xs">
                          Page {hit.page}
                        </button>
                      </div>
                      <p className="mt-2 text-sm leading-relaxed text-slate-200">{hit.text}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === 'Report' && (
            <div className="space-y-3">
              {!report ? (
                <p className="text-sm text-slate-400">
                  The full Markdown report will be available once the analysis completes.
                </p>
              ) : (
                <>
                  <div className="flex flex-wrap gap-2">
                    <a
                      download="report.md"
                      href={`/api/reports/${runId}`}
                      className="inline-block rounded-md border border-slate-600 bg-slate-800 px-3 py-1.5 text-sm font-medium text-slate-100 no-underline hover:bg-slate-700"
                    >
                      Download report.md
                    </a>
                    <button onClick={() => void copyReport()}>
                      {copied ? 'Copied!' : 'Copy Markdown'}
                    </button>
                  </div>
                  <pre className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 text-slate-200">
                    {report}
                  </pre>
                </>
              )}
            </div>
          )}
        </section>

        <section className="space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>PDF Viewer</span>
            <span>Showing page {page}</span>
          </div>
          <iframe
            key={`${id}-${page}`}
            title="Paper PDF"
            className="h-[80vh] w-full rounded-lg border border-slate-800 bg-white"
            src={`/api/papers/${id}/file#page=${page}`}
          />
        </section>
      </div>
    </main>
  )
}
