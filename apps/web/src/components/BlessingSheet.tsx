'use client'
// Make a blessing in Vyasa Ji's voice for someone the person names, then share it on WhatsApp.
// Used from Home and right after a call.
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { BlessingCreated } from '@/lib/types'
import { Art } from './ui'

const OCCASIONS = [
  { value: 'janamdin', label: 'Janamdin' },
  { value: 'tyohar', label: 'Tyohar' },
  { value: '', label: 'Bas yun hi' },
]

export function BlessingSheet({ onClose }: { onClose: () => void }) {
  const { t } = useT()
  const [name, setName] = useState('')
  const [occasion, setOccasion] = useState('')
  const [made, setMade] = useState<BlessingCreated | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // Making takes ~7-15 s (Claude writes it, then Sarvam speaks it). Walk through
  // what is happening so the wait reads as progress, not as a dead button.
  const [step, setStep] = useState(0)
  useEffect(() => {
    if (!busy) return
    const a = setTimeout(() => setStep(1), 3000)
    const b = setTimeout(() => setStep(2), 8000)
    return () => {
      clearTimeout(a)
      clearTimeout(b)
    }
  }, [busy])

  async function make() {
    if (!name.trim()) return setError(t('blessWhoMissing'))
    setError('')
    setStep(0)
    setBusy(true)
    try {
      setMade(await api.createBlessing(name.trim(), occasion || undefined))
    } catch {
      setError(t('blessFailed'))
    } finally {
      setBusy(false)
    }
  }
  const shareText = made ? `${made.text}\n\n${made.share_url}` : ''

  return (
    <div role="dialog" aria-modal="true" aria-label={t('blessTitle')} onClick={onClose}
      style={{ position: 'fixed', inset: 0, background: 'rgba(28,25,22,.45)', display: 'flex', alignItems: 'flex-end', justifyContent: 'center', zIndex: 20 }}>
      <div className="vj-stack" onClick={(e) => e.stopPropagation()}
        style={{ width: '100%', maxWidth: 480, maxHeight: '92dvh', overflowY: 'auto', background: 'var(--vj-bg-page)', borderRadius: 'var(--vj-radius-lg) var(--vj-radius-lg) 0 0', padding: 'var(--vj-space-3)', paddingBottom: 'max(var(--vj-space-3), env(safe-area-inset-bottom))' }}>
        {!busy && <Art id="B02" alt="" style={{ width: 72, margin: '0 auto' }} />}
        {busy ? (
          <div className="vj-making vj-fade-in" role="status" aria-live="polite">
            <div className="vj-making__art"><Art id="B02" alt="" style={{ width: 72 }} /></div>
            <h2 className="vj-h1" style={{ fontSize: 24 }}>{name.trim()} {t('blessMakingFor')}</h2>
            <div className="vj-making__bars" aria-hidden="true"><i /><i /><i /></div>
            <p key={step} className="vj-fade-in" style={{ fontWeight: 800 }}>{t((['blessStep1', 'blessStep2', 'blessStep3'] as const)[step])}</p>
            <div className="vj-making__track" aria-hidden="true"><div className="vj-making__fill" /></div>
            <p className="vj-caption">{t('blessWait')}</p>
          </div>
        ) : !made ? (
          <>
            <h2 className="vj-h1" style={{ fontSize: 26 }}>{t('blessTitle')}</h2>
            <p className="vj-secondary">{t('blessBody')}</p>
            <label className="vj-stack-1">
              <span className="vj-label">{t('blessWho')}</span>
              <input className="vj-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Gupta ji" autoFocus />
            </label>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {OCCASIONS.map((o) => (
                <button key={o.label} className="vj-chip" aria-pressed={occasion === o.value} onClick={() => setOccasion(o.value)}>{o.label}</button>
              ))}
            </div>
            {error && <p role="alert" style={{ fontWeight: 800, color: 'var(--vj-accent)' }}>{error}</p>}
            <button className="vj-btn" onClick={make} disabled={busy}>{t('blessMake')}</button>
          </>
        ) : (
          <>
            <h2 className="vj-h1" style={{ fontSize: 26 }}>{name.trim()} {t('blessReady')}</h2>
            <div className="vj-panel"><p>&ldquo;{made.text}&rdquo;</p></div>
            {made.audio_url && <audio controls src={made.audio_url} style={{ width: '100%' }} />}
            <a className="vj-btn" href={`https://wa.me/?text=${encodeURIComponent(shareText)}`} target="_blank" rel="noopener">{t('blessShare')}</a>
          </>
        )}
        <button className="vj-btn vj-btn--quiet" onClick={onClose}>{t('back')}</button>
      </div>
    </div>
  )
}
