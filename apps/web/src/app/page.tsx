'use client'
// Splash: Vyasa Ji's scene (the same one as Home and the film) rises into view, the wordmark fades
// in, then we move on (to Home if this phone is already signed in, else to his introduction).
// It moves on by itself after 2 s; nothing to tap (Varun, 30 Nov). The tanpura is started as
// the splash loads (OnboardingMusic). Phones only allow sound after a tap on the site, so on a first
// visit it is usually silent here and the music begins with the intro's "Suniye" tap instead.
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
    const id = setTimeout(go, 2000)
    return () => clearTimeout(id)
  }, [go])

  return (
    <main
      className="vj-screen"
      style={{ background: 'var(--vj-bg-page)', alignItems: 'center', position: 'relative', overflow: 'hidden' }}
    >
      <div className="vj-grow" />
      <div style={{ width: 'min(64%, 250px)', animation: 'vj-rise-in 1.6s var(--vj-motion-easing-calm) both' }}>
        <VyasaJi view="full" state="resting" />
      </div>
      <h1 className="vj-fade-in" style={{ marginTop: 32, fontFamily: 'var(--vj-font-family-display)', fontWeight: 400, fontSize: 'var(--vj-font-size-hero)', lineHeight: 1, animationDelay: '.5s' }}>
        {t('wordmark')}
      </h1>
      <p className="vj-fade-in vj-secondary" style={{ marginTop: 16, fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 700, animationDelay: '.8s' }}>
        {t('splashLine')}
      </p>
      <div className="vj-grow" />
    </main>
  )
}
