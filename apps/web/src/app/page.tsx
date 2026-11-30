'use client'
// Splash: the sun rises over the horizon, the wordmark fades in, then we move on
// (to Home if this phone is already signed in, else to Vyas ji's introduction).
import { useRouter } from 'next/navigation'
import { useCallback, useEffect } from 'react'
import { getToken } from '@/lib/api'
import { useT } from '@/lib/i18n'
import { Art } from '@/components/ui'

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
      <Art id="B04" alt="" style={{ position: 'absolute', left: -24, top: 72, width: 240, opacity: 0.9 }} />
      <div className="vj-grow" />
      <div style={{ width: 240, height: 150, overflow: 'hidden', position: 'relative' }}>
        <span
          style={{
            position: 'absolute', left: 25, top: 0, width: 190, height: 190, borderRadius: '50%',
            background: 'var(--vj-sun)', animation: 'vj-rise 2.4s var(--vj-motion-easing-calm) both',
          }}
        />
      </div>
      <div style={{ width: 280, height: 2, background: 'var(--vj-text-primary)' }} />
      <h1 className="vj-fade-in" style={{ marginTop: 32, fontFamily: 'var(--vj-font-family-display)', fontWeight: 400, fontSize: 'var(--vj-font-size-hero)', lineHeight: 1, animationDelay: '.9s' }}>
        {t('wordmark')}
      </h1>
      <p className="vj-fade-in vj-secondary" style={{ marginTop: 16, fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 700, animationDelay: '1.3s' }}>
        {t('splashLine')}
      </p>
      <div className="vj-grow" />
      <p className="vj-caption vj-fade-in" style={{ animationDelay: '2s' }}>{t('tapAnywhere')}</p>
    </button>
  )
}
