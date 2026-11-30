'use client'
// Getting to know you. Vyasa first says who he is and what he does, then asks one thing at a time,
// answers what he heard, pauses, and only then asks the next thing, the way an elder talks.
// Voice first: one big mic in the middle is the main action; options sit below it, and typing
// opens only on request ("Likhkar bataiye"). Saved with POST /v1/me/onboarding.
import Link from 'next/link'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'
import { browserCanListen, canRecord, listenOnce, probeTranscriber, type Capture } from '@/lib/listen'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { useT } from '@/lib/i18n'
import type { Language, Onboarding } from '@/lib/types'
import { Art, MicIcon } from '@/components/ui'
import { VoiceHelp } from '@/components/VoiceHelp'

type Field = 'name' | 'on_mind' | 'comfort' | 'call_time'
type L3 = Record<Language, string>
type Opt = { value: string; label: L3; reply: L3; keys?: string[] }
type Q = { field: Field; q: L3; opts: Opt[]; free?: (a: string) => L3; placeholder?: L3; grid?: boolean; cols?: number }

const o = (value: string, label: L3, reply: L3, keys: string[] = []): Opt => ({ value, label, reply, keys })
const same = (s: string): L3 => ({ hinglish: s, hindi: s, en: s })
// Speech often ends with a full stop ("Varun."); never let it into the name.
const clean = (s: string) => s.replace(/[\s.,!?।|]+$/u, '').trim()
const withJi = (n: string) => (/\bji$|जी$/i.test(clean(n)) ? clean(n) : `${clean(n)} ji`)

// A difficult answer gets one gentle line, never a label for their feeling.
const GENTLE: L3 = {
  hinglish: 'Samajh sakta hoon. Is par dheere-dheere baat karenge.',
  hindi: 'समझ सकता हूँ। इस पर धीरे-धीरे बात करेंगे।',
  en: 'I understand. We will talk about it, slowly.',
}
const COMFORT_REPLY: L3 = {
  hinglish: 'Wah. Kal se is par bhi baat karenge.',
  hindi: 'वाह। कल से इस पर भी बात करेंगे।',
  en: 'Lovely. We will talk about that too, from tomorrow.',
}

const QUESTIONS: Q[] = [
  {
    field: 'name',
    q: { hinglish: 'Main aapko kis naam se bulaaun?', hindi: 'मैं आपको किस नाम से बुलाऊँ?', en: 'What name shall I call you by?' },
    opts: [],
    placeholder: same('Sunita'),
    free: (a) => ({
      hinglish: `${withJi(a)}. Bahut achha laga aapse milkar.`,
      hindi: `${withJi(a)}। बहुत अच्छा लगा आपसे मिलकर।`,
      en: `${withJi(a)}. It is lovely to meet you.`,
    }),
  },
  {
    // A mix of good and hard (Varun, 30 Nov): asking only about worries felt like an intake form.
    field: 'on_mind',
    q: { hinglish: 'Aajkal din kaise beet rahe hain?', hindi: 'आजकल दिन कैसे बीत रहे हैं?', en: 'How have your days been lately?' },
    opts: [
      o('good', { hinglish: 'Achhe beet rahe', hindi: 'अच्छे बीत रहे', en: 'Going well' },
        { hinglish: 'Yeh sunkar man khush ho gaya.', hindi: 'यह सुनकर मन ख़ुश हो गया।', en: 'That makes me happy to hear.' },
        ['achh', 'badhiya', 'mast', 'good', 'well', 'अच्छ']),
      o('family', { hinglish: 'Parivar ke saath', hindi: 'परिवार के साथ', en: 'Time with family' },
        { hinglish: 'Parivar hi asli dhan hai.', hindi: 'परिवार ही असली धन है।', en: 'Family is the real wealth.' },
        ['parivar', 'pote', 'naati', 'family', 'परिवार']),
      o('learning', { hinglish: 'Kuch naya seekhna', hindi: 'कुछ नया सीखना', en: 'Learning new things' },
        { hinglish: 'Seekhne ki koi umar nahi hoti. Bahut achha.', hindi: 'सीखने की कोई उम्र नहीं होती। बहुत अच्छा।', en: 'There is no age for learning. Wonderful.' },
        ['seekh', 'learn', 'सीख']),
      o('faith', { hinglish: 'Pooja-paath', hindi: 'पूजा-पाठ', en: 'Prayer' },
        { hinglish: 'Bhakti se man ko sahara milta hai.', hindi: 'भक्ति से मन को सहारा मिलता है।', en: 'Devotion gives the heart support.' },
        ['pooja', 'puja', 'bhakti', 'prayer', 'पूजा']),
      o('lonely', { hinglish: 'Thoda akelapan', hindi: 'थोड़ा अकेलापन', en: 'A little lonely' }, GENTLE, ['akel', 'lonely', 'अकेल']),
      o('health', { hinglish: 'Sehat ki fikr', hindi: 'सेहत की फ़िक्र', en: 'Health worries' }, GENTLE, ['sehat', 'health', 'सेहत']),
      o('children', { hinglish: 'Bachchon ki chinta', hindi: 'बच्चों की चिंता', en: 'Worry about children' }, GENTLE, ['bachch', 'children', 'बच्च']),
      o('sleep', { hinglish: 'Neend kam aati hai', hindi: 'नींद कम आती है', en: 'Poor sleep' }, GENTLE, ['neend', 'sleep', 'नींद']),
    ],
    free: () => GENTLE,
    grid: true,
  },
  {
    // Something happy for the first calls to start from. Four options at most (Varun, 30 Nov).
    field: 'comfort',
    q: { hinglish: 'Kis cheez se aapko sabse zyada sukoon milta hai?', hindi: 'किस चीज़ से आपको सबसे ज़्यादा सुकून मिलता है?', en: 'What gives you the most peace?' },
    opts: [
      o('music', { hinglish: 'Bhajan, sangeet', hindi: 'भजन, संगीत', en: 'Bhajans, music' }, COMFORT_REPLY, ['bhajan', 'sangeet', 'gaana', 'music', 'भजन', 'संगीत']),
      o('walk', { hinglish: 'Subah ki sair', hindi: 'सुबह की सैर', en: 'A morning walk' }, COMFORT_REPLY, ['sair', 'walk', 'tahal', 'सैर']),
      o('people', { hinglish: 'Apnon se baat', hindi: 'अपनों से बात', en: 'Talking to loved ones' }, COMFORT_REPLY, ['apno', 'baat', 'family', 'अपनों']),
      o('prayer', { hinglish: 'Pooja-paath', hindi: 'पूजा-पाठ', en: 'Prayer' }, COMFORT_REPLY, ['pooja', 'puja', 'prayer', 'पूजा']),
    ],
    free: () => COMFORT_REPLY,
    grid: true,
  },
  {
    field: 'call_time',
    q: { hinglish: 'Roz subah kis samay baat karein?', hindi: 'रोज़ सुबह किस समय बात करें?', en: 'What time shall we talk each morning?' },
    grid: true,
    cols: 3,
    opts: ['05:30', '06:00', '06:30', '07:00', '07:30', '08:00'].map((v) => {
      const s = v.replace(/^0/, '')
      return o(v, same(s), {
        hinglish: `Theek hai. Kal subah ${s} baje phone karunga.`,
        hindi: `ठीक है। कल सुबह ${s} बजे फ़ोन करूँगा।`,
        en: `All right. I will call you tomorrow at ${s}.`,
      })
    }),
  },
]

