'use client'
// Getting to know you. Vyasa asks one thing at a time, answers what he heard,
// pauses, and only then asks the next thing, the way an elder talks.
// Voice first (browser speech recognition, Hindi) with words shown live as you speak;
// typing or big options as the fallback. Saved with POST /v1/me/onboarding.
import Link from 'next/link'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'
import { browserCanListen, canRecord, listenOnce, probeTranscriber, type Capture } from '@/lib/listen'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { useT } from '@/lib/i18n'
import type { Language, Onboarding } from '@/lib/types'
import { Art, MicIcon } from '@/components/ui'
import { VoiceHelp } from '@/components/VoiceHelp'

type Field = 'name' | 'city' | 'household' | 'morning' | 'on_mind' | 'call_time' | 'wants_panchang'
type L3 = Record<Language, string>
type Opt = { value: string; label: L3; reply: L3 }
type Q = { field: Field; q: L3; opts: Opt[]; free?: (a: string) => L3; placeholder?: L3; grid?: boolean }

const o = (value: string, label: L3, reply: L3): Opt => ({ value, label, reply })
const same = (s: string): L3 => ({ hinglish: s, hindi: s, en: s })
// Speech often ends with a full stop ("Varun."); never let it into the name.
const clean = (s: string) => s.replace(/[\s.,!?।|]+$/u, '').trim()
const withJi = (n: string) => (/\bji$|जी$/i.test(clean(n)) ? clean(n) : `${clean(n)} ji`)

// Vyasa's voice: calm, unhurried, warm without being chatty. He reflects one
// small thing back, then moves on. Never "great!", never exclamation marks.
const QUESTIONS: Q[] = [
  {
    field: 'name',
    q: { hinglish: 'Aapko kis naam se pukaarun?', hindi: 'आपको किस नाम से पुकारूँ?', en: 'What name shall I call you by?' },
    opts: [],
    placeholder: same('Sunita'),
    free: (a) => ({
      hinglish: `${withJi(a)}. Naam mein hi apnapan hai.`,
      hindi: `${withJi(a)}। नाम में ही अपनापन है।`,
      en: `${withJi(a)}. There is warmth in that name.`,
    }),
  },
  {
    field: 'on_mind',
    q: { hinglish: 'Aajkal man mein sabse zyada kya rehta hai?', hindi: 'आजकल मन में सबसे ज़्यादा क्या रहता है?', en: 'What stays on your mind most these days?' },
    opts: [
      o('children', { hinglish: 'Bachchon ki chinta', hindi: 'बच्चों की चिंता', en: 'Worry about children' }, {
        hinglish: 'Bachchon ki chinta pyaar se hi aati hai. Is par hum dheere-dheere baat karenge.',
        hindi: 'बच्चों की चिंता प्यार से ही आती है। इस पर हम धीरे-धीरे बात करेंगे।',
        en: 'Worry for children comes from love. We will talk about it, slowly.',
      }),
      o('health', { hinglish: 'Sehat', hindi: 'सेहत', en: 'Health' }, {
        hinglish: 'Sehat ki baat doctor sahab se, aur man ki baat mujhse. Dono zaroori hain.',
        hindi: 'सेहत की बात डॉक्टर साहब से, और मन की बात मुझसे। दोनों ज़रूरी हैं।',
        en: 'Health with the doctor, and the heart with me. Both matter.',
      }),
      o('lonely', { hinglish: 'Akelapan', hindi: 'अकेलापन', en: 'Loneliness' }, {
        hinglish: 'Akelapan bhaari hota hai. Ab aap akele nahi hain, roz subah main aapse baat karunga.',
        hindi: 'अकेलापन भारी होता है। अब आप अकेले नहीं हैं, रोज़ सुबह मैं आपसे बात करूँगा।',
        en: 'Loneliness is heavy. You are not alone now; I will talk with you every morning.',
      }),
      o('nothing', { hinglish: 'Kuch khaas nahi', hindi: 'कुछ ख़ास नहीं', en: 'Nothing much' }, {
        hinglish: 'Yeh achhi baat hai. Shaant man sabse badi poonji hai.',
        hindi: 'यह अच्छी बात है। शांत मन सबसे बड़ी पूँजी है।',
        en: 'That is good. A calm mind is the greatest wealth.',
      }),
    ],
  },
  {
    field: 'call_time',
    q: {
      hinglish: 'Roz subah thodi baat ho jaaye, to achha lagega. Aapko kis samay fursat hoti hai?',
      hindi: 'रोज़ सुबह थोड़ी बात हो जाए, तो अच्छा लगेगा। आपको किस समय फ़ुर्सत होती है?',
      en: 'It would be good to talk a little every morning. When are you usually free?',
    },
    grid: true,
    opts: ['05:30', '06:00', '06:30', '07:00', '07:30', '08:00'].map((v) => {
      const s = v.replace(/^0/, '')
      return o(v, same(s), {
        hinglish: `Theek hai. Roz subah ${s} baje main aapko phone karunga.`,
        hindi: `ठीक है। रोज़ सुबह ${s} बजे मैं आपको फ़ोन करूँगा।`,
        en: `All right. I will call you at ${s} every morning.`,
      })
    }),
  },
]

