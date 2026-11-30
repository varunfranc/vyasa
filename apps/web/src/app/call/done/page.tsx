'use client'
// After the call. Leads with what happened ("Aaj aapne 2 minute baat ki"), then whatever
// the call produced: the thought of the day, tonight's question, reminders. Empty cards
// are hidden; with no thought, Vyasa closes with a short line instead. The summary is
// written by the backend just after the call, so we look again once if it isn't ready.
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { CallSummary, Language } from '@/lib/types'
import { BlessingSheet } from '@/components/BlessingSheet'
import { DailyTimePicker } from '@/components/DailyTimePicker'

// "15:30" or an ISO datetime -> "3:30", the way people say it.
function hm(v: string) {
  const d = /^\d{2}:\d{2}/.test(v) ? new Date(`2000-01-01T${v.slice(0, 5)}:00`) : new Date(v)
  if (Number.isNaN(d.getTime())) return v
  const h = d.getHours() % 12 || 12
  return `${h}:${String(d.getMinutes()).padStart(2, '0')}`
}

function talkedFor(seconds: number, lang: Language) {
  const m = Math.max(1, Math.round(seconds / 60))
  if (lang === 'hindi') return `आज आपने ${m} मिनट बात की`
  if (lang === 'en') return `You talked for ${m} minute${m === 1 ? '' : 's'} today`
  return `Aaj aapne ${m} minute baat ki`
}

const hasContent = (c: CallSummary) => Boolean(c.thought || c.evening_prompt || c.reminders.length)

export default function AfterCall() {
  const { t, lang } = useT()
  const [c, setC] = useState<CallSummary | null>(null)
  const [bless, setBless] = useState(false)
  const router = useRouter()
  // After the first call there is no daily time yet: ask for it before anything else.
  const [needsTime, setNeedsTime] = useState(false)
  useEffect(() => {
    api.me().then((m) => setNeedsTime(!m.call_time)).catch(() => {})
  }, [])

  useEffect(() => {
    let alive = true
    api
      .latestCall()
      .then((first) => {
        if (!alive) return
        setC(first)
        // The summary may still be being written; look once more after a few seconds.
        if (!hasContent(first)) {
          setTimeout(() => {
            api.latestCall().then((again) => alive && setC(again)).catch(() => {})
          }, 4000)
        }
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [])

  if (needsTime) return <DailyTimePicker onDone={() => router.replace('/home')} />

  return (
    <main className="vj-screen vj-fit">
      <div className="vj-scroll">
        {c && <span className="vj-caption">{t('day')} {c.day_number} / 21</span>}
        <h1 className="vj-title" style={{ marginTop: 8 }}>{c?.duration_s ? talkedFor(c.duration_s, lang) : t('callEnded')}</h1>

        {c?.thought ? (
          <section className="vj-panel vj-stack-1">
            <span className="vj-label">{t('thoughtTitle')}</span>
            <p className="vj-thought">{c.thought}</p>
          </section>
        ) : (
          c && <p className="vj-body-lg vj-fade-in" style={{ fontWeight: 700 }}>&ldquo;{t('closingLine')}&rdquo;</p>
        )}

        {c?.evening_prompt && (
          <section className="vj-panel vj-stack-1">
            <span className="vj-label">{t('forEvening')}</span>
            <p style={{ fontWeight: 800 }}>{c.evening_prompt}</p>
          </section>
        )}

        {c && c.reminders.length > 0 && (
          <section className="vj-panel vj-stack-1">
            <span className="vj-label">{t('willRemind')}</span>
            {c.reminders.map((r) => (
              <div key={r.text + r.remind_at} className="vj-row-between" style={{ fontWeight: 800 }}>
                <span>{r.text}</span>
                <span>{hm(r.remind_at)}</span>
              </div>
            ))}
          </section>
        )}
      </div>
      <div className="vj-actions">
        <button className="vj-btn" onClick={() => setBless(true)}>{t('blessCta')}</button>
        <Link href="/home" className="vj-btn vj-btn--quiet">{c?.next_call_label || t('goHome')}</Link>
      </div>
      {bless && <BlessingSheet onClose={() => setBless(false)} />}
    </main>
  )
}