type Answer = { value: string; label: string; reply: string }
type Mic = 'idle' | 'listening' | 'missed'

const introHeard = () => {
  try {
    return sessionStorage.getItem('vj.introHeard') === '1'
  } catch {
    return false
  }
}

export default function OnboardingPage() {
  const { t, lang } = useT()
  // Vyasa introduces himself first: the full introduction, or one line if the intro screen played.
  const [intro] = useState<string[]>(() => (introHeard() ? [t('onboardIntroShort')] : [...t('onboardIntro')]))
  const [introN, setIntroN] = useState(0)
  const introDone = introN >= intro.length
  const [answers, setAnswers] = useState<Answer[]>([])
  // False while Vyasa is talking; the next question appears only after his pause.
  const [asking, setAsking] = useState(false)
  const [mic, setMic] = useState<Mic>('idle')
  const [heard, setHeard] = useState('')
  const [typed, setTyped] = useState('')
  const [typing, setTyping] = useState(false)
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
  }, [answers.length, asking, heard, introN])

  useEffect(() => {
    prefetchLines([...intro, ...QUESTIONS.map((x) => x.q[lang])], lang)
    probeTranscriber()
    return () => {
      stopVoice()
      cap.current?.cancel()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // The introduction, one line at a time, then the first question.
  useEffect(() => {
    if (introDone) return
    let gone = false
    const last = introN === intro.length - 1
    speakLine(intro[introN], lang, () => {
      if (gone) return
      setTimeout(() => (last ? startQuestions() : setIntroN((n) => n + 1)), 600)
    })
    return () => {
      gone = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [introN, introDone, intro, lang])

  function startQuestions() {
    setIntroN(intro.length)
    setAsking(true)
    speakLine(QUESTIONS[0].q[lang], lang)
  }

  function skipIntro() {
    stopVoice()
    startQuestions()
  }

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
    setTyping(false)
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
    const hit = q.opts.find(
      (x) => Object.values(x.label).some((l) => lower.includes(l.toLowerCase())) || x.keys?.some((k) => lower.includes(k)),
    )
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
      on_mind: words('on_mind'),
      comfort: words('comfort'),
      call_time: get('call_time')?.value ?? '06:30',
      wants_panchang: false, // asked later in Settings; faith content only if chosen
      language: lang,
    }
    await api.onboarding(body).catch(() => null)
    setSaved(true)
  }

  const micLabel = mic === 'listening' ? t('listening') : mic === 'missed' ? t('didntCatch') : t('pressAndSpeak')
  const free = q.opts.length === 0
  const showInput = free && (typing || !canListen)
  const micSize = showInput ? 64 : 96

  return (
    <main className="vj-screen vj-fit" style={{ gap: 12 }}>
      <div className="vj-row-between" style={{ minHeight: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Art id="A02" alt="Vyasa Ji" style={{ width: 48, height: 48, borderRadius: '50%', objectFit: 'cover' }} />
          <span className="vj-wordmark">{t('wordmark')}</span>
        </div>
        {introDone ? (
          <span className="vj-caption">{finished ? '' : `${step + 1} / ${QUESTIONS.length}`}</span>
        ) : (
          <button className="vj-btn vj-btn--quiet" onClick={skipIntro} style={{ width: 'auto', minHeight: 48, padding: '0 8px', fontSize: 'var(--vj-font-size-label)' }}>{t('skip')}</button>
        )}
      </div>
      <div style={{ height: 6, borderRadius: 999, background: 'var(--vj-color-line-200)', overflow: 'hidden', flexShrink: 0 }} aria-hidden="true">
        <div style={{ height: '100%', width: `${(Math.min(step, QUESTIONS.length) / QUESTIONS.length) * 100}%`, background: 'var(--vj-accent)', transition: 'width .4s' }} />
      </div>

      <div className="vj-scroll" aria-live="polite" style={{ paddingTop: 8 }}>
        {intro.slice(0, Math.min(introN + 1, intro.length)).map((line, i) => (
          <p key={`intro-${i}`} className={`vj-bubble-vyas vj-fade-in${!introDone && i === introN ? ' vj-bubble-vyas--now' : ''}`}>{line}</p>
        ))}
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

      <div className="vj-actions" style={{ alignItems: 'center' }}>
        <VoiceHelp onListen={() => speakLine(!introDone ? intro[introN] : finished ? t('thanksKnow') : q.q[lang], lang)} />
        {!asking && (
          <p className="vj-caption vj-center" style={{ minHeight: 96, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>{t('vyasaSpeakingWait')}</p>
        )}

        {asking && !finished && (
          <>
            {canListen && (
              <div className="vj-mic-center">
                <div className="vj-mic-big" style={{ width: micSize, height: micSize }}>
                  <span aria-hidden="true" className={mic === 'listening' ? 'vj-mic-halo vj-mic-halo--live' : 'vj-mic-halo'}
                    style={mic === 'listening' ? { transform: `scale(${1 + level * 0.35})` } : undefined} />
                  <button onClick={tapMic} aria-label={mic === 'listening' ? t('doneSpeaking') : t('pressAndSpeak')}>
                    {mic === 'listening' ? t('doneSpeaking') : <MicIcon size={showInput ? 26 : 38} />}
                  </button>
                </div>
                <span className="vj-mic-label">{showInput ? t('orSpeak') : micLabel}</span>
                {mic === 'listening' && <span className="vj-caption">{t('micHint')}</span>}
              </div>
            )}

            {q.opts.length > 0 && (
              <>
                <span className="vj-caption">{t('orChoose')}</span>
                <div style={q.grid ? { display: 'grid', gridTemplateColumns: `repeat(${q.cols ?? 2}, minmax(0, 1fr))`, gap: 8, width: '100%' } : { display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center' }}>
                  {q.opts.map((x) => (
                    <button key={x.value} className="vj-chip" onClick={() => answer(x.value, x.label[lang])}>{x.label[lang]}</button>
                  ))}
                </div>
              </>
            )}

            {free && !showInput && (
              <button className="vj-link-btn" onClick={() => { stopVoice(); setTyping(true) }}>⌨ {t('typeInstead')}</button>
            )}
            {showInput && (
              <form onSubmit={(e) => { e.preventDefault(); if (typed.trim()) answer(typed.trim(), typed.trim()) }} style={{ display: 'flex', gap: 8, width: '100%' }}>
                <input className="vj-input" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={q.placeholder?.[lang]} aria-label={q.q[lang]} autoFocus={typing} />
                <button className="vj-chip" type="submit" style={{ flexShrink: 0 }}>{t('next')}</button>
              </form>
            )}
          </>
        )}

        {asking && finished && (
          <>
            <Link href="/call" className="vj-btn" aria-disabled={!saved} style={{ width: '100%' }}>{t('talkToVyasa')}</Link>
            <Link href="/home" className="vj-btn vj-btn--quiet" style={{ width: '100%' }}>{t('startTomorrow')}</Link>
          </>
        )}
      </div>
    </main>
  )
}
