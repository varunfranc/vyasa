'use client'
// Small shared pieces built only from brand tokens and components.css.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import slots from '@/lib/art-slots.json'
import { api, isDemo, onDemoChange } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { Status } from '@/lib/types'

type SlotId = keyof typeof slots

/** An image slot from brand/design-system (drawn default until final art lands). */
export function Art({ id, alt, className, style }: { id: SlotId; alt: string; className?: string; style?: React.CSSProperties }) {
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={slots[id].src} alt={alt} className={`vj-img ${className ?? ''}`} style={style} draggable={false} />
}

/** The logo: "Face in the sun" mark plus the name in Clash Display. */
export function Wordmark({ size = 36 }: { size?: number }) {
  const { t } = useT()
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      <Art id="A03" alt="" style={{ width: size, height: size }} />
      <span className="vj-wordmark">{t('wordmark')}</span>
    </span>
  )
}

export function BackIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function TopBar({ back, right, wordmark = false }: { back?: string; right?: React.ReactNode; wordmark?: boolean }) {
  const { t } = useT()
  return (
    <div className="vj-row-between" style={{ minHeight: 56 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        {back && (
          <Link href={back} className="vj-iconbtn" aria-label={t('back')}>
            <BackIcon />
          </Link>
        )}
        {wordmark && <Wordmark />}
      </div>
      {right}
    </div>
  )
}

export function MicOffIcon({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <rect x="9" y="3" width="6" height="12" rx="3" fill="currentColor" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3M3 3l18 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}

export function MicIcon({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <rect x="9" y="3" width="6" height="12" rx="3" fill="currentColor" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}

export function Check() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/** Shows "key not set" chips and a demo-mode note, so judges know what runs live. */
export function StatusChips() {
  const { t } = useT()
  const [status, setStatus] = useState<Status | null>(null)
  const [demo, setDemoState] = useState(isDemo())
  useEffect(() => {
    api.status().then(setStatus).catch(() => {})
    return onDemoChange(setDemoState)
  }, [])
  if (!status) return null
  const missing = (Object.keys(status) as (keyof Status)[]).filter((k) => !status[k])
  if (!demo && missing.length === 0) return null
  const names: Record<keyof Status, string> = { llm: 'LLM', stt: 'STT', tts: 'Voice', whatsapp: 'WhatsApp', livekit: 'LiveKit' }
  // One compact line, so it never pushes the main button off a small screen.
  const text = demo ? t('demoMode') : `${missing.map((k) => names[k]).join(', ')}: ${t('keyNotSet')}`
  return (
    <div className="vj-status" role="note">
      <span>{text}</span>
    </div>
  )
}
