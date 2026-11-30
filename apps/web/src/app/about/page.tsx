'use client'
// What Vyasa Ji understands about the person (never called "memory" to users),
// with "Bhool jaiye" on each item and "Sab bhool jaiye" for everything.
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { Memories } from '@/lib/types'
import { BottomNav } from '@/components/BottomNav'
import { TopBar } from '@/components/ui'

export default function About() {
  const { t } = useT()
  const [m, setM] = useState<Memories | null>(null)
  useEffect(() => {
    api.memories().then(setM).catch(() => {})
  }, [])

  async function forget(id: string) {
    setM((cur) => cur && { groups: cur.groups.map((g) => ({ ...g, items: g.items.filter((i) => i.id !== id) })).filter((g) => g.items.length) })
    await api.forget(id).catch(() => null)
  }
  async function forgetAll() {
    setM({ groups: [] })
    await api.forgetAll().catch(() => null)
  }

  return (
    <main className="vj-screen" style={{ paddingBottom: 0 }}>
      <TopBar back="/home" right={null} />
      <h1 className="vj-h1">{t('aboutTitle')}</h1>
      <p className="vj-secondary">{t('aboutLead')}</p>
      <div className="vj-stack" style={{ gap: 24 }}>
        {m?.groups.map((g) => (
          <section key={g.category} className="vj-stack-1">
            <span className="vj-label">{g.title}</span>
            {g.items.map((it) => (
              <div key={it.id} className="vj-tap" style={{ justifyContent: 'space-between' }}>
                <span style={{ fontWeight: 700, fontSize: 'var(--vj-font-size-body)', minWidth: 0 }}>{it.text}</span>
                <button className="vj-chip" style={{ minHeight: 48, flexShrink: 0, fontSize: 'var(--vj-font-size-caption)' }} onClick={() => forget(it.id)}>{t('forget')}</button>
              </div>
            ))}
          </section>
        ))}
        {m && m.groups.length === 0 && <p className="vj-center vj-body-lg" style={{ fontWeight: 800, marginTop: 24 }}>{t('allForgotten')}</p>}
      </div>
      <div className="vj-grow" />
      <p className="vj-caption vj-center">{t('forgetHint')}</p>
      <button className="vj-btn vj-btn--secondary" onClick={forgetAll}>{t('forgetAll')}</button>
      <div style={{ height: 16 }} />
      <BottomNav />
    </main>
  )
}
