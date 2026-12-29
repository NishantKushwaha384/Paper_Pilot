export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const reply = await fetch(`/api${path}`, init)
  if (!reply.ok) {
    const body = await reply.json().catch(() => null)
    throw new Error(body?.detail?.toString() ?? `Request failed (${reply.status}). Is the backend running?`)
  }
  const isJson = reply.headers.get('content-type')?.includes('json')
  return (reply.status === 204 ? null : isJson ? await reply.json() : await reply.text()) as T
}
