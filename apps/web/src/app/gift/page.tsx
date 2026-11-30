'use client'
// Gift Vyasa Ji to a parent. The giver signs in with WhatsApp first; consent is
// required (backend answers 422 without it and 429 above five a day).
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import { ApiError, api, getToken, isDemo } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { GiftInput } from '@/lib/types'
import { Art, Check, TopBar } from '@/components/ui'

const RELATIONS: GiftInput['relation'][] = ['Mummy', 'Papa', 'Dadi / Nani', 'Dadaji / Nanaji']

export default function Gift() {
  const { t } = useT()
  const router = useRouter()
  const [relation, setRelation] = useState<GiftInput['relation']>('Mummy')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [giver, setGiver] = useState('')
  const [word, setWord] = useState<'bete' | 'beti'>('bete')
  const [consent, setConsent] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    // Signing in first keeps gifts tied to a real WhatsApp number (anti-spam).
    api.status().then(() => {
      if (!getToken() && !isDemo()) router.replace('/signup?next=/gift')
    })
  }, [router])

  async function send() {
    setError('')
    if (!consent || !name.trim() || !giver.trim() || phone.replace(/\D/g, '').length < 10) {
      setError('Sab bhar dijiye, aur unki haan zaroor le lijiye.')
      return
    }
    try {
      const r = await api.gift({ relation, recipient_name: name.trim(), recipient_phone: phone, giver_name: giver.trim(), giver_relation_word: word, consent: true })
      setDone(r.intro_text)
    } catch (e) {
      setError(e instanceof ApiError && e.status === 429 ? 'Aaj ke liye bahut sandesh ho gaye. Kal phir kijiye.' : 'Abhi bhej nahi paaye. Thodi der mein phir kijiye.')
    }
  }

  if (done) {
    return (
      <main className="vj-screen" style={{ alignItems: 'center', textAlign: 'center', justifyContent: 'center' }}>
        <Art id="B02" alt="" style={{ width: 140 }} />
        <h1 className="vj-title">{t('giftDone')}</h1>
        <div className="vj-panel vj-panel--raised"><p>&ldquo;{done}&rdquo;</p></div>
        <p className="vj-secondary">{t('giftDoneBody')}</p>
        <Link href="/home" className="vj-btn vj-btn--secondary" style={{ marginTop: 16 }}>{t('goBack')}</Link>
      </main>
    )
  }

  return (
    <main className="vj-screen vj-fit">
      <div className="vj-scroll">
      <TopBar back="/home" />
      <h1 className="vj-title" style={{ fontSize: 30 }}>{t('giftTitle')}</h1>
      <div className="vj-stack-1">
        <span className="vj-label">{t('forWhom')}</span>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          {RELATIONS.map((r) => <button key={r} className="vj-chip" aria-pressed={relation === r} onClick={() => setRelation(r)}>{r}</button>)}
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12 }}>
        <label className="vj-stack-1"><span className="vj-label">{t('theirName')}</span><input className="vj-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Kamla" /></label>
        <label className="vj-stack-1"><span className="vj-label">{t('yourName')}</span><input className="vj-input" value={giver} onChange={(e) => setGiver(e.target.value)} placeholder="Rahul" /></label>
      </div>
      <label className="vj-stack-1"><span className="vj-label">{t('theirNumber')}</span><input className="vj-input" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 98290 41xxx" /></label>
      <div style={{ display: 'flex', gap: 8 }}>
        {(['bete', 'beti'] as const).map((w) => <button key={w} className="vj-chip" aria-pressed={word === w} onClick={() => setWord(w)}>{w === 'bete' ? 'Main beta hoon' : 'Main beti hoon'}</button>)}
      </div>
      <button role="checkbox" aria-checked={consent} onClick={() => setConsent(!consent)} style={{ display: 'flex', gap: 12, alignItems: 'center', minHeight: 56, background: 'none', border: 0, padding: 0, cursor: 'pointer', textAlign: 'left', fontWeight: 700, fontSize: 'var(--vj-font-size-label)' }}>
        <span style={{ width: 32, height: 32, borderRadius: 8, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', border: 'var(--vj-border-thin) solid var(--vj-border-strong)', background: consent ? 'var(--vj-text-primary)' : 'transparent', color: 'var(--vj-bg-page)' }}>{consent && <Check />}</span>
        {t('consent')}
      </button>
      {error && <p role="alert" style={{ fontWeight: 800 }}>{error}</p>}
      </div>
      <div className="vj-actions">
      <button className="vj-btn" onClick={send}>{t('giftCta')}</button>
      </div>
    </main>
  )
}
