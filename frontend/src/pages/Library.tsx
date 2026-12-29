import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import type { Paper, Run } from '../types'

const RUN_BADGE: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  running: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  queued: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
}

export default function Library() {
  const navigate = useNavigate()
  const [papers, setPapers] = useState<Paper[] | null>(null)
  const [runs, setRuns] = useState<Run[]>([])
  const [query, setQuery] = useState('')
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null)
  const [message, setMessage] = useState<{ text: string; tone: 'info' | 'error' | 'success' } | null>(null)

  const load = useCallback(async () => {
    try {
      const [paperList, runList] = await Promise.all([
        api<Paper[]>('/papers'),
        api<Run[]>('/runs'),
      ])
      setPapers(paperList)
      setRuns(runList)
    } catch (error) {
      setMessage({ text: (error as Error).message, tone: 'error' })
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function upload(file: File) {
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setMessage({ text: 'Please select a PDF file.', tone: 'error' })
      return
    }
    const body = new FormData()
    body.append('file', file)
    setUploading(true)
    setMessage({ text: `Uploading and extracting "${file.name}"…`, tone: 'info' })
    try {
      const created = await api<Paper>('/papers/upload', { method: 'POST', body })
      setMessage({
        text: created.status === 'needs_ocr'
          ? `Uploaded "${created.original_name}", but no extractable text was found (scanned PDF).`
          : `Uploaded "${created.title ?? created.original_name}" (${created.page_count} pages).`,
        tone: created.status === 'needs_ocr' ? 'info' : 'success',
      })
      await load()
    } catch (error) {
      setMessage({ text: (error as Error).message, tone: 'error' })
    } finally {
      setUploading(false)
    }
  }

  async function remove(id: number) {
    try {
      await api(`/papers/${id}`, { method: 'DELETE' })
      setConfirmDeleteId(null)
      setMessage({ text: 'Paper deleted.', tone: 'info' })
      await load()
    } catch (error) {
      setMessage({ text: (error as Error).message, tone: 'error' })
    }
  }

  const latestRunByPaper = useMemo(() => {
    const map = new Map<number, Run>()
    for (const run of runs) {
      if (!map.has(run.paper_id)) map.set(run.paper_id, run)
    }
    return map
  }, [runs])

  const filtered = useMemo(() => {
    if (!papers) return []
    const q = query.trim().toLowerCase()
    if (!q) return papers
    return papers.filter(
      (p) =>
        (p.title ?? '').toLowerCase().includes(q) ||
        p.original_name.toLowerCase().includes(q),
    )
  }, [papers, query])

  const count = (...states: string[]) => runs.filter((r) => states.includes(r.status)).length

  return (
    <main className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <h1>PaperPilot</h1>
          <p className="mt-1 text-sm text-slate-400">
            Upload research PDFs to verify claims, score reproducibility, and generate grounded reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded-full border border-slate-700 bg-slate-800/60 px-3 py-1 text-slate-300">
            {papers?.length ?? 0} papers
          </span>
          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-emerald-300">
            {count('completed')} completed
          </span>
          {count('queued', 'running') > 0 && (
            <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-sky-300">
              {count('queued', 'running')} running
            </span>
          )}
        </div>
      </header>

      <section
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          const file = e.dataTransfer.files?.[0]
          if (file) void upload(file)
        }}
        className={`rounded-lg border-2 border-dashed p-6 text-center transition ${
          dragging
            ? 'border-sky-400 bg-sky-500/10'
            : 'border-slate-700 bg-slate-900/40 hover:border-slate-600'
        }`}
      >
        <p className="text-sm font-medium text-slate-200">
          {uploading ? 'Processing PDF…' : 'Drag & drop a PDF here, or choose a file'}
        </p>
        <p className="mt-1 text-xs text-slate-400">Text-based PDFs up to 25 MB</p>
        <label className="mt-4 inline-block cursor-pointer rounded-md border border-slate-600 bg-slate-800 px-4 py-2 text-sm font-medium text-slate-100 hover:bg-slate-700">
          Choose PDF
          <input
            type="file"
            accept="application/pdf"
            disabled={uploading}
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) void upload(file)
              e.target.value = ''
            }}
          />
        </label>
      </section>

      {message && (
        <p
          role="status"
          className={`rounded-md border px-4 py-2.5 text-sm ${
            message.tone === 'error'
              ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
              : message.tone === 'success'
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                : 'border-slate-700 bg-slate-800/60 text-slate-200'
          }`}
        >
          {message.text}
        </p>
      )}

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="my-0">Library</h2>
          {papers && papers.length > 0 && (
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by title or filename…"
              className="w-full rounded-md border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none sm:w-64"
            />
          )}
        </div>

        {papers === null ? (
          <p className="text-sm text-slate-400">Loading papers…</p>
        ) : papers.length === 0 ? (
          <div className="rounded-lg border border-slate-800 bg-slate-900/30 p-8 text-center text-sm text-slate-400">
            No papers yet. Upload a PDF above to get started.
          </div>
        ) : filtered.length === 0 ? (
          <p className="text-sm text-slate-400">No papers match “{query}”.</p>
        ) : (
          <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800 bg-slate-900/30">
            {filtered.map((p) => {
              const latest = latestRunByPaper.get(p.id)
              return (
                <li
                  key={p.id}
                  className="flex flex-wrap items-center justify-between gap-4 px-4 py-3.5"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/papers/${p.id}`}
                        className="truncate text-base font-medium text-sky-300 no-underline hover:underline"
                      >
                        {p.title ?? p.original_name}
                      </Link>
                      {p.status === 'needs_ocr' ? (
                        <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-xs text-amber-300">
                          Scanned / Needs OCR
                        </span>
                      ) : (
                        <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                          {p.page_count} {p.page_count === 1 ? 'page' : 'pages'}
                        </span>
                      )}
                      {latest && (
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs capitalize ${
                            RUN_BADGE[latest.status] ?? 'border-slate-700 text-slate-300'
                          }`}
                        >
                          Analysis: {latest.status}
                        </span>
                      )}
                    </div>
                    {p.title && (
                      <p className="mt-0.5 truncate text-xs text-slate-400">{p.original_name}</p>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <button onClick={() => navigate(`/papers/${p.id}`)}>Open</button>
                    {confirmDeleteId === p.id ? (
                      <>
                        <button
                          onClick={() => void remove(p.id)}
                          className="border-rose-500/50 bg-rose-600/80 text-white hover:bg-rose-600"
                        >
                          Confirm delete
                        </button>
                        <button onClick={() => setConfirmDeleteId(null)}>Cancel</button>
                      </>
                    ) : (
                      <button
                        onClick={() => setConfirmDeleteId(p.id)}
                        className="text-slate-300 hover:border-rose-500/40 hover:text-rose-300"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </section>
    </main>
  )
}
