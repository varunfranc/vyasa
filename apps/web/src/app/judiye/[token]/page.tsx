'use client'
// Opened from the link in Vyasa Ji's WhatsApp sign-in message, usually on the phone
// and with no earlier session. Confirms the token, stores the session, moves on.
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { use, useEffect, useRef, useState } from 'react'
import { api, setToken } from '@/lib/api'
import { useT } from '@/lib/i18n'
import { Art } from '@/components/ui'

export default function Judiye({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params)
  const { t } = useT()
  const router = useRouter()
  const [failed, setFailed] = useState(false)
  const ran = useRef(false)

  useEffect(() => {
    if (ran.current) return // confirm once, even under StrictMode's double effects
    ran.current = true
    api
      .authConfirm(token)
      .then((r) => {
        if (r.status !== 'verified' || !r.token) throw new Error(r.status)
        setToken(r.token)
        router.replace(r.needs_onboarding === false ? '/home' : '/onboarding')
      })
      .catch(() => setFailed(true))
  }, [token, router])

  return (
    <main className="vj-screen vj-fit" style={{ alignItems: 'center', textAlign: 'center' }}>
      <div className="vj-scroll" style={{ alignItems: 'center', justifyContent: 'center', width: '100%' }}>
        <Art id="A03" alt="" style={{ width: 96, height: 96 }} />
        <h1 className="vj-h1">{failed ? t('linkExpired') : t('joining')}</h1>
      </div>
      {failed && (
        <div className="vj-actions" style={{ width: '100%' }}>
          <Link href="/signup" className="vj-btn">{t('signupTitle')}</Link>
        </div>
      )}
    </main>
  )
}
