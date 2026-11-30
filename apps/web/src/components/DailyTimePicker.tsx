'use client'
// "Roz subah kis samay baat karein?" (Varun, 30 Nov): asked after the first call, not in onboarding,
// once the person knows what the call feels like. Same layout as onboarding: Vyasa asks aloud, one
// big mic, two rows of times. Choosing saves the time (which also sends the WhatsApp welcome).
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import { browserCanListen, canRecord, listenOnce, type Capture } from '@/lib/listen'
import { speakLine, stopVoice } from '@/lib/voice'
import { Art, MicIcon } from './ui'

const TIMES = ['05:30', '06:00', '06:30', '07:00', '07:30', '08:00']
const show = (v: string) => v.replace(/^0/, '')

export function DailyTimePicker({ onDone, afterCall = true }: { onDone: () => void; afterCall?: boolean }) {
  const { t, lang } = useT()
  const [chosen, setChosen] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(false)
  const [mic, setMic] = useState<'idle' | 'listening' | 'missed'>('idle')
  const [level, setLevel] = useState(0)
  const cap = useRef<Capture | null>(null)
  const canListen = useSyncExternalStore(() => () => {}, () => browserCanListen() || canRecord(), () => false)
  const question = t('timeQ')

  useEffect(() => {
    speakLine(afterCall ? `${t('timeAfterCall')} ${question}` : question, lang)
    return () => {
      stopVoice()
      cap.current?.cancel()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function choose(v: string) {
    cap.current?.cancel()
    setMic('idle')
    setSaving(true)
    setError(false)
    try {
      await api.settings({ call_time: v })
      setChosen(v)
      speakLine(t('timeSet').replace('{t}', show(v)), lang)
    } catch {
      setError(true)
    } finally {
      setSaving(false)
    }
  }

  async function tapMic() {
    stopVoice()
    if (mic === 'listening') {
      cap.current?.stop()
      return
    }
    setMic('listening')
    cap.current = await listenOnce(lang, {
      onLevel: setLevel,
      onText: (text) => {
        const m = text.toLowerCase().match(/(\d{1,2})[:.\s]?(\d{2})?/)
        if (!m) return setMic('missed')
        choose(`${m[1].padStart(2, '0')}:${m[2] ?? '00'}`)
      },
      onMiss: () => setMic('missed'),
    })
  }

  if (chosen) {
    return (
      <main className="vj-screen vj-fit" style={{ alignItems: 'center', textAlign: 'center' }}>
        <div className="vj-grow" />
        <Art id="A02" alt="" style={{ width: 120, height: 120, borderRadius: '50%', objectFit: 'cover' }} />
        <h1 className="vj-title vj-fade-in" style={{ marginTop: 20 }}>{t('timeSet').replace('{t}', show(chosen))}</h1>
        <p className="vj-secondary" style={{ marginTop: 8, fontWeight: 700 }}>{t('timeSent')}</p>
        <div className="vj-grow" />
        <div className="vj-actions" style={{ width: '100%' }}>
          <button className="vj-btn" onClick={onDone}>{t('timeOk')}</button>
        </div>
      </main>
    )
  }

  const micLabel = mic === 'listening' ? t('listening') : mic === 'missed' ? t('didntCatch') : t('pressAndSpeak')
  return (
    <main className="vj-screen vj-fit" style={{ alignItems: 'center', textAlign: 'center' }}>
      <div className="vj-scroll" style={{ alignItems: 'center', width: '100%' }}>
        <Art id="A02" alt="" style={{ width: 112, height: 112, borderRadius: '50%', objectFit: 'cover', marginTop: 8 }} />
        {afterCall && <h1 className="vj-title" style={{ marginTop: 16 }}>{t('timeAfterCall')}</h1>}
        <p className="vj-bubble-vyas vj-bubble-vyas--now" style={{ alignSelf: 'center', marginTop: 12 }}>{question}</p>
      </div>
      <div className="vj-actions" style={{ alignItems: 'center', width: '100%' }}>
        {canListen && (
          <div className="vj-mic-center">
            <div className="vj-mic-big" style={{ width: 96, height: 96 }}>
              <span aria-hidden="true" className={mic === 'listening' ? 'vj-mic-halo vj-mic-halo--live' : 'vj-mic-halo'}
                style={mic === 'listening' ? { transform: `scale(${1 + level * 0.35})` } : undefined} />
              <button onClick={tapMic} disabled={saving} aria-label={mic === 'listening' ? t('doneSpeaking') : t('pressAndSpeak')}>
                {mic === 'listening' ? t('doneSpeaking') : <MicIcon size={38} />}
              </button>
            </div>
            <span className="vj-mic-label">{micLabel}</span>
          </div>
        )}
        <div className="vj-answer-area">
          <span className="vj-caption">{t('orChoose')}</span>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8, width: '100%' }}>
            {TIMES.map((v) => (
              <button key={v} className="vj-chip" disabled={saving} onClick={() => choose(v)}>{show(v)}</button>
            ))}
          </div>
        </div>
        {error && <p role="alert" style={{ fontWeight: 800, color: 'var(--vj-accent)' }}>{t('timeFailed')}</p>}
        <button className="vj-link-btn" onClick={() => { stopVoice(); onDone() }}>{t('notNow')}</button>
      </div>
    </main>
  )
}
