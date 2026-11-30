'use client'
// The morning call. Live: LiveKit room with Vyasa Ji's voice agent.
// Demo (no voice keys or backend offline): the scripted call from lib/mock,
// read aloud with the phone's own Hindi voice so it can still be heard.
import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import { useT, type Key } from '@/lib/i18n'
import { demoScript } from '@/lib/mock'
import type { CallJoin, Stage } from '@/lib/types'
import { useLiveCall } from '@/lib/useLiveCall'
import { speakLine, stopVoice } from '@/lib/voice'
import { VyasaJi, type VjState } from '@/components/VyasaJi'


const STAGES: Stage[] = ['saans', 'vichaar', 'baatcheet', 'aaj', 'shaam']

function Call() {
  const { t, lang } = useT()
  const router = useRouter()
  const params = useSearchParams()
  const id = params.get('id')
  const [join, setJoin] = useState<CallJoin | null>(null)
  const [mode, setMode] = useState<'loading' | 'live' | 'demo'>('loading')
  const [demoIdx, setDemoIdx] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  // Index of the demo line whose speech has finished; he is talking until it matches.
  const [demoSpokenIdx, setDemoSpokenIdx] = useState(-1)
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
    const spoken = demoIdx
    speakLine(line.vyas, lang, () => setDemoSpokenIdx(spoken))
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
    stopVoice()
    if (mode === 'live') await live.hangUp()
    router.replace('/call/done')
  }

  const d = demoScript[demoIdx]
  const stage: Stage | null = mode === 'live' ? live.stage : mode === 'demo' ? d.stage : null
  // Who is talking, shown on the portrait and in one short line (no transcript).
  const demoTalking = mode === 'demo' && demoSpokenIdx !== demoIdx
  const vyasaTalking = mode === 'live' ? live.speaking : demoTalking
  const youTalking = mode === 'live' && live.youSpeaking
  const level = mode === 'live' ? live.level : demoTalking ? 0.5 + 0.5 * Math.abs(Math.sin(elapsed * 3)) : 0
  const status = mode === 'loading' || (mode === 'live' && live.state === 'connecting')
    ? t('connecting')
    : vyasaTalking ? t('vyasSpeaking')
    : youTalking ? t('youSpeaking')
    : t('yourTurn')
  // No stage yet = still joining: no step filled, label says "Jod rahe hain…".
  const idx = stage ? STAGES.indexOf(stage === 'closing' ? 'shaam' : stage) : -1
  const stageLabel = stage ? (t(`stage_${stage}` as Key) as string) : t('connecting')
  const mm = Math.floor(elapsed / 60)
  const ss = String(elapsed % 60).padStart(2, '0')
  // What Vyasa Ji is doing: eyes closed for the breath, mouth moving while he talks.
  const vjState: VjState = mode === 'loading' || (mode === 'live' && !stage)
    ? 'thinking'
    : stage === 'saans' ? 'resting'
    : vyasaTalking ? 'speaking' : 'listening'

  return (
    <main className="vj-screen vj-fit" style={{ alignItems: 'center' }}>
      <div className="vj-scroll" style={{ alignItems: 'center', width: '100%' }}>
      <p className="vj-label" style={{ marginTop: 8 }}>{t('morningTalk')}</p>
      <p style={{ fontFamily: 'var(--vj-font-family-display)', fontSize: 'var(--vj-font-size-title)', lineHeight: 1.1 }} aria-label="time">{mm}:{ss}</p>
      <div style={{ display: 'flex', gap: 8 }} role="img" aria-label={stageLabel}>
        {STAGES.map((s, i) => (
          <span key={s} style={{ width: i === idx ? 28 : 10, height: 10, borderRadius: 999, background: i <= idx ? 'var(--vj-text-primary)' : 'var(--vj-color-line-400)', transition: 'all .4s' }} />
        ))}
      </div>

      {/* No transcript: the portrait shows who is talking. A ring breathes with his voice. */}
      <div className="vj-fit-art" style={{ position: 'relative', ['--vj-art-vh' as string]: '34dvh', ['--vj-art-ratio' as string]: '1', margin: '16px auto 8px' }}>
        <span
          aria-hidden="true"
          style={{
            position: 'absolute', inset: '-6%', borderRadius: '50%',
            border: '4px solid var(--vj-accent)',
            opacity: vyasaTalking ? 0.35 + level * 0.65 : youTalking ? 0.25 : 0,
            transform: `scale(${1 + (vyasaTalking ? level * 0.06 : 0)})`,
            transition: 'opacity .15s, transform .08s',
          }}
        />
        <VyasaJi view="portrait" state={vjState} level={level} />
      </div>
      <p className="vj-body-lg vj-center" style={{ fontWeight: 800, minHeight: 64 }} aria-live="polite">{status}</p>
      </div>
      <div className="vj-actions" style={{ width: '100%' }}>
      {mode === 'demo' && (
        <div className="vj-row-between" style={{ width: '100%' }}>
          <span className="vj-caption">{t('demoCall')}</span>
          {demoIdx < demoScript.length - 1 && (
            <button className="vj-btn vj-btn--quiet" style={{ minHeight: 44, fontSize: 'var(--vj-font-size-label)', width: 'auto', padding: 0, flexShrink: 0 }} onClick={() => setDemoIdx(demoIdx + 1)}>{t('nextPart')} ›</button>
          )}
        </div>
      )}
      {mode === 'live' && live.needsTap && (
        <button className="vj-btn" onClick={live.unlockAudio}>{t('turnOnSound')}</button>
      )}
      <p className="vj-caption">{t('keepTalking')}</p>
      <button className="vj-btn vj-btn--secondary" onClick={end}>{t('endCall')}</button>
      </div>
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
