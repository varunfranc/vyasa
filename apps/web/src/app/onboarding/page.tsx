'use client'
// Getting to know you. Vyasa asks one thing at a time, answers what he heard,
// pauses, and only then asks the next thing, the way an elder talks.
// Voice first (browser speech recognition, Hindi) with words shown live as you speak;
// typing or big options as the fallback. Saved with POST /v1/me/onboarding.
import Link from 'next/link'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { useT } from '@/lib/i18n'
import type { Language, Onboarding } from '@/lib/types'
import { Art, MicIcon } from '@/components/ui'

type Field = 'name' | 'city' | 'household' | 'morning' | 'on_mind' | 'call_time' | 'wants_panchang'
type L3 = Record<Language, string>
type Opt = { value: string; label: L3; reply: L3 }
type Q = { field: Field; q: L3; opts: Opt[]; free?: (a: string) => L3; placeholder?: L3; grid?: boolean }

const o = (value: string, label: L3, reply: L3): Opt => ({ value, label, reply })
const same = (s: string): L3 => ({ hinglish: s, hindi: s, en: s })
const withJi = (n: string) => (/\bji$|जी$/i.test(n.trim()) ? n.trim() : `${n.trim()} ji`)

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
    field: 'city',
    q: { hinglish: 'Aur aap kis shehar mein rehte hain?', hindi: 'और आप किस शहर में रहते हैं?', en: 'And which city do you live in?' },
    opts: [],
    placeholder: same('Lucknow'),
    free: (a) => ({
      hinglish: `${a}. Har shehar ki subah ka apna rang hota hai. Kabhi wahan ki subah ke baare mein bataiyega.`,
      hindi: `${a}। हर शहर की सुबह का अपना रंग होता है। कभी वहाँ की सुबह के बारे में बताइएगा।`,
      en: `${a}. Every city has its own kind of morning. Tell me about yours some day.`,
    }),
  },
  {
    field: 'household',
    q: { hinglish: 'Ghar mein aapke saath kaun-kaun rehta hai?', hindi: 'घर में आपके साथ कौन-कौन रहता है?', en: 'Who lives with you at home?' },
    opts: [
      o('spouse_and_kids', { hinglish: 'Pati/Patni aur bachche', hindi: 'पति/पत्नी और बच्चे', en: 'Spouse and children' }, {
        hinglish: 'Bhara-poora ghar. Subah ki chai par kitni awaazein hoti hongi.',
        hindi: 'भरा-पूरा घर। सुबह की चाय पर कितनी आवाज़ें होती होंगी।',
        en: 'A full home. Morning chai must come with many voices.',
      }),
      o('kids_away', { hinglish: 'Bachche bahar rehte hain', hindi: 'बच्चे बाहर रहते हैं', en: 'Children live away' }, {
        hinglish: 'Bachche door hon, to ghar thoda zyada shaant lagta hai. Unki baatein bhi kabhi sunaiyega.',
        hindi: 'बच्चे दूर हों, तो घर थोड़ा ज़्यादा शांत लगता है। उनकी बातें भी कभी सुनाइएगा।',
        en: 'When children are far, the house feels quieter. Tell me about them some time.',
      }),
      o('alone', { hinglish: 'Akele', hindi: 'अकेले', en: 'On my own' }, {
        hinglish: 'Akele rehna aasaan nahi hota. Ab har subah main aapke saath rahunga.',
        hindi: 'अकेले रहना आसान नहीं होता। अब हर सुबह मैं आपके साथ रहूँगा।',
        en: 'Living alone is not easy. Now I will be with you every morning.',
      }),
    ],
  },
  {
    field: 'morning',
    q: { hinglish: 'Aapki subah kaise shuru hoti hai?', hindi: 'आपकी सुबह कैसे शुरू होती है?', en: 'How does your morning begin?' },
    opts: [
      o('chai_puja', { hinglish: 'Chai aur puja', hindi: 'चाय और पूजा', en: 'Chai and prayer' }, {
        hinglish: 'Chai aur puja. Isse sundar shuruaat aur kya hogi.',
        hindi: 'चाय और पूजा। इससे सुंदर शुरुआत और क्या होगी।',
        en: 'Chai and prayer. There is no gentler start.',
      }),
      o('walk', { hinglish: 'Sair', hindi: 'सैर', en: 'A walk' }, {
        hinglish: 'Subah ki sair. Man bhi halka rehta hai, aur tan bhi.',
        hindi: 'सुबह की सैर। मन भी हल्का रहता है, और तन भी।',
        en: 'A morning walk. Light for the mind, and for the body.',
      }),
      o('housework', { hinglish: 'Ghar ka kaam', hindi: 'घर का काम', en: 'Housework' }, {
        hinglish: 'Aap sabka dhyan rakhte hain. Ab thoda apna dhyan bhi rakhiyega.',
        hindi: 'आप सबका ध्यान रखते हैं। अब थोड़ा अपना ध्यान भी रखिएगा।',
        en: 'You look after everyone. Now look after yourself a little too.',
      }),
      o('office', { hinglish: 'Office ki jaldi', hindi: 'ऑफ़िस की जल्दी', en: 'Rushing to work' }, {
        hinglish: 'Jaldi wali subah. To hum baat chhoti rakhenge, par roz rakhenge.',
        hindi: 'जल्दी वाली सुबह। तो हम बात छोटी रखेंगे, पर रोज़ रखेंगे।',
        en: 'A rushed morning. Then we will keep it short, but every day.',
      }),
    ],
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
  {
    field: 'wants_panchang',
    q: { hinglish: 'Aur kya roz tithi aur panchang bhi bataun?', hindi: 'और क्या रोज़ तिथि और पंचांग भी बताऊँ?', en: 'And shall I tell you the tithi and panchang each day?' },
    opts: [
      o('yes', { hinglish: 'Ji, bataiye', hindi: 'जी, बताइए', en: 'Yes, please' }, {
        hinglish: 'Zaroor. Har subah bataunga.',
        hindi: 'ज़रूर। हर सुबह बताऊँगा।',
        en: 'Of course. Every morning.',
      }),
      o('no', { hinglish: 'Abhi rehne dijiye', hindi: 'अभी रहने दीजिए', en: 'Not now' }, {
        hinglish: 'Theek hai. Jab man ho, kah dijiyega.',
        hindi: 'ठीक है। जब मन हो, कह दीजिएगा।',
        en: 'All right. Just ask whenever you wish.',
      }),
    ],
  },
]

