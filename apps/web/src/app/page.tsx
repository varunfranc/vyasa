'use client'
// Splash: Vyasa Ji's scene (the same one as Home and the film) rises into view, the wordmark fades
// in, then we move on (to Home if this phone is already signed in, else to his introduction).
// Tapping anywhere also moves on; there is no "tap anywhere" text (Varun, 30 Nov).
import { useRouter } from 'next/navigation'
import { useCallback, useEffect } from 'react'
import { getToken } from '@/lib/api'
import { useT } from '@/lib/i18n'
import { VyasaJi } from '@/components/VyasaJi'


export default function Splash() {
  const router = useRouter()
  const { t } = useT()
  const go = useCallback(() => router.replace(getToken() ? '/home' : '/intro'), [router])
  useEffect(() => {
    const id = setTimeout(go, 3200)
    return () => clearTimeout(id)
  }, [go])

  return (
    <button
      onClick={go}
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
