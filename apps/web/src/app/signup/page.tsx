'use client'
// Signup with WhatsApp, no OTP: we get a one-time code, the person sends
// "Namaste Vyas ji CODE" from WhatsApp, and we poll until the backend has seen it.
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useRef, useState } from 'react'
import { api, isDemo, setToken } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { AuthStart } from '@/lib/types'
import { Art, Check, StatusChips, TopBar } from '@/components/ui'

type Step = 'start' | 'waiting' | 'done'

function Signup() {
  const { t } = useT()
  const params = useSearchParams()
  const ref = params.get('ref') ?? undefined
  const nextPath = params.get('next')
  const [step, setStep] = useState<Step>('start')
  const [auth, setAuth] = useState<AuthStart | null>(null)
  const [phone, setPhone] = useState('')
  const [vyasNumber, setVyasNumber] = useState<string | null>(null)
  const [needsOnboarding, setNeedsOnboarding] = useState(true)
  const [error, setError] = useState('')
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)

  // WhatsApp not linked (no keys, e.g. judges): offer a demo sign-in instead.
  const [waLinked, setWaLinked] = useState(true)
  useEffect(() => {
    api.status().then((s) => setWaLinked(s.whatsapp)).catch(() => setWaLinked(false))
    return () => { if (timer.current) clearInterval(timer.current) }
  }, [])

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

  async function start() {
    setError('')
    try {
      const a = await api.authStart(ref)
      setAuth(a)
      setStep('waiting')
      window.open(a.wa_link, '_blank', 'noopener')
      timer.current = setInterval(async () => {
        const p = await api.authPoll(a.code, a.poll_secret).catch(() => null)
        if (!p) return
        if (p.status === 'verified' && p.token) finish(p.token, p.phone_masked ?? '', p.vyas_ji_number ?? null, p.needs_onboarding ?? true)
        if (p.status === 'expired') {
          if (timer.current) clearInterval(timer.current)
          setStep('start')
          setError('Code purana ho gaya. Ek baar phir kijiye.')
        }
      }, 2000)
    } catch {
      setError('Abhi jud nahi paaye. Thodi der mein phir kijiye.')
    }
  }

  function finish(token: string, masked: string, number: string | null, needs: boolean) {
    if (timer.current) clearInterval(timer.current)
    setToken(token)
    setPhone(masked)
    setVyasNumber(number)
    setNeedsOnboarding(needs)
    setStep('done')
  }

  const after = nextPath ?? (needsOnboarding ? '/onboarding' : '/home')

  return (
    <main className="vj-screen">
      <TopBar back="/intro" />
      {step === 'start' && (
        <div className="vj-stack vj-fade-in" style={{ marginTop: 8 }}>
          <Art id="A01" alt="" style={{ width: 'min(46%, 190px)', margin: '0 auto' }} />
          <h1 className="vj-h1" style={{ marginTop: 8 }}>{t('signupTitle')}</h1>
          <p className="vj-secondary">{t('signupBody')}</p>
          <div className="vj-panel vj-panel--sunken" style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 16 }}>
            <Check />
            <span style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700, lineHeight: 1.45 }}>{t('signupNever')}</span>
          </div>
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
          <a href={auth.wa_link} target="_blank" rel="noopener" className="vj-btn vj-btn--secondary">{t('openWhatsAppAgain')}</a>
          {(!waLinked || isDemo()) && (
            <button className="vj-btn vj-btn--quiet" onClick={demoLogin}>{t('demoSent')}</button>
          )}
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
      <div className="vj-grow" />
      <StatusChips />
      {step === 'start' && <button className="vj-btn" onClick={start}>{t('signupCta')}</button>}
      {step === 'start' && !waLinked && <button className="vj-btn vj-btn--quiet" onClick={demoLogin}>{t('demoWithoutWa')}</button>}
      {step === 'done' && <Link href={after} className="vj-btn">{t('next')}</Link>}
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