type Answer = { value: string; label: string; reply: string }
type Mic = 'idle' | 'listening' | 'missed'

// Minimal typing for the browser speech API (not in lib.dom for all targets).
type RecResult = { 0: { transcript: string }; isFinal: boolean }
type Rec = {
  lang: string; interimResults: boolean; maxAlternatives: number; continuous: boolean
  start(): void; stop(): void; abort(): void
  onresult: ((e: { results: ArrayLike<RecResult> }) => void) | null
  onend: (() => void) | null; onerror: (() => void) | null
}

export default function OnboardingPage() {
  const { t, lang } = useT()
  const [answers, setAnswers] = useState<Answer[]>([])
  // False while Vyasa is replying; the next question appears only after his pause.
  const [asking, setAsking] = useState(true)
  const [mic, setMic] = useState<Mic>('idle')
  const [heard, setHeard] = useState('')
  const [typed, setTyped] = useState('')
  const [saved, setSaved] = useState(false)
  const rec = useRef<Rec | null>(null)
  const gotFinal = useRef(false)
  const endRef = useRef<HTMLDivElement>(null)
  const step = answers.length
  const finished = step >= QUESTIONS.length
  const q = QUESTIONS[Math.min(step, QUESTIONS.length - 1)]

  // Server says "no speech", the client checks the browser; avoids a hydration mismatch.
  const canListen = useSyncExternalStore(
    () => () => {},
    () => 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window,
    () => false,
  )

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [answers.length, asking, heard])

  // First question on arrival; the rest are spoken after each reply.
  useEffect(() => {
    prefetchLines(QUESTIONS.map((x) => x.q[lang]), lang)
    speakLine(QUESTIONS[0].q[lang], lang)
    return () => {
      stopVoice()
      rec.current?.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Warm each option's reply while the question is on screen, so it plays without a wait.
  useEffect(() => {
    if (!finished) prefetchLines(q.opts.map((x) => x.reply[lang]), lang)
  }, [step, lang, finished, q])

  function answer(value: string, label: string) {
    rec.current?.abort()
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

  function tapMic() {
    stopVoice() // never let Vyasa talk over the person
    if (mic === 'listening') {
      rec.current?.stop() // "Ho gaya": finish now; the result arrives in onresult/onend
      return
    }
    const W = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec }
    const Ctor = W.SpeechRecognition ?? W.webkitSpeechRecognition
    if (!Ctor) return
    const r = new Ctor()
    r.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
    r.interimResults = true // show the words as they are spoken
    r.continuous = false // stops by itself after a pause
    r.maxAlternatives = 1
    gotFinal.current = false
    let latest = ''
    r.onresult = (e) => {
      let text = ''
      for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript
      latest = text.trim()
      setHeard(latest)
      const last = e.results[e.results.length - 1]
      if (last.isFinal && latest && !gotFinal.current) {
        gotFinal.current = true
        matchSpoken(latest)
      }
    }
    r.onend = () => {
      if (gotFinal.current) return
      if (latest) {
        gotFinal.current = true
        matchSpoken(latest)
      } else setMic('missed')
    }
    r.onerror = () => {
      if (!gotFinal.current) setMic('missed')
    }
    rec.current = r
    setHeard('')
    setMic('listening')
    r.start()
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
      wants_panchang: get('wants_panchang')?.value === 'yes',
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
        {!asking && (
          <p className="vj-caption vj-center" style={{ minHeight: 72, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>{t('vyasaSpeakingWait')}</p>
        )}

        {asking && !finished && (
          <>
            {canListen && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                <div style={{ position: 'relative', width: 72, height: 72, flexShrink: 0 }}>
                  {mic === 'listening' && <span style={{ position: 'absolute', inset: 0, borderRadius: '50%', background: 'var(--vj-accent-tint)', animation: 'vj-ring 1.4s ease-out infinite' }} />}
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
