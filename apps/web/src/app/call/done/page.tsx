'use client'
// After the call: the thought of the day on paper, tonight's question,
// reminders that were captured, and one primary action: send a blessing.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { CallSummary } from '@/lib/types'
import { BlessingSheet } from '@/components/BlessingSheet'
import { Art } from '@/components/ui'

// "15:30" or an ISO datetime -> "3:30", the way people say it.
function hm(v: string) {
  const d = /^\d{2}:\d{2}/.test(v) ? new Date(`2000-01-01T${v.slice(0, 5)}:00`) : new Date(v)
  if (Number.isNaN(d.getTime())) return v
  const h = d.getHours() % 12 || 12
  return `${h}:${String(d.getMinutes()).padStart(2, '0')}`
}

export default function AfterCall() {
  const { t } = useT()
  const [c, setC] = useState<CallSummary | null>(null)
  const [bless, setBless] = useState(false)
  useEffect(() => {
    api.latestCall().then(setC).catch(() => {})
  }, [])
  const dur = c?.duration_s ? `${Math.floor(c.duration_s / 60)} min ${c.duration_s % 60} sec` : ''

  return (
    <main className="vj-screen vj-fit">
      <div className="vj-scroll">
      <div className="vj-row-between vj-caption" style={{ minHeight: 40 }}>
        <span>{c ? `${t('day')} ${c.day_number} / 21` : ''}</span>
        <span>{dur}</span>
      </div>
      <h1 className="vj-title vj-center">{t('thoughtTitle')}</h1>
      <Art id="B01" alt="" style={{ width: 64, margin: '0 auto' }} />
      <section className="vj-panel vj-panel--raised vj-stack-1">
        <span className="vj-label">{t('twoLines')}</span>
        <p className="vj-thought">{c?.thought ?? '…'}</p>
      </section>
      {c?.evening_prompt && (
        <section className="vj-panel vj-stack-1">
          <span className="vj-label">{t('forEvening')}</span>
          <p style={{ fontWeight: 800 }}>{c.evening_prompt}</p>
        </section>
      )}
      {c?.reminders.map((r) => (
        <section key={r.text} className="vj-panel vj-row-between">
          <div className="vj-stack-1" style={{ gap: 0 }}>
            <span className="vj-label">{t('willRemind')}</span>
            <span style={{ fontWeight: 800 }}>{r.text}</span>
          </div>
          <span className="vj-key">{hm(r.remind_at)}</span>
        </section>
      ))}
      </div>
      <div className="vj-actions">
      <button className="vj-btn" onClick={() => setBless(true)}>{t('blessCta')}</button>
      <Link href="/home" className="vj-btn vj-btn--quiet" style={{ fontSize: 'var(--vj-font-size-body)' }}>{c?.next_call_label ?? ''}</Link>
      </div>
      {bless && <BlessingSheet onClose={() => setBless(false)} />}
    </main>
  )
}
