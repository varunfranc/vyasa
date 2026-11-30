'use client'
// Typed client for the Vyas ji backend. Every call goes through /api/* (the
// runtime proxy in app/api/[...path]). When the backend is offline the call
// resolves with demo data instead, and isDemo() turns true so screens can say so.
import { demoBlessing, demoCall, demoHome, demoMe, demoMemories, demoStatus } from './mock'
import type {
  AuthPoll,
  AuthStart,
  BlessingCreated,
  CallJoin,
  CallSummary,
  GiftInput,
  Home,
  Me,
  Memories,
  Onboarding,
  PublicBlessing,
  Settings,
  Status,
} from './types'

const TOKEN_KEY = 'vj.token'
let demo = false
const listeners = new Set<(d: boolean) => void>()

export const isDemo = () => demo
export const onDemoChange = (fn: (d: boolean) => void) => {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}
function setDemo(d: boolean) {
  if (demo === d) return
  demo = d
  listeners.forEach((fn) => fn(d))
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}
export function setToken(t: string | null) {
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* private mode: keep going without persistence */
  }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

/** Short reason code in a FastAPI error ({detail: "not_on_whatsapp"} or {detail: {code}}). */
function detailCode(d: unknown): string {
  if (typeof d === 'string') return d
  if (d && typeof d === 'object' && 'code' in d) return String((d as { code: unknown }).code)
  return ''
}

async function call<T>(method: string, path: string, body?: unknown, fallback?: T): Promise<T> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.authorization = `Bearer ${token}`
  if (body !== undefined) headers['content-type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    if (fallback !== undefined) {
      setDemo(true)
      return fallback
    }
    throw new ApiError(0, 'network')
  }
  if (res.status === 503 && fallback !== undefined) {
    setDemo(true)
    return fallback
  }
  // Signed-in screens with a missing or stale token: start over at signup
  // instead of showing empty screens.
  const isPublic = /^\/(auth|public|status)/.test(path)
  if (res.status === 401 && !isPublic && typeof window !== 'undefined') {
    setToken(null)
    // Full reload on purpose: this runs outside React and should drop any stale state.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    if (!window.location.pathname.startsWith('/signup')) window.location.assign('/signup')
  }
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new ApiError(res.status, detailCode(detail?.detail) || res.statusText)
  }
  setDemo(false)
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  status: () => call<Status>('GET', '/status', undefined, demoStatus),

  authStart: (ref?: string) =>
    call<AuthStart>('POST', '/auth/start', ref ? { ref } : {}, {
      code: 'DEMO42',
      poll_secret: 'demo',
      wa_link: 'https://wa.me/?text=' + encodeURIComponent('Namaste Vyas ji DEMO42'),
      expires_at: new Date(Date.now() + 600_000).toISOString(),
    }),
  authPoll: (code: string, poll_secret: string) =>
    call<AuthPoll>('POST', '/auth/poll', { code, poll_secret }, { status: 'pending' }),
  /** Main sign-in: type a number, Vyasa Ji sends a WhatsApp message with a link (or reply "Haan"). */
  // instant: a new number is signed in at once ("verified" + token); a number that already
  // has an account gets the WhatsApp confirmation ("pending"), so typing someone's number
  // can't open their account.
  authPhone: (phone: string, ref?: string) =>
    call<{
      status?: 'verified' | 'pending'
      token?: string
      needs_onboarding?: boolean
      vyas_ji_number?: string | null
      code?: string
      poll_secret?: string
      expires_at?: string
      phone_masked: string
    }>('POST', '/auth/phone', { phone, instant: true, ...(ref ? { ref } : {}) }),
  /** The link in that WhatsApp message opens /judiye/[token], which confirms here. */
  authConfirm: (token: string) => call<AuthPoll>('POST', '/auth/confirm', { token }),
  /** Demo sign-in for when WhatsApp is not linked (judges with no keys). */
  authDemo: () =>
    call<AuthPoll>('POST', '/auth/demo', undefined, { status: 'verified', token: 'demo-token', phone_masked: 'Demo', needs_onboarding: true }),
  logout: () => call<void>('POST', '/auth/logout', undefined, undefined as void),

  onboarding: (o: Onboarding) => call<Me>('POST', '/me/onboarding', o, { ...demoMe, display_name: o.name, call_time: o.call_time ?? null }),
  me: () => call<Me>('GET', '/me', undefined, demoMe),
  settings: (s: Settings) => call<Me>('PATCH', '/me/settings', s, { ...demoMe, ...s }),
  home: () => call<Home>('GET', '/home', undefined, demoHome),

  memories: () => call<Memories>('GET', '/me/memories', undefined, demoMemories),
  forget: (id: string) => call<void>('DELETE', `/me/memories/${encodeURIComponent(id)}`, undefined, undefined as void),
  forgetAll: () => call<void>('DELETE', '/me/memories', undefined, undefined as void),

  startCall: () => call<CallJoin>('POST', '/calls'),
  answerCall: (id: string) => call<CallJoin>('POST', `/calls/${encodeURIComponent(id)}/answer`),
  snooze: (id: string) => call<{ retry_call_id: string; retry_at: string }>('POST', `/calls/${encodeURIComponent(id)}/snooze`, undefined, { retry_call_id: 'demo', retry_at: '' }),
  latestCall: () => call<CallSummary>('GET', '/calls/latest', undefined, demoCall),

  createBlessing: (recipient_name: string, occasion?: string) =>
    call<BlessingCreated>('POST', '/blessings', { recipient_name, occasion }, {
      slug: 'demo',
      text: `${recipient_name}, aapka har din sukoon se bhara rahe. Sehat bani rahe, aur parivar ka saath hamesha mile.`,
      audio_url: '',
      audio_seconds: 20,
      share_url: (typeof window !== 'undefined' ? window.location.origin : '') + '/b/demo',
    }),
  publicBlessing: (slug: string) => call<PublicBlessing>('GET', `/public/blessings/${encodeURIComponent(slug)}`, undefined, demoBlessing),

  gift: (g: GiftInput) => call<{ gift_id: string; intro_text: string }>('POST', '/gifts', g, {
    gift_id: 'demo',
    intro_text: `Namaste ${g.recipient_name} ji. Aapke ${g.giver_relation_word ?? 'bete'} ${g.giver_name} ne mujhe aapke liye bheja hai.`,
  }),
}
