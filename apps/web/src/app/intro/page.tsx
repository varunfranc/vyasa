'use client'
// Vyasa introduces himself, one line at a time. He leads with listening;
// the daily call is only mentioned later, once he knows the person a little.
// Layout: art and his words scroll; the action stays pinned in the first fold.
import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { useT } from '@/lib/i18n'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { VyasaJi } from '@/components/VyasaJi'
import { TopBar } from '@/components/ui'
import { VoiceHelp } from '@/components/VoiceHelp'

export default function Intro() {
  const { t, lang } = useT()
  const lines = t('introLines')
  const [n, setN] = useState(0)
  const [speaking, setSpeaking] = useState(true)
  const end = useRef<HTMLDivElement>(null)
  const done = n >= lines.length - 1

  useEffect(() => {
    prefetchLines([...lines], lang)
  }, [lines, lang])
  // Vyasa says each line as it appears (the tap that brought us here, or "Aage suniye", unlocks audio).
  useEffect(() => {
    speakLine(lines[n], lang, () => setSpeaking(false))
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [n, lang, lines])
  useEffect(() => stopVoice, [])
  // Heard to the end: onboarding then opens with one line instead of repeating the introduction.
  useEffect(() => {
    if (!done) return
    try {
      sessionStorage.setItem('vj.introHeard', '1')
    } catch {
      /* private mode */
    }
  }, [done])

  function next() {
    setSpeaking(true)
    setN(n + 1)
  }
  function again() {
    setSpeaking(true)
    speakLine(lines[n], lang, () => setSpeaking(false))
  }

  return (
    <main className="vj-screen vj-fit">
      <TopBar wordmark right={<Link href="/signup" className="vj-btn vj-btn--quiet" style={{ width: 'auto', minHeight: 56, fontSize: 'var(--vj-font-size-label)', padding: '0 8px' }}>{t('skip')}</Link>} />
      <div className="vj-scroll">
        <div className="vj-fit-art" style={{ ['--vj-art-vh' as string]: '34dvh', ['--vj-art-ratio' as string]: '.88' }}>
          <VyasaJi view="full" state={speaking ? 'speaking' : 'listening'} />
        </div>
        <div className="vj-caption" style={{ display: 'flex', gap: 12, justifyContent: 'center', alignItems: 'center', minHeight: 32 }}>
          {speaking && <Bars />}
          <span>{speaking ? t('vyasSpeaking') : t('waitingForYou')}</span>
          {!speaking && (
            <button className="vj-btn vj-btn--quiet" style={{ width: 'auto', minHeight: 44, padding: 0, fontSize: 'var(--vj-font-size-caption)' }} onClick={again}>
              {t('hearAgain')}
            </button>
          )}
        </div>
        <VoiceHelp onListen={again} />
        <div className="vj-stack" aria-live="polite">
          {lines.slice(0, n + 1).map((l, i) => (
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
          <div ref={end} />
        </div>
      </div>
      <div className="vj-actions">
        {done ? (
          <Link href="/signup" className="vj-btn">{t('yesSure')}</Link>
        ) : (
          <button className="vj-btn vj-btn--secondary" onClick={next}>{t('listenMore')}</button>
        )}
      </div>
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
