'use client'
// Home ("Aaj"): Vyasa Ji at his tanpura, one primary action (talk now),
// today's plan, the self-configuring-plan notice, and the festival nudge.
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { Home } from '@/lib/types'
import { BlessingSheet } from '@/components/BlessingSheet'
import { BottomNav } from '@/components/BottomNav'
import { VyasaJi } from '@/components/VyasaJi'
import { Art, StatusChips, Wordmark } from '@/components/ui'

function HomeScreen() {
  const { t } = useT()
  const params = useSearchParams()
  const [h, setH] = useState<Home | null>(null)
  const [noticeOpen, setNoticeOpen] = useState(true)
  const [bless, setBless] = useState(params.get('bless') === '1')
  useEffect(() => {
    api.home().then(setH).catch(() => {})
  }, [])

  return (
    <main className="vj-screen" style={{ paddingBottom: 0 }}>
      <div className="vj-row-between" style={{ minHeight: 48 }}>
        <Wordmark />
        {h && <span className="vj-caption" style={{ border: 'var(--vj-border-thin) solid var(--vj-border-subtle)', borderRadius: 999, padding: '4px 12px' }}>{t('day')} {h.day_number} / {h.trial_days}</span>}
      </div>
      <p className="vj-secondary vj-body-lg" style={{ fontWeight: 700 }}>{h?.greeting ?? ''}</p>

      <div className="vj-stack-1" style={{ alignItems: 'center' }}>
        <div style={{ width: 'min(62%, 240px)' }}><VyasaJi view="full" state="resting" /></div>
        <span className="vj-caption" style={{ fontStyle: 'italic' }}>{t('playingTanpura')}</span>
      </div>

      <Link href={h?.live_call_id ? `/call?id=${h.live_call_id}` : '/call'} className="vj-btn">{t('talkNow')}</Link>
      {h && !h.next_call_at ? (
        <Link href="/samay" className="vj-tap" style={{ textAlign: 'left' }}>
          <Art id="B01" alt="" style={{ width: 24, height: 24, flexShrink: 0 }} />
          <span style={{ flex: 1, fontWeight: 800, fontSize: 'var(--vj-font-size-body)' }}>{t('homeTimeCard')}</span>
          <span aria-hidden="true">›</span>
        </Link>
      ) : (
        <div className="vj-next-call">
          <Art id="B01" alt="" style={{ width: 24, height: 24 }} />
          {h?.next_call_label}
        </div>
      )}

      {h && (
        <section className="vj-panel vj-stack-1">
          <span className="vj-label">{t('yourDay')}</span>
          {h.today.map((it) => (
            <div key={it.kind + it.label} className="vj-row-between" style={{ fontWeight: 800 }}>
              <span>{it.label}</span>
              <span>{it.value}</span>
            </div>
          ))}
          {h.notice && noticeOpen && (
            <div className="vj-row-between" style={{ borderTop: 'var(--vj-border-thin) solid var(--vj-border-subtle)', paddingTop: 8, alignItems: 'flex-start' }}>
              <span style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700 }}>{h.notice}</span>
              <button className="vj-iconbtn" style={{ width: 44, height: 44, background: 'transparent' }} aria-label="Theek hai" onClick={() => setNoticeOpen(false)}>✕</button>
            </div>
          )}
        </section>
      )}

      {h?.festival_nudge && (
        <button className="vj-tap" onClick={() => setBless(true)} style={{ cursor: 'pointer', textAlign: 'left' }}>
          <span style={{ width: 12, height: 12, borderRadius: 999, background: 'var(--vj-accent)', flexShrink: 0 }} />
          <span style={{ flex: 1, fontWeight: 800, fontSize: 'var(--vj-font-size-body)' }}>{h.festival_nudge}</span>
          <span aria-hidden="true">›</span>
        </button>
      )}
      <StatusChips />
      <div className="vj-grow" />
      <BottomNav />
      {bless && <BlessingSheet onClose={() => setBless(false)} />}
    </main>
  )
}

export default function Page() {
  return (
    <Suspense>
      <HomeScreen />
    </Suspense>
  )
}
