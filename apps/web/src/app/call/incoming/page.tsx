'use client'
// "Vyasa Ji calling". On Android the call_id arrives in the FCM push (?id=...);
// from the web we start a fresh call when the person picks up.
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Suspense, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import { Art } from '@/components/ui'


function Incoming() {
  const { t } = useT()
  const params = useSearchParams()
  const id = params.get('id')
  const first = params.get('first') === '1'
  const [snoozed, setSnoozed] = useState(false)
  const preview = first
    ? 'Namaste. Aaj hamari pehli baat hai. Aaiye, aaram se baithiye.'
    : 'Suprabhat. Kal aap beti se baat karne wale the. Baat hui?'

  return (
    <main className="vj-screen vj-fit" style={{ alignItems: 'center', textAlign: 'center' }}>
      <div className="vj-scroll" style={{ alignItems: 'center', width: '100%' }}>
      <p className="vj-label" style={{ marginTop: 8 }}>{t('morningTalk')}</p>
      <div className="vj-fit-art" style={{ position: 'relative', ['--vj-art-vh' as string]: '30dvh', ['--vj-art-ratio' as string]: '1', marginTop: 8 }}>
        <span aria-hidden="true" style={{ position: 'absolute', inset: '8% 12%', borderRadius: '50%', background: 'var(--vj-accent-tint)', animation: 'vj-ring 2.4s ease-out infinite' }} />
        <div style={{ position: 'relative' }}><Art id="A02" alt="Vyasa Ji" style={{ width: '100%', borderRadius: '50%' }} /></div>
      </div>
      <h1 style={{ fontFamily: 'var(--vj-font-family-display)', fontWeight: 400, fontSize: 'var(--vj-font-size-display)', lineHeight: 1, marginTop: 8 }}>{t('wordmark')}</h1>
      <p className="vj-secondary vj-body-lg" style={{ fontWeight: 700 }}>{t('calling')}</p>
      <div className="vj-panel" style={{ marginTop: 8 }}>
        <p>&ldquo;{preview}&rdquo;</p>
      </div>
      </div>
      <div className="vj-actions" style={{ width: '100%' }}>
      {snoozed && <p style={{ fontWeight: 800 }}>{t('snoozed')}</p>}
      <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', padding: '0 8px' }}>
        <div className="vj-stack-1" style={{ alignItems: 'center' }}>
          <button
            aria-label={t('later')}
            onClick={async () => { if (id) await api.snooze(id).catch(() => null); setSnoozed(true) }}
            style={{ width: 84, height: 84, borderRadius: '50%', border: 'var(--vj-border-thin) solid var(--vj-border-strong)', background: 'transparent', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer' }}
          >
            <svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="13" r="8" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M12 9v4l3 2M4 4l3 2M20 4l-3 2" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          </button>
          <span style={{ fontWeight: 800, fontSize: 'var(--vj-font-size-label)' }}>{t('later')}</span>
        </div>
        <div className="vj-stack-1" style={{ alignItems: 'center' }}>
          <Link
            href={id ? `/call?id=${encodeURIComponent(id)}` : '/call'}
            aria-label={t('answer')}
            style={{ width: 84, height: 84, borderRadius: '50%', background: 'var(--vj-accent)', color: 'var(--vj-on-accent)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
          >
            <svg width="36" height="36" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z" fill="currentColor" /></svg>
          </Link>
          <span style={{ fontWeight: 800, fontSize: 'var(--vj-font-size-label)' }}>{t('answer')}</span>
        </div>
      </div>
      </div>
    </main>
  )
}

export default function Page() {
  return (
    <Suspense>
      <Incoming />
    </Suspense>
  )
}
