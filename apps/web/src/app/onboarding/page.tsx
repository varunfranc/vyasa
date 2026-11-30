'use client'
// Getting to know you: Vyas asks one question at a time and answers each reply
// briefly before the next. Voice first (browser speech recognition, Hindi),
// big options as the fallback. Answers are saved with POST /v1/me/onboarding.
import Link from 'next/link'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'
import { prefetchLines, speakLine, stopVoice } from '@/lib/voice'
import { useT } from '@/lib/i18n'
import type { Language, Onboarding } from '@/lib/types'
import { Art, MicIcon } from '@/components/ui'

type Field = 'name' | 'city' | 'household' | 'morning' | 'on_mind' | 'call_time' | 'wants_panchang'
type L3 = Record<Language, string>
type Q = { field: Field; key: L3; q: L3; opts: { value: string; label: L3; reply: L3 }[]; free?: (a: string) => L3; grid?: boolean }

const o = (value: string, label: L3, reply: L3) => ({ value, label, reply })
const same = (s: string): L3 => ({ hinglish: s, hindi: s, en: s })
const withJi = (n: string) => (/\bji$|जी$/i.test(n.trim()) ? n.trim() : `${n.trim()} ji`)

const QUESTIONS: Q[] = [
  {
    field: 'name',
    key: { hinglish: 'Naam', hindi: 'नाम', en: 'Name' },
    q: { hinglish: 'Aapko kis naam se bulaun?', hindi: 'आपको किस नाम से बुलाऊँ?', en: 'What should I call you?' },
    opts: [],
    free: (a) => ({ hinglish: `${withJi(a)}. Bahut sundar naam hai.`, hindi: `${withJi(a)}। बहुत सुंदर नाम है।`, en: `${withJi(a)}. A lovely name.` }),
  },
  {
    field: 'city',
    key: { hinglish: 'Shehar', hindi: 'शहर', en: 'City' },
    q: { hinglish: 'Aap kahan se hain?', hindi: 'आप कहाँ से हैं?', en: 'Where are you from?' },
    opts: [
      o('Lucknow', same('Lucknow'), { hinglish: 'Lucknow. Pehle aap, pehle aap wala shehar.', hindi: 'लखनऊ। पहले आप, पहले आप वाला शहर।', en: 'Lucknow. The city of "after you".' }),
      o('Jaipur', same('Jaipur'), { hinglish: 'Jaipur. Gulabi subah ki baat hi kuch aur hai.', hindi: 'जयपुर। गुलाबी सुबह की बात ही कुछ और है।', en: 'Jaipur. Pink mornings are something else.' }),
      o('Indore', same('Indore'), { hinglish: 'Indore. Poha aur jalebi wali subah.', hindi: 'इंदौर। पोहा और जलेबी वाली सुबह।', en: 'Indore. Poha and jalebi mornings.' }),
    ],
    free: (a) => ({ hinglish: `Achha, ${a}. Wahan ki subah kaisi hoti hai, kabhi bataiyega.`, hindi: `अच्छा, ${a}। वहाँ की सुबह कैसी होती है, कभी बताइएगा।`, en: `${a}. Tell me about mornings there some day.` }),
  },
  {
    field: 'household',
    key: { hinglish: 'Ghar', hindi: 'घर', en: 'Home' },
    q: { hinglish: 'Ghar mein aapke saath kaun kaun hai?', hindi: 'घर में आपके साथ कौन-कौन है?', en: 'Who lives with you?' },
    opts: [
      o('spouse_and_kids', { hinglish: 'Pati/Patni aur bachche', hindi: 'पति/पत्नी और बच्चे', en: 'Spouse and children' }, { hinglish: 'Achha. Ghar mein raunak rehti hogi.', hindi: 'अच्छा। घर में रौनक रहती होगी।', en: 'A lively home, then.' }),
      o('kids_away', { hinglish: 'Bachche bahar rehte hain', hindi: 'बच्चे बाहर रहते हैं', en: 'Children live away' }, { hinglish: 'Unki yaad aati hogi. Unki baatein bhi kabhi sunaiyega.', hindi: 'उनकी याद आती होगी। उनकी बातें भी कभी सुनाइएगा।', en: 'You must miss them. Tell me about them some time.' }),
      o('alone', { hinglish: 'Akele', hindi: 'अकेले', en: 'On my own' }, { hinglish: 'Main yahin hoon. Roz subah baat karenge.', hindi: 'मैं यहीं हूँ। रोज़ सुबह बात करेंगे।', en: 'I am here. We will talk every morning.' }),
    ],
  },
  {
    field: 'morning',
    key: { hinglish: 'Subah', hindi: 'सुबह', en: 'Morning' },
    q: { hinglish: 'Aapki subah kaise shuru hoti hai?', hindi: 'आपकी सुबह कैसे शुरू होती है?', en: 'How does your morning begin?' },
    opts: [
      o('chai_puja', { hinglish: 'Chai aur puja', hindi: 'चाय और पूजा', en: 'Chai and prayer' }, { hinglish: 'Chai aur puja. Isse achhi shuruaat kya hogi.', hindi: 'चाय और पूजा। इससे अच्छी शुरुआत क्या होगी।', en: 'Chai and prayer. A good start.' }),
      o('walk', { hinglish: 'Sair', hindi: 'सैर', en: 'A walk' }, { hinglish: 'Subah ki sair man ko halka karti hai.', hindi: 'सुबह की सैर मन को हल्का करती है।', en: 'A morning walk lightens the mind.' }),
      o('housework', { hinglish: 'Ghar ka kaam', hindi: 'घर का काम', en: 'Housework' }, { hinglish: 'Toh subah thodi bhaag-daud wali hai.', hindi: 'तो सुबह थोड़ी भाग-दौड़ वाली है।', en: 'So mornings are busy.' }),
      o('office', { hinglish: 'Office ki jaldi', hindi: 'ऑफ़िस की जल्दी', en: 'Rushing to work' }, { hinglish: 'Toh hum chhoti si baat karenge, jaldi wali.', hindi: 'तो हम छोटी सी बात करेंगे, जल्दी वाली।', en: 'Then we will keep it short.' }),
    ],
  },
  {
    field: 'on_mind',
    key: { hinglish: 'Man mein', hindi: 'मन में', en: 'On your mind' },
    q: { hinglish: 'Aajkal man mein sabse zyada kya rehta hai?', hindi: 'आजकल मन में सबसे ज़्यादा क्या रहता है?', en: 'What is on your mind most these days?' },
    opts: [
      o('children', { hinglish: 'Bachchon ki chinta', hindi: 'बच्चों की चिंता', en: 'Worry about children' }, { hinglish: 'Yeh chinta pyaar se aati hai. Ispar roz thoda baat karenge.', hindi: 'यह चिंता प्यार से आती है। इस पर रोज़ थोड़ा बात करेंगे।', en: 'That worry comes from love. We will talk about it, a little each day.' }),
      o('health', { hinglish: 'Sehat', hindi: 'सेहत', en: 'Health' }, { hinglish: 'Sehat ki baat doctor sahab se, aur man ki baat mujhse.', hindi: 'सेहत की बात डॉक्टर साहब से, और मन की बात मुझसे।', en: 'Health with the doctor, and the heart with me.' }),
      o('lonely', { hinglish: 'Akelapan', hindi: 'अकेलापन', en: 'Loneliness' }, { hinglish: 'Aap akele nahi hain. Roz subah main aapse baat karunga.', hindi: 'आप अकेले नहीं हैं। रोज़ सुबह मैं आपसे बात करूँगा।', en: 'You are not alone. I will talk with you every morning.' }),
      o('nothing', { hinglish: 'Kuch khaas nahi', hindi: 'कुछ ख़ास नहीं', en: 'Nothing much' }, { hinglish: 'Yeh to achhi baat hai.', hindi: 'यह तो अच्छी बात है।', en: 'That is good to hear.' }),
    ],
  },
  {
    field: 'call_time',
    key: { hinglish: 'Baat ka samay', hindi: 'बात का समय', en: 'Talk time' },
    q: {
      hinglish: 'Aapse roz thodi baat ho jaaye, to achha lagega. Subah kis samay fursat hoti hai?',
      hindi: 'आपसे रोज़ थोड़ी बात हो जाए, तो अच्छा लगेगा। सुबह किस समय फ़ुर्सत होती है?',
      en: 'I would like to talk with you a little every day. When are you free in the morning?',
    },
    grid: true,
    opts: ['05:30', '06:00', '06:30', '07:00', '07:30', '08:00'].map((v) => {
      const s = v.replace(/^0/, '')
      return o(v, same(s), { hinglish: `Theek hai. Roz subah ${s} baje main aapko phone karunga.`, hindi: `ठीक है। रोज़ सुबह ${s} बजे मैं आपको फ़ोन करूँगा।`, en: `All right. I will call you at ${s} every morning.` })
    }),
  },
  {
    field: 'wants_panchang',
    key: { hinglish: 'Tithi, panchang', hindi: 'तिथि, पंचांग', en: 'Tithi, panchang' },
    q: { hinglish: 'Kya roz tithi aur panchang bhi bataun?', hindi: 'क्या रोज़ तिथि और पंचांग भी बताऊँ?', en: 'Shall I also tell you the tithi and panchang every day?' },
    opts: [
      o('yes', { hinglish: 'Ji, bataiye', hindi: 'जी, बताइए', en: 'Yes, please' }, { hinglish: 'Zaroor. Roz bataunga.', hindi: 'ज़रूर। रोज़ बताऊँगा।', en: 'Of course. Every day.' }),
      o('no', { hinglish: 'Abhi rehne dijiye', hindi: 'अभी रहने दीजिए', en: 'Not now' }, { hinglish: 'Theek hai. Jab chahein, kah dijiyega.', hindi: 'ठीक है। जब चाहें, कह दीजिएगा।', en: 'All right. Just ask whenever you like.' }),
    ],
  },
]

