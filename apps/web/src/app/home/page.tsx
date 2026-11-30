'use client'
// Home ("Aaj"): Vyas ji at his tanpura, one primary action (talk now),
// today's plan, the self-configuring-plan notice, and the festival nudge.
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { BlessingCreated, Home } from '@/lib/types'
import { BottomNav } from '@/components/BottomNav'
import { Art, StatusChips } from '@/components/ui'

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
        <span className="vj-wordmark">{t('wordmark')}</span>
        {h && <span className="vj-caption" style={{ border: 'var(--vj-border-thin) solid var(--vj-border-subtle)', borderRadius: 999, padding: '4px 12px' }}>{t('day')} {h.day_number} / {h.trial_days}</span>}
      </div>
      <p className="vj-secondary vj-body-lg" style={{ fontWeight: 700 }}>{h?.greeting ?? ''}</p>

      <div className="vj-stack-1" style={{ alignItems: 'center' }}>
        <Art id="A01" alt="Vyas ji" style={{ width: 'min(56%, 220px)' }} />
        <span className="vj-caption" style={{ fontStyle: 'italic' }}>{t('playingTanpura')}</span>
      </div>

      <Link href={h?.live_call_id ? `/call?id=${h.live_call_id}` : '/call'} className="vj-btn">{t('talkNow')}</Link>
      <div className="vj-next-call">
        <Art id="B13" alt="" style={{ width: 28, height: 28 }} />
        {h?.next_call_label}
      </div>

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
        <button className="vj-row" onClick={() => setBless(true)} style={{ border: 'var(--vj-border-thin) solid var(--vj-border-subtle)', cursor: 'pointer', textAlign: 'left' }}>
          <span style={{ width: 12, height: 12, borderRadius: 999, background: 'var(--vj-blessing)', flexShrink: 0 }} />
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

/** Make a blessing in Vyas ji's voice, then share its link on WhatsApp. */
function BlessingSheet({ onClose }: { onClose: () => void }) {
  const { t } = useT()
  const [name, setName] = useState('')
  const [made, setMade] = useState<BlessingCreated | null>(null)
  const [busy, setBusy] = useState(false)

  async function make() {
    if (!name.trim()) return
    setBusy(true)
    setMade(await api.createBlessing(name.trim()).catch(() => null))
    setBusy(false)
  }
  const shareText = made ? `${made.text}\n\n${made.share_url}` : ''

  return (
    <div role="dialog" aria-modal="true" aria-label={t('sendBlessing')} style={{ position: 'fixed', inset: 0, background: 'rgba(31,24,18,.45)', display: 'flex', alignItems: 'flex-end', justifyContent: 'center', zIndex: 20 }} onClick={onClose}>
      <div className="vj-stack" onClick={(e) => e.stopPropagation()} style={{ width: '100%', maxWidth: 480, background: 'var(--vj-bg-page)', borderRadius: 'var(--vj-radius-lg) var(--vj-radius-lg) 0 0', padding: 'var(--vj-space-3)', paddingBottom: 'max(var(--vj-space-3), env(safe-area-inset-bottom))' }}>
        <Art id="A05" alt="" style={{ width: 120, margin: '0 auto' }} />
        <h2 className="vj-h1">{t('sendBlessing')}</h2>
        {!made ? (
          <>
            <label className="vj-stack-1">
              <span className="vj-label">Kiske liye?</span>
              <input className="vj-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Gupta ji" />
            </label>
            <button className="vj-btn" onClick={make} disabled={busy}>{busy ? '…' : t('sendBlessing')}</button>
          </>
        ) : (
          <>
            <div className="vj-panel vj-panel--raised"><p>&ldquo;{made.text}&rdquo;</p></div>
            {made.audio_url && <audio controls src={made.audio_url} style={{ width: '100%' }} />}
            <a className="vj-btn" href={`https://wa.me/?text=${encodeURIComponent(shareText)}`} target="_blank" rel="noopener">WhatsApp par bhejiye</a>
          </>
        )}
        <button className="vj-btn vj-btn--quiet" onClick={onClose} style={{ fontSize: 'var(--vj-font-size-body)' }}>{t('back')}</button>
      </div>
    </div>
  )
}

export default function Page() {
  return (
    <Suspense>
      <HomeScreen />
    </Suspense>
  )
}
