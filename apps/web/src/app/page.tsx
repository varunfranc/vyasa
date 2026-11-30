'use client'
// Splash: Vyasa Ji's scene (the same one as Home and the film) rises into view, the wordmark fades
// in, then we move on (to Home if this phone is already signed in, else to his introduction).
// There is no "tap anywhere" text (Varun, 30 Nov). A tap starts the tanpura (browsers allow sound
// only after a tap) and lets the splash finish with the music playing; it then carries on, without
// restarting, into the introduction and onboarding.
import { useRouter } from 'next/navigation'
import { useCallback, useEffect, useRef } from 'react'
import { getToken } from '@/lib/api'
import { startMusic } from '@/lib/music'
import { useT } from '@/lib/i18n'
import { VyasaJi } from '@/components/VyasaJi'


export default function Splash() {
  const router = useRouter()
  const { t } = useT()
  const go = useCallback(() => router.replace(getToken() ? '/home' : '/intro'), [router])
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const shownAt = useRef(0)
  useEffect(() => {
    shownAt.current = Date.now()
    timer.current = setTimeout(go, 3200)
    return () => {
      if (timer.current) clearTimeout(timer.current)
    }
  }, [go])
  // The tap starts the music; the splash still gets its moment (to 3.2 s, and at least 1 s after the tap).
  function tap() {
    startMusic()
    if (timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(go, Math.max(1000, 3200 - (Date.now() - shownAt.current)))
  }

  return (
    <button
      onClick={tap}
      aria-label={t('tapAnywhere')}
      className="vj-screen"
      style={{ border: 0, background: 'var(--vj-bg-page)', cursor: 'pointer', alignItems: 'center', position: 'relative', overflow: 'hidden' }}
    >
      <div className="vj-grow" />
      <div style={{ width: 'min(64%, 250px)', animation: 'vj-rise-in 2.4s var(--vj-motion-easing-calm) both' }}>
        <VyasaJi view="full" state="resting" />
      </div>
      <h1 className="vj-fade-in" style={{ marginTop: 32, fontFamily: 'var(--vj-font-family-display)', fontWeight: 400, fontSize: 'var(--vj-font-size-hero)', lineHeight: 1, animationDelay: '.9s' }}>
        {t('wordmark')}
      </h1>
      <p className="vj-fade-in vj-secondary" style={{ marginTop: 16, fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 700, animationDelay: '1.3s' }}>
        {t('splashLine')}
      </p>
      <div className="vj-grow" />
    </button>
  )
}
