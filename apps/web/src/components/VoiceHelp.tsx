'use client'
// When the browser blocks Vyasa's voice (WhatsApp/Instagram in-app browsers on iOS,
// or no tap yet), show a "Suniye" button that replays the current line inside a tap,
// and in an in-app browser suggest opening the page in Safari / Chrome.
import { useEffect, useState, useSyncExternalStore } from 'react'
import { useT } from '@/lib/i18n'
import { isInAppBrowser, isVoiceBlocked, onVoiceBlocked } from '@/lib/voice'

export function useVoiceBlocked() {
  return useSyncExternalStore(onVoiceBlocked, isVoiceBlocked, () => false)
}

export function VoiceHelp({ onListen }: { onListen: () => void }) {
  const { t } = useT()
  const blocked = useVoiceBlocked()
  const [inApp, setInApp] = useState(false)
  useEffect(() => {
    // Read the user agent after hydration so server and client HTML match.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setInApp(isInAppBrowser())
  }, [])
  if (!blocked && !inApp) return null
  return (
    <div className="vj-notice vj-stack-1" role="note">
      {blocked && (
        <button className="vj-btn vj-btn--secondary" style={{ minHeight: 52, fontSize: 'var(--vj-font-size-body)' }} onClick={onListen}>
          {t('tapToListen')}
        </button>
      )}
      {inApp && <span style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700 }}>{t('openInBrowser')}</span>}
    </div>
  )
}
