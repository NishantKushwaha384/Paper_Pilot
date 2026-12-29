import { useEffect, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { api } from './api'
import './index.css'
import Library from './pages/Library'
import Workspace from './pages/Workspace'

type AuthStatus = { enabled: boolean; authenticated: boolean }

function Login({ onLogin }: { onLogin: () => void }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await api<AuthStatus>('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      })
      onLogin()
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="mx-auto max-w-md space-y-5 pt-20">
      <h1>PaperPilot</h1>
      <p className="text-slate-400">Sign in to access your research library.</p>
      <form className="space-y-4 rounded-lg border border-slate-700 p-5" onSubmit={submit}>
        <label className="block space-y-2">
          <span className="text-sm text-slate-300">Password</span>
          <input
            className="w-full rounded-md border border-slate-600 bg-slate-900 px-3 py-2 text-slate-100"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error && <p role="alert" className="text-sm text-rose-300">{error}</p>}
        <button className="w-full" type="submit" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </main>
  )
}

function App() {
  const [status, setStatus] = useState<AuthStatus | null>(null)
  const [error, setError] = useState('')

  async function loadStatus() {
    setError('')
    try {
      setStatus(await api<AuthStatus>('/auth/status'))
    } catch (reason) {
      setError((reason as Error).message)
    }
  }

  async function signOut() {
    setError('')
    try {
      await api('/auth/logout', { method: 'POST' })
      setStatus({ enabled: true, authenticated: false })
    } catch (reason) {
      setError((reason as Error).message)
    }
  }

  useEffect(() => {
    void loadStatus()
  }, [])

  if (error) {
    return (
      <main className="space-y-4">
        <p role="alert" className="text-rose-300">{error}</p>
        <button onClick={() => void loadStatus()}>Retry</button>
      </main>
    )
  }
  if (!status) return <main>Checking sign-in…</main>
  if (status.enabled && !status.authenticated) {
    return <Login onLogin={() => setStatus({ enabled: true, authenticated: true })} />
  }

  return (
    <>
      {status.enabled && (
        <div className="mx-auto flex max-w-7xl justify-end px-4 pt-3 sm:px-6">
          <button onClick={() => void signOut()}>Sign out</button>
        </div>
      )}
      <Routes>
        <Route path="/" element={<Library />} />
        <Route path="/papers/:id" element={<Workspace />} />
      </Routes>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
)
