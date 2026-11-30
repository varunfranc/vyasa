// Runtime proxy: /api/* -> ${API_URL}/v1/*. Reading API_URL at request time
// (not build time) lets the same image run against any backend. If the backend
// is unreachable we answer 503 {offline: true} and the client switches to demo mode.
import type { NextRequest } from 'next/server'

const API_URL = process.env.API_URL ?? 'http://localhost:8000'

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params
  const target = `${API_URL.replace(/\/$/, '')}/v1/${path.map(encodeURIComponent).join('/')}${req.nextUrl.search}`
  const headers = new Headers()
  const auth = req.headers.get('authorization')
  if (auth) headers.set('authorization', auth)
  // x-real-ip / x-forwarded-for: nginx sets the visitor's IP; the backend rate-limits per visitor on it.
  // x-relay-key: judges' copies relay their WhatsApp welcome through here (backend routes/relay.py).
  for (const h of ['content-type', 'range', 'if-none-match', 'if-modified-since', 'x-real-ip', 'x-forwarded-for', 'x-relay-key']) {
    const v = req.headers.get(h)
    if (v) headers.set(h, v)
  }

  try {
    const body = req.method === 'GET' || req.method === 'HEAD' ? undefined : await req.arrayBuffer()
    const res = await fetch(target, { method: req.method, headers, body, cache: 'no-store', signal: AbortSignal.timeout(15000) })
    // Pass through what audio needs (/api/media/* signed URLs): byte ranges for seeking, caching headers.
    const out = new Headers({ 'content-type': res.headers.get('content-type') ?? 'application/json' })
    for (const h of ['content-length', 'content-range', 'accept-ranges', 'cache-control', 'etag', 'last-modified', 'content-disposition']) {
      const v = res.headers.get(h)
      if (v) out.set(h, v)
    }
    return new Response(res.body, { status: res.status, headers: out })
  } catch {
    return Response.json({ detail: 'backend offline', offline: true }, { status: 503 })
  }
}

export { proxy as GET, proxy as HEAD, proxy as POST, proxy as PATCH, proxy as DELETE }
