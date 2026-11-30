'use client'
// Vyas introduces himself, one line at a time. He leads with listening;
// the daily call is only mentioned later, once he knows the person a little.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useT } from '@/lib/i18n'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { Art, TopBar } from '@/components/ui'

export default function Intro() {
  const { t, lang } = useT()
  const lines = t('introLines')
  const [n, setN] = useState(0)
  const done = n >= lines.length - 1

  // Vyas says each line as it appears (the tap that brought us here, or "Aage suniye", unlocks audio).
  useEffect(() => {
    prefetchLines([...lines], lang)
  }, [lines, lang])
  useEffect(() => {
    speakLine(lines[n], lang)
  }, [n, lang, lines])
  useEffect(() => stopVoice, [])

  return (
    <main className="vj-screen">
      <TopBar wordmark right={<Link href="/signup" className="vj-btn vj-btn--quiet" style={{ width: 'auto', minHeight: 56, fontSize: 'var(--vj-font-size-label)', padding: '0 8px' }}>{t('skip')}</Link>} />
      <div className="vj-grow" />
      <div style={{ position: 'relative', width: 'min(62%, 250px)', margin: '0 auto' }}>
        <Art id="A04" alt="Vyas ji" className="vj-halo" style={{ width: '100%', height: 'auto', borderRadius: 0, animationName: 'vj-breathe' }} />
      </div>
      <div className="vj-center vj-caption" style={{ display: 'flex', gap: 8, justifyContent: 'center', alignItems: 'center', minHeight: 28 }}>
        {!done && <Bars />}
        {done ? t('waitingForYou') : t('vyasSpeaking')}
      </div>
      <button className="vj-btn vj-btn--quiet" style={{ alignSelf: 'center', width: 'auto', fontSize: 'var(--vj-font-size-label)' }} onClick={() => speakLine(lines[n], lang)}>
        {t('hearAgain')}
      </button>
      <div className="vj-grow" style={{ minHeight: 24 }} />
      <div className="vj-stack" aria-live="polite">
        {lines.slice(0, n + 1).map((l, i) => i < n - 1 ? null : (
          <p
            key={i}
            className={i === n ? 'vj-fade-in' : undefined}
            style={i === n
              ? { fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 800, lineHeight: 1.45 }
              : { fontSize: 'var(--vj-font-size-body)', color: 'var(--vj-text-secondary)', lineHeight: 1.45 }}
          >
            {l}
          </p>
        ))}
      </div>
      <div style={{ height: 16 }} />
      {done ? (
        <Link href="/signup" className="vj-btn">{t('yesSure')}</Link>
      ) : (
        <button className="vj-btn vj-btn--secondary" onClick={() => setN(n + 1)}>{t('listenMore')}</button>
      )}
    </main>
  )
}

function Bars() {
  return (
    <span style={{ display: 'inline-flex', gap: 3, alignItems: 'center', height: 20 }} aria-hidden="true">
      {[8, 16, 20, 12, 18].map((h, i) => (
        <span key={i} style={{ width: 4, height: h, borderRadius: 2, background: 'var(--vj-text-primary)', animation: `vj-talk .9s ease-in-out ${i / 10}s infinite` }} />
      ))}
    </span>
  )
}
