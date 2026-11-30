'use client'
// Vyasa introduces himself, one line at a time. He leads with listening;
// the daily call is only mentioned later, once he knows the person a little.
// Layout: art and his words scroll; the action stays pinned in the first fold.
// Flow (Varun, 30 Nov): the tanpura starts on arrival (if the browser allows sound yet); the one
// button is "Suniye: Vyasa Ji ki awaaz". Its tap starts the music if needed and his first line,
// inside the tap so phones allow the sound. Then it becomes "Aage suniye", which fills up after
// each line and moves on by itself; a tap moves on at once.
import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { useT } from '@/lib/i18n'
import { startMusic } from '@/lib/music'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { VyasaJi } from '@/components/VyasaJi'
import { TopBar } from '@/components/ui'
import { VoiceHelp } from '@/components/VoiceHelp'

// A calm beat after he finishes; if his voice could not play (blocked audio), at least enough
// time to read the line.
const PAUSE_MS = 2500
const holdAfter = (line: string, spokeMs: number) => Math.max(PAUSE_MS, line.length * 60 - spokeMs)

export default function Intro() {
  const { t, lang } = useT()
  const lines = t('introLines')
  const [n, setN] = useState(0)
  const [begun, setBegun] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  // After each line the "Aage suniye" button fills up and moves on by itself (Varun, 30 Nov);
  // a tap moves on at once. `hold` is how long the fill takes, null while he is still speaking.
  const [hold, setHold] = useState<number | null>(null)
  const started = useRef(0)
  const end = useRef<HTMLDivElement>(null)
  const done = n >= lines.length - 1

  useEffect(() => {
    prefetchLines([...lines], lang)
  }, [lines, lang])
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [n, begun])
  // The fill ran out: next line. The last line waits for "Ji, zaroor", the person's own choice.
  useEffect(() => {
    if (hold === null || done) return
    const id = setTimeout(() => next(), hold)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hold, done])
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

  // Say line i; when he finishes, the button starts filling.
  function say(i: number) {
    setHold(null)
    setSpeaking(true)
    started.current = Date.now()
    speakLine(lines[i], lang, () => {
      setSpeaking(false)
      setHold(holdAfter(lines[i], Date.now() - started.current))
    })
  }
  function begin() {
    startMusic() // in the tap, so the browser allows it if it did not on arrival
    setBegun(true)
    say(0)
  }
  function next() {
    const i = n + 1
    setN(i)
    say(i)
  }
  function again() {
    say(n)
  }

  return (
    <main className="vj-screen vj-fit">
      <TopBar wordmark />
      <div className="vj-scroll">
        <div className="vj-fit-art" style={{ ['--vj-art-vh' as string]: '34dvh', ['--vj-art-ratio' as string]: '.88' }}>
          <VyasaJi view="full" state={!begun ? 'resting' : speaking ? 'speaking' : 'listening'} />
        </div>
        <div className="vj-caption" style={{ display: 'flex', gap: 12, justifyContent: 'center', alignItems: 'center', minHeight: 32 }}>
          {begun && speaking && (
            <>
              <Bars />
              <span>{t('vyasSpeaking')}</span>
            </>
          )}
        </div>
        {/* Only if sound is still blocked after their tap (rare), or inside WhatsApp's browser. */}
        {begun && <VoiceHelp onListen={again} />}
        <div className="vj-stack" aria-live="polite">
          {(begun ? lines.slice(0, n + 1) : []).map((l, i) =>
            i === n ? (
              <button key={i} className="vj-fade-in vj-replay" onClick={again} aria-label={`${t('hearAgain')}: ${l}`}>
                <span>{l}</span>
                <SpeakerIcon />
              </button>
            ) : (
              <p key={i} style={{ fontSize: 'var(--vj-font-size-body)', color: 'var(--vj-text-secondary)', lineHeight: 1.45 }}>{l}</p>
            ),
          )}
          <div ref={end} />
        </div>
      </div>
      <div className="vj-actions">
        {!begun ? (
          <button className="vj-btn" onClick={begin}>{t('tapToListen')}</button>
        ) : done ? (
          <Link href="/signup" className="vj-btn">{t('yesSure')}</Link>
        ) : (
          <button className="vj-btn vj-btn--secondary vj-autofill" onClick={next}>
            {hold !== null && <span key={n} aria-hidden="true" className="vj-autofill__bar" style={{ animationDuration: `${hold}ms` }} />}
            <span style={{ position: 'relative' }}>{t('listenMore')}</span>
          </button>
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

function SpeakerIcon() {
  return (
    <svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true" style={{ flexShrink: 0, marginTop: 4 }}>
      <path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
      <path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}
