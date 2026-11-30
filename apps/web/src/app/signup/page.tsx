'use client'
// Sign in with WhatsApp, no OTP.
// Main path: type your number, Vyasa Ji sends you a WhatsApp message; tap its link
// (opens /judiye/[token]) or reply "Haan", and we poll until the backend has seen it.
// Secondary: send "Namaste Vyasa Ji CODE" yourself (wa.me link). Demo when WhatsApp is not linked.
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useRef, useState } from 'react'
import { ApiError, api, isDemo, setToken } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { AuthStart } from '@/lib/types'
import { Check, StatusChips, TopBar } from '@/components/ui'

type Step = 'start' | 'sent' | 'waiting' | 'done'

function Signup() {
  const { t } = useT()
  const params = useSearchParams()
  const router = useRouter()
  const ref = params.get('ref') ?? undefined
  const nextPath = params.get('next')
  const [step, setStep] = useState<Step>('start')
  const [number, setNumber] = useState('')
  const [sentTo, setSentTo] = useState('')
  const [auth, setAuth] = useState<AuthStart | null>(null)
  const [phone, setPhone] = useState('')
  const [vyasNumber, setVyasNumber] = useState<string | null>(null)
  const [needsOnboarding, setNeedsOnboarding] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)

  // WhatsApp not linked (no keys, e.g. judges running it locally): offer a demo sign-in.
  const [waLinked, setWaLinked] = useState(true)
  useEffect(() => {
    api.status().then((s) => setWaLinked(s.whatsapp)).catch(() => setWaLinked(false))
    return () => { if (timer.current) clearInterval(timer.current) }
  }, [])

  function poll(code: string, secret: string) {
    if (timer.current) clearInterval(timer.current)
    timer.current = setInterval(async () => {
      const p = await api.authPoll(code, secret).catch(() => null)
      if (!p) return
      if (p.status === 'verified' && p.token) finish(p.token, p.phone_masked ?? '', p.vyas_ji_number ?? null, p.needs_onboarding ?? true)
      if (p.status === 'expired') {
        if (timer.current) clearInterval(timer.current)
        setStep('start')
        setError(t('linkExpired'))
      }
    }, 2000)
  }

  /** Main path: Vyasa Ji messages the typed number. */
  async function sendToNumber() {
    const digits = number.replace(/\D/g, '').replace(/^91(?=\d{10}$)/, '')
    if (digits.length !== 10) return setError(t('phoneInvalid'))
    setError('')
    setBusy(true)
    try {
      const r = await api.authPhone(`+91${digits}`, ref)
      if (r.status === 'verified' && r.token) {
        // New number: straight into onboarding, no message to tap first.
        setToken(r.token)
        router.push(nextPath ?? (r.needs_onboarding === false ? '/home' : '/onboarding'))
        return
      }
      // Existing account: confirm on WhatsApp first.
      setSentTo(r.phone_masked)
      setStep('sent')
      if (r.code && r.poll_secret) poll(r.code, r.poll_secret)
    } catch (e) {
      const code = e instanceof ApiError ? e.message : ''
      if (code === 'invalid_phone') setError(t('phoneInvalid'))
      else if (code === 'not_on_whatsapp') setError(t('phoneNotOnWa'))
      else if (code === 'too_soon' && step === 'sent') setError(t('phoneTooSoon')) // keep polling the earlier one
      else if (code === 'too_soon' || code === 'rate_limited') setError(t('phoneTooSoon'))
      else if (code === 'whatsapp_unavailable' || (e instanceof ApiError && e.status === 503)) await startWaMe()
      else setError(t('tryLater'))
    } finally {
      setBusy(false)
    }
  }

  /** Secondary path: the person sends "Namaste Vyasa Ji CODE" from their own WhatsApp. */
  async function startWaMe() {
    setError('')
    try {
      const a = await api.authStart(ref)
      setAuth(a)
      setStep('waiting')
      window.open(a.wa_link, '_blank', 'noopener')
      poll(a.code, a.poll_secret)
    } catch {
      setError(t('tryLater'))
    }
  }

  async function demoLogin() {
    if (timer.current) clearInterval(timer.current)
    try {
      const d = await api.authDemo()
      if (!d.token) throw new Error('no token')
      finish(d.token, d.phone_masked ?? 'Demo', d.vyas_ji_number ?? null, d.needs_onboarding ?? true)
    } catch {
      setError('Demo abhi chal nahi paaya.')
    }
  }

  function finish(token: string, masked: string, num: string | null, needs: boolean) {
    if (timer.current) clearInterval(timer.current)
    setToken(token)
    setPhone(masked)
    setVyasNumber(num)
    setNeedsOnboarding(needs)
    setStep('done')
  }

  const after = nextPath ?? (needsOnboarding ? '/onboarding' : '/home')

  return (
    <main className="vj-screen vj-fit">
      <TopBar back="/intro" />
      <div className="vj-scroll">
        {step === 'start' && (
          <form id="phone-form" className="vj-stack vj-fade-in" style={{ marginTop: 8 }} onSubmit={(e) => { e.preventDefault(); sendToNumber() }}>
            <h1 className="vj-h1" style={{ marginTop: 8 }}>{t('signupTitle')}</h1>
            <p className="vj-secondary">{t('signupBody')}</p>
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 64, borderRadius: 'var(--vj-radius-md)', border: 'var(--vj-border-thick) solid var(--vj-border-strong)', padding: '0 16px', background: 'var(--vj-bg-raised)' }}>
              <span style={{ fontSize: 22, fontWeight: 800 }}>+91</span>
              <span style={{ width: 1, alignSelf: 'stretch', margin: '14px 0', background: 'var(--vj-border-subtle)' }} />
              <input
                value={number}
                onChange={(e) => setNumber(e.target.value)}
                inputMode="numeric"
                autoComplete="tel-national"
                placeholder="98390 12345"
                aria-label={t('signupTitle')}
                style={{ flex: 1, minWidth: 0, border: 0, outline: 0, background: 'transparent', fontFamily: 'var(--vj-font-family-ui)', fontSize: 24, fontWeight: 800, letterSpacing: '.04em', color: 'var(--vj-text-primary)' }}
              />
            </label>
            <div className="vj-panel vj-panel--sunken" style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 16 }}>
              <Check />
              <span style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700, lineHeight: 1.45 }}>{t('signupNever')}</span>
            </div>
          </form>
        )}

        {step === 'sent' && (
          <div className="vj-stack vj-fade-in" style={{ marginTop: 8 }}>
            <h1 className="vj-h1">{t('sentTitle')}</h1>
            <p className="vj-body-lg">{t('sentBody')}</p>
            <p className="vj-secondary">{sentTo}</p>
            {error && <p role="alert" style={{ fontWeight: 800 }}>{error}</p>}
          </div>
        )}

        {step === 'waiting' && auth && (
          <div className="vj-stack vj-fade-in" style={{ marginTop: 8 }}>
            <h1 className="vj-h1">{t('signupWaiting')}</h1>
            <p className="vj-secondary">{t('signupWaitingBody')}</p>
            <div className="vj-panel vj-panel--raised" style={{ alignSelf: 'flex-end', padding: '12px 16px', fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 800 }}>
              {/* Show exactly what the backend's WhatsApp link pre-fills (it parses that text). */}
              {new URL(auth.wa_link).searchParams.get('text') ?? auth.code}
            </div>
          </div>
        )}

        {step === 'done' && (
          <div className="vj-stack vj-fade-in" style={{ marginTop: 8 }}>
            <span style={{ width: 64, height: 64, borderRadius: '50%', background: 'var(--vj-positive)', color: 'var(--vj-bg-raised)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}><Check /></span>
            <h1 className="vj-h1">{t('joined')}. {phone}</h1>
            <div className="vj-panel vj-panel--sunken vj-stack">
              <p>{t('saveNumber')}</p>
              {vyasNumber && <p className="vj-key">{vyasNumber}</p>}
            </div>
          </div>
        )}
      </div>

      <div className="vj-actions">
        <StatusChips />
        {step === 'start' && (
          <>
            {error && <p role="alert" className="vj-center" style={{ fontWeight: 800, color: 'var(--vj-accent)' }}>{error}</p>}
            <button className="vj-btn" type="submit" form="phone-form" disabled={busy}>{busy ? '…' : t('sendMeMessage')}</button>
            {waLinked
              ? <button className="vj-btn vj-btn--quiet" onClick={startWaMe}>{t('orSendNamaste')}</button>
              : <button className="vj-btn vj-btn--quiet" onClick={demoLogin}>{t('demoWithoutWa')}</button>}
          </>
        )}
        {step === 'sent' && (
          <>
            <button className="vj-btn vj-btn--secondary" onClick={sendToNumber} disabled={busy}>{t('sendAgain')}</button>
            <button className="vj-btn vj-btn--quiet" onClick={() => { if (timer.current) clearInterval(timer.current); setError(''); setStep('start') }}>{t('changeNumber')}</button>
          </>
        )}
        {step === 'waiting' && auth && (
          <>
            <a href={auth.wa_link} target="_blank" rel="noopener" className="vj-btn vj-btn--secondary">{t('openWhatsAppAgain')}</a>
            {(!waLinked || isDemo()) && <button className="vj-btn vj-btn--quiet" onClick={demoLogin}>{t('demoSent')}</button>}
          </>
        )}
        {step === 'done' && <Link href={after} className="vj-btn">{t('next')}</Link>}
      </div>
    </main>
  )
}

export default function Page() {
  return (
    <Suspense>
      <Signup />
    </Suspense>
  )
}