type Answer = { value: string; label: string; reply: string }

// Minimal typing for the browser speech API (not in lib.dom for all targets).
type Rec = { lang: string; interimResults: boolean; maxAlternatives: number; start(): void; stop(): void; onresult: ((e: { results: { 0: { 0: { transcript: string } } } }) => void) | null; onend: (() => void) | null; onerror: (() => void) | null }

export default function OnboardingPage() {
  const { t, lang } = useT()
  const [answers, setAnswers] = useState<Answer[]>([])
  const [listening, setListening] = useState(false)
  const [typed, setTyped] = useState('')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const rec = useRef<Rec | null>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const step = answers.length
  const q = QUESTIONS[Math.min(step, QUESTIONS.length - 1)]
  const finished = step >= QUESTIONS.length
  // Server says "no speech", client checks the browser; avoids a hydration mismatch.
  const canListen = useSyncExternalStore(
    () => () => {},
    () => 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window,
    () => false,
  )

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [answers.length])

  // While a question is on screen, warm Vyas's reply + next question for each option,
  // so whichever one is tapped plays without the 2-4 s first-render wait.
  useEffect(() => {
    if (finished) return
    const nextQ = QUESTIONS[step + 1]
    const after = nextQ ? nextQ.q[lang] : t('thanksKnow')
    prefetchLines(q.opts.map((o) => `${o.reply[lang]} ${after}`), lang)
  }, [step, lang, finished, q, t])

  // First question is spoken on arrival; later ones are spoken from the answer tap.
  useEffect(() => {
    speakLine(QUESTIONS[0].q[lang], lang)
    return stopVoice
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function answer(value: string, label: string) {
    const opt = q.opts.find((x) => x.value === value)
    const reply = opt ? opt.reply[lang] : q.free ? q.free(label)[lang] : ''
    const next = [...answers, { value, label, reply }]
    setAnswers(next)
    setTyped('')
    setListening(false)
    // Vyas answers, then asks the next question (spoken inside this tap, so audio is allowed).
    const nextQ = QUESTIONS[next.length]
    speakLine([reply, nextQ ? nextQ.q[lang] : t('thanksKnow')].filter(Boolean).join(' '), lang)
    if (next.length === QUESTIONS.length) save(next)
  }

  function matchSpoken(text: string) {
    const lower = text.toLowerCase()
    const hit = q.opts.find((x) => Object.values(x.label).some((l) => lower.includes(l.toLowerCase())) || lower.includes(x.value.toLowerCase()))
    if (hit) return answer(hit.value, hit.label[lang])
    if (q.field === 'call_time') {
      const m = lower.match(/(\d{1,2})[:.\s]?(\d{2})?/)
      if (m) return answer(`${m[1].padStart(2, '0')}:${m[2] ?? '00'}`, `${m[1]}:${m[2] ?? '00'}`)
    }
    if (q.free || !q.opts.length) return answer(text, text)
    answer(text, text)
  }

  function tapMic() {
    stopVoice() // don't let Vyas talk over the person
    if (listening) {
      rec.current?.stop()
      return
    }
    const W = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec }
    const Ctor = W.SpeechRecognition ?? W.webkitSpeechRecognition
    if (!Ctor) return
    const r = new Ctor()
    r.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
    r.interimResults = false
    r.maxAlternatives = 1
    r.onresult = (e) => matchSpoken(e.results[0][0].transcript.trim())
    r.onend = () => setListening(false)
    r.onerror = () => setListening(false)
    rec.current = r
    setListening(true)
    r.start()
  }

  async function save(all: Answer[]) {
    if (saved || saving) return
    setSaving(true)
    const get = (f: Field) => all[QUESTIONS.findIndex((x) => x.field === f)]
    // The backend stores these as human text (shown on "Aapke baare mein", read into
    // Vyas's prompt): a tapped option goes as its Roman Hinglish label, anything
    // spoken or typed goes as the person's own words. Never the option id.
    const words = (f: Field) => {
      const a = get(f)
      if (!a) return undefined
      const opt = QUESTIONS.find((x) => x.field === f)?.opts.find((o) => o.value === a.value)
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
    setSaving(false)
    setSaved(true)
  }

  return (
    <main className="vj-screen" style={{ gap: 12 }}>
      <div className="vj-row-between" style={{ minHeight: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Art id="A02" alt="Vyasa Ji" style={{ width: 48, height: 48, borderRadius: '50%', objectFit: 'cover', background: 'var(--vj-halo)' }} />
          <span className="vj-wordmark" style={{ fontSize: 26 }}>{t('wordmark')}</span>
        </div>
        <span className="vj-caption">{finished ? '' : `${t('progress')} · ${step + 1} / ${QUESTIONS.length}`}</span>
      </div>
      <div style={{ height: 6, borderRadius: 999, background: 'var(--vj-color-line-200)', overflow: 'hidden' }} aria-hidden="true">
        <div style={{ height: '100%', width: `${(Math.min(step, QUESTIONS.length) / QUESTIONS.length) * 100}%`, background: 'var(--vj-text-primary)', transition: 'width .4s' }} />
      </div>

      {!finished && (
        <>
          <div className="vj-grow vj-stack" style={{ overflowY: 'auto', paddingTop: 16 }} aria-live="polite">
            {answers.map((a, i) => (
              <div key={i} className="vj-stack" style={{ gap: 10 }}>
                <p className="vj-bubble-vyas">{QUESTIONS[i].q[lang]}</p>
                <p className="vj-bubble-user">{a.label}</p>
                <p className="vj-bubble-vyas">{a.reply}</p>
              </div>
            ))}
            <p key={step} className="vj-bubble-vyas vj-bubble-vyas--now vj-fade-in">{q.q[lang]}</p>
            <div ref={endRef} />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ position: 'relative', width: 72, height: 72, flexShrink: 0 }}>
              {listening && <span style={{ position: 'absolute', inset: 0, borderRadius: '50%', background: 'var(--vj-halo)', animation: 'vj-ring 1.4s ease-out infinite' }} />}
              <button
                onClick={tapMic}
                disabled={!canListen}
                aria-label={t('pressAndSpeak')}
                style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: 0, background: 'var(--vj-accent)', color: 'var(--vj-on-accent)', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', opacity: canListen ? 1 : 0.4 }}
              >
                <MicIcon />
              </button>
            </div>
            <div className="vj-stack-1" style={{ gap: 0 }}>
              <span style={{ fontSize: 'var(--vj-font-size-body)', fontWeight: 800 }}>{listening ? t('listening') : t('pressAndSpeak')}</span>
              <span className="vj-caption">{t('orChoose')}</span>
            </div>
          </div>

          {q.opts.length > 0 ? (
            <div style={q.grid ? { display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8 } : { display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {q.opts.map((x) => (
                <button key={x.value} className="vj-chip" onClick={() => answer(x.value, x.label[lang])}>{x.label[lang]}</button>
              ))}
            </div>
          ) : (
            <form onSubmit={(e) => { e.preventDefault(); if (typed.trim()) answer(typed.trim(), typed.trim()) }} style={{ display: 'flex', gap: 8 }}>
              <input className="vj-input" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Sunita" aria-label={QUESTIONS[step].key[lang]} />
              <button className="vj-chip" type="submit" style={{ flexShrink: 0 }}>{t('next')}</button>
            </form>
          )}
        </>
      )}

      {finished && (
        <>
          <div className="vj-stack vj-fade-in" style={{ marginTop: 16 }}>
            <p className="vj-bubble-vyas vj-bubble-vyas--now">{t('thanksKnow')}</p>
            <section className="vj-panel vj-stack-1">
              <span className="vj-label">{t('understood')}</span>
              {QUESTIONS.map((x, i) => (
                <div key={x.field} className="vj-row-between" style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700 }}>
                  <span className="vj-secondary">{x.key[lang]}</span>
                  <span style={{ textAlign: 'right' }}>{answers[i]?.label}</span>
                </div>
              ))}
            </section>
            <p className="vj-secondary" style={{ fontSize: 'var(--vj-font-size-label)' }}>{t('privacy')}</p>
          </div>
          <div className="vj-grow" />
          <Link href="/call/incoming?first=1" className="vj-btn" aria-disabled={!saved}>{t('firstCallNow')}</Link>
          <Link href="/home" className="vj-btn vj-btn--quiet">{t('startTomorrow')}</Link>
        </>
      )}
    </main>
  )
}
