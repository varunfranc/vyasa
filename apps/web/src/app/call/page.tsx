'use client'
// The morning call. Live: LiveKit room with Vyas ji's voice agent.
// Demo (no voice keys or backend offline): the scripted call from lib/mock,
// read aloud with the phone's own Hindi voice so it can still be heard.
import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import { useT, type Key } from '@/lib/i18n'
import { demoScript } from '@/lib/mock'
import type { CallJoin, Stage } from '@/lib/types'
import { useLiveCall } from '@/lib/useLiveCall'
import { Art } from '@/components/ui'

const STAGES: Stage[] = ['saans', 'vichaar', 'baatcheet', 'aaj', 'shaam']

function speak(text: string, lang: string) {
  try {
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
    u.rate = 0.85
    const v = speechSynthesis.getVoices().find((x) => x.lang === u.lang)
    if (v) u.voice = v
    speechSynthesis.cancel()
    speechSynthesis.speak(u)
  } catch {
    /* no speech engine: captions still show */
  }
}

function Call() {
  const { t, lang } = useT()
  const router = useRouter()
  const params = useSearchParams()
  const id = params.get('id')
  const [join, setJoin] = useState<CallJoin | null>(null)
  const [mode, setMode] = useState<'loading' | 'live' | 'demo'>('loading')
  const [demoIdx, setDemoIdx] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  const live = useLiveCall(join)
  const started = useRef(false)

  useEffect(() => {
    if (started.current) return
    started.current = true
    ;(async () => {
      const status = await api.status()
      // A live call needs the room plus a brain and a voice; otherwise play the scripted demo.
      if (!status.livekit || !status.llm || !status.tts) return setMode('demo')
      try {
        setJoin(id ? await api.answerCall(id) : await api.startCall())
        setMode('live')
      } catch {
        setMode('demo')
      }
    })()
  }, [id])

  useEffect(() => {
    const iv = setInterval(() => setElapsed((e) => e + 1), 1000)
    return () => clearInterval(iv)
  }, [])

  // Demo: speak each line, move on by itself, end after the closing line.
  useEffect(() => {
    if (mode !== 'demo') return
    const line = demoScript[demoIdx]
    speak(line.vyas, lang)
    const next = setTimeout(() => {
      if (demoIdx < demoScript.length - 1) setDemoIdx(demoIdx + 1)
      else end()
    }, Math.max(6000, line.vyas.length * 90))
    return () => clearTimeout(next)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, demoIdx])

  useEffect(() => {
    if (live.state === 'ended' && mode === 'live') router.replace('/call/done')
  }, [live.state, mode, router])

  async function end() {
    try { speechSynthesis.cancel() } catch { /* ignore */ }
    if (mode === 'live') await live.hangUp()
    router.replace('/call/done')
  }

  const d = demoScript[demoIdx]
  const stage: Stage = mode === 'live' ? live.stage : d.stage
  const vyasLine = mode === 'live' ? live.vyas : d.vyas
  const youLine = mode === 'live' ? live.you : d.user
  const chips = mode === 'demo' ? d.chips ?? [] : []
  const idx = Math.max(0, STAGES.indexOf(stage === 'closing' ? 'shaam' : stage))
  const mm = Math.floor(elapsed / 60)
  const ss = String(elapsed % 60).padStart(2, '0')
  const art = stage === 'saans' ? 'A06' : live.speaking || mode === 'demo' ? 'A04' : 'A03'

  return (
    <main className="vj-screen" style={{ alignItems: 'center' }}>
      <p className="vj-label" style={{ marginTop: 8 }}>{t('morningTalk')}</p>
      <p style={{ fontFamily: 'var(--vj-font-family-display)', fontSize: 'var(--vj-font-size-title)', lineHeight: 1.1 }} aria-label="time">{mm}:{ss}</p>
      <div style={{ display: 'flex', gap: 8 }} role="img" aria-label={t(`stage_${stage}` as Key) as string}>
        {STAGES.map((s, i) => (
          <span key={s} style={{ width: i === idx ? 28 : 10, height: 10, borderRadius: 999, background: i <= idx ? 'var(--vj-text-primary)' : 'var(--vj-bg-sunken)', transition: 'all .4s' }} />
        ))}
      </div>

      <div style={{ position: 'relative', width: 'min(50%, 200px)', margin: '4px 0' }}>
        <span className="vj-halo" aria-hidden="true" style={{ position: 'absolute', inset: '4% 10%', width: 'auto', height: 'auto', background: 'var(--vj-halo)', opacity: 0.55 }} />
        <Art id={art} alt="Vyas ji" style={{ position: 'relative' }} />
      </div>

      <section className="vj-panel vj-panel--raised" style={{ width: '100%' }} aria-live="polite">
        <p className="vj-label">{mode === 'loading' ? t('connecting') : (t(`stage_${stage}` as Key) as string)}</p>
        <p
          key={vyasLine}
          className="vj-fade-in"
          style={stage === 'vichaar'
            ? { fontFamily: 'var(--vj-font-family-display)', fontSize: 'var(--vj-font-size-thought)', lineHeight: 1.45 }
            : { fontSize: 'var(--vj-font-size-body-lg)', fontWeight: 800, lineHeight: 1.45 }}
        >
          {vyasLine || '…'}
        </p>
      </section>
      {youLine && <p className="vj-secondary" style={{ width: '100%', fontSize: 'var(--vj-font-size-label)' }}>{t('you')}: &ldquo;{youLine}&rdquo;</p>}
      {chips.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, width: '100%' }}>
          {chips.map((c) => <span key={c} className="vj-confirm" style={{ fontSize: 'var(--vj-font-size-label)' }}>✓ {c}</span>)}
        </div>
      )}

      <div className="vj-grow" />
      {mode === 'demo' && (
        <div className="vj-row-between" style={{ width: '100%' }}>
          <span className="vj-caption">{t('demoCall')}</span>
          {demoIdx < demoScript.length - 1 && (
            <button className="vj-btn vj-btn--quiet" style={{ minHeight: 44, fontSize: 'var(--vj-font-size-label)', width: 'auto', padding: 0, flexShrink: 0 }} onClick={() => setDemoIdx(demoIdx + 1)}>{t('nextPart')} ›</button>
          )}
        </div>
      )}
      <p className="vj-caption">{t('keepTalking')}</p>
      <button className="vj-btn vj-btn--secondary" onClick={end}>{t('endCall')}</button>
    </main>
  )
}

export default function Page() {
  return (
    <Suspense>
      <Call />
    </Suspense>
  )
}