type Answer = { value: string; label: string; reply: string }
type Mic = 'idle' | 'listening' | 'missed'

export default function OnboardingPage() {
  const { t, lang } = useT()
  const [answers, setAnswers] = useState<Answer[]>([])
  // False while Vyasa is replying; the next question appears only after his pause.
  const [asking, setAsking] = useState(true)
  const [mic, setMic] = useState<Mic>('idle')
  const [heard, setHeard] = useState('')
  const [typed, setTyped] = useState('')
  const [saved, setSaved] = useState(false)
  const cap = useRef<Capture | null>(null)
  const [level, setLevel] = useState(0)
  const endRef = useRef<HTMLDivElement>(null)
  const step = answers.length
  const finished = step >= QUESTIONS.length
  const q = QUESTIONS[Math.min(step, QUESTIONS.length - 1)]

  // Server says "no speech", the client checks the browser; avoids a hydration mismatch.
  const canListen = useSyncExternalStore(
    () => () => {},
    () => browserCanListen() || canRecord(),
    () => false,
  )

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [answers.length, asking, heard])

  // First question on arrival; the rest are spoken after each reply.
  useEffect(() => {
    prefetchLines(QUESTIONS.map((x) => x.q[lang]), lang)
    probeTranscriber()
    speakLine(QUESTIONS[0].q[lang], lang)
    return () => {
      stopVoice()
      cap.current?.cancel()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Warm each option's reply while the question is on screen, so it plays without a wait.
  useEffect(() => {
    if (!finished) prefetchLines(q.opts.map((x) => x.reply[lang]), lang)
  }, [step, lang, finished, q])

  function answer(value: string, rawLabel: string) {
    const label = clean(rawLabel)
    cap.current?.cancel()
    const opt = q.opts.find((x) => x.value === value)
    const reply = opt ? opt.reply[lang] : q.free ? q.free(label)[lang] : ''
    const next = [...answers, { value, label, reply }]
    setAnswers(next)
    setTyped('')
    setHeard('')
    setMic('idle')
    setAsking(false)
    const nextQ = QUESTIONS[next.length]
    const following = nextQ ? nextQ.q[lang] : t('thanksKnow')
    // His reply, a calm pause, then the next question appears and is spoken.
    speakLine(reply, lang, () => {
      setTimeout(() => {
        setAsking(true)
        speakLine(following, lang)
      }, 900)
    })
    if (next.length === QUESTIONS.length) save(next)
  }

  function matchSpoken(text: string) {
    const lower = text.toLowerCase()
    const hit = q.opts.find((x) => Object.values(x.label).some((l) => lower.includes(l.toLowerCase())))
    if (hit) return answer(hit.value, hit.label[lang])
    if (q.field === 'call_time') {
      const m = lower.match(/(\d{1,2})[:.\s]?(\d{2})?/)
      if (m) return answer(`${m[1].padStart(2, '0')}:${m[2] ?? '00'}`, `${m[1]}:${m[2] ?? '00'}`)
    }
    answer(text, text)
  }

  async function tapMic() {
    stopVoice() // never let Vyasa talk over the person
    if (mic === 'listening') {
      cap.current?.stop() // "Ho gaya": finish now; the answer arrives in onText
      return
    }
    setHeard('')
    setLevel(0)
    setMic('listening')
    cap.current = await listenOnce(lang, {
      onLevel: setLevel,
      onInterim: setHeard,
      onText: (text) => matchSpoken(text),
      onMiss: () => setMic('missed'),
    })
  }

  async function save(all: Answer[]) {
    const get = (f: Field) => all[QUESTIONS.findIndex((x) => x.field === f)]
    // The backend stores these as human text (shown on "Aapke baare mein", read into
    // Vyasa's prompt): a tapped option goes as its Roman Hinglish label, anything
    // spoken or typed goes as the person's own words. Never the option id.
    const words = (f: Field) => {
      const a = get(f)
      if (!a) return undefined
      const opt = QUESTIONS.find((x) => x.field === f)?.opts.find((x) => x.value === a.value)
      return opt ? opt.label.hinglish : a.label
    }
    const body: Onboarding = {
      name: withJi(get('name')?.label ?? ''),
      city: words('city'),
      household: words('household'),
      morning: words('morning'),
      on_mind: words('on_mind'),
      call_time: get('call_time')?.value ?? '06:30',
      wants_panchang: false, // asked later in Settings; faith content only if chosen
      language: lang,
    }
    await api.onboarding(body).catch(() => null)
    setSaved(true)
  }

  const micLabel = mic === 'listening' ? t('listening') : mic === 'missed' ? t('didntCatch') : t('pressAndSpeak')

  return (
    <main className="vj-screen vj-fit" style={{ gap: 12 }}>
      <div className="vj-row-between" style={{ minHeight: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Art id="A02" alt="Vyasa Ji" style={{ width: 48, height: 48, borderRadius: '50%', objectFit: 'cover' }} />
          <span className="vj-wordmark">{t('wordmark')}</span>
        </div>
        <span className="vj-caption">{finished ? '' : `${step + 1} / ${QUESTIONS.length}`}</span>
      </div>
      <div style={{ height: 6, borderRadius: 999, background: 'var(--vj-color-line-200)', overflow: 'hidden', flexShrink: 0 }} aria-hidden="true">
        <div style={{ height: '100%', width: `${(Math.min(step, QUESTIONS.length) / QUESTIONS.length) * 100}%`, background: 'var(--vj-accent)', transition: 'width .4s' }} />
      </div>

      <div className="vj-scroll" aria-live="polite" style={{ paddingTop: 8 }}>
        {answers.map((a, i) => (
          <div key={i} className="vj-stack" style={{ gap: 10 }}>
            <p className="vj-bubble-vyas">{QUESTIONS[i].q[lang]}</p>
            <p className="vj-bubble-user">{a.label}</p>
            <p className="vj-bubble-vyas vj-fade-in">{a.reply}</p>
          </div>
        ))}
        {asking && !finished && <p key={step} className="vj-bubble-vyas vj-bubble-vyas--now vj-fade-in">{q.q[lang]}</p>}
        {asking && finished && <p className="vj-bubble-vyas vj-bubble-vyas--now vj-fade-in">{t('thanksKnow')}</p>}
        {mic === 'listening' && heard && <p className="vj-bubble-user" style={{ opacity: 0.7 }}>{heard}…</p>}
        <div ref={endRef} />
      </div>

      <div className="vj-actions">
        <VoiceHelp onListen={() => speakLine(finished ? t('thanksKnow') : q.q[lang], lang)} />
        {!asking && (
          <p className="vj-caption vj-center" style={{ minHeight: 72, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>{t('vyasaSpeakingWait')}</p>
        )}

        {asking && !finished && (
          <>
            {canListen && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                <div style={{ position: 'relative', width: 72, height: 72, flexShrink: 0 }}>
                  {mic === 'listening' && <span aria-hidden="true" style={{ position: 'absolute', inset: -10, borderRadius: '50%', background: 'var(--vj-accent-tint)', transform: `scale(${1 + level * 0.35})`, transition: 'transform .08s' }} />}
                  <button
                    onClick={tapMic}
                    aria-label={mic === 'listening' ? t('doneSpeaking') : t('pressAndSpeak')}
                    style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: 0, background: 'var(--vj-accent)', color: 'var(--vj-on-accent)', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', fontWeight: 800, fontSize: 'var(--vj-font-size-label)' }}
                  >
                    {mic === 'listening' ? t('doneSpeaking') : <MicIcon />}
                  </button>
                </div>
                <div className="vj-stack-1" style={{ gap: 0 }}>
                  <span style={{ fontSize: 'var(--vj-font-size-body)', fontWeight: 800 }}>{micLabel}</span>
                  <span className="vj-caption">{mic === 'listening' ? t('micHint') : q.opts.length ? t('orChoose') : t('orType')}</span>
                </div>
              </div>
            )}

            {q.opts.length > 0 ? (
              <div style={q.grid ? { display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8 } : { display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {q.opts.map((x) => (
                  <button key={x.value} className="vj-chip" onClick={() => answer(x.value, x.label[lang])}>{x.label[lang]}</button>
                ))}
              </div>
            ) : (
              <form onSubmit={(e) => { e.preventDefault(); if (typed.trim()) answer(typed.trim(), typed.trim()) }} style={{ display: 'flex', gap: 8 }}>
                <input className="vj-input" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={q.placeholder?.[lang]} aria-label={q.q[lang]} />
                <button className="vj-chip" type="submit" style={{ flexShrink: 0 }}>{t('next')}</button>
              </form>
            )}
          </>
        )}

        {asking && finished && (
          <>
            <Link href="/call" className="vj-btn" aria-disabled={!saved}>{t('talkToVyasa')}</Link>
            <Link href="/home" className="vj-btn vj-btn--quiet">{t('startTomorrow')}</Link>
          </>
        )}
      </div>
    </main>
  )
}
