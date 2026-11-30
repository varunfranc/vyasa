'use client'
// Settings: call time and days, language, and what goes into "Aaj ka din".
// Every change is saved straight away with PATCH /v1/me/settings.
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { Language, Me, Settings } from '@/lib/types'
import { BottomNav } from '@/components/BottomNav'
import { TopBar } from '@/components/ui'

const DAYS = [['Ra', 'Ravivaar'], ['So', 'Somvaar'], ['Ma', 'Mangalvaar'], ['Bu', 'Budhvaar'], ['Gu', 'Guruvaar'], ['Shu', 'Shukravaar'], ['Sha', 'Shanivaar']]
const TIMES = ['05:30', '06:00', '06:30', '07:00', '07:30', '08:00']

export default function SettingsPage() {
  const { t, lang, setLang } = useT()
  const [me, setMe] = useState<Me | null>(null)
  useEffect(() => {
    api.me().then(setMe).catch(() => {})
  }, [])

  function update(s: Settings) {
    setMe((cur) => (cur ? { ...cur, ...s } : cur))
    api.settings(s).catch(() => null)
  }
  function pickLang(l: Language) {
    setLang(l)
    update({ language: l })
  }

  const toggles: [keyof Pick<Me, 'include_tithi' | 'include_rahu_kaal' | 'include_reminders' | 'include_food' | 'include_faith'>, string][] = [
    ['include_tithi', t('optTithi')],
    ['include_rahu_kaal', t('optRahu')],
    ['include_reminders', t('optRem')],
    ['include_food', t('optFood')],
    ['include_faith', t('optFaith')],
  ]

  return (
    <main className="vj-screen" style={{ paddingBottom: 0 }}>
      <TopBar back="/home" />
      <h1 className="vj-h1">{t('settingsTitle')}</h1>
      {me && (
        <>
          <section className="vj-panel vj-stack">
            <span className="vj-label">{t('callTime')}</span>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8 }}>
              {TIMES.map((tm) => (
                <button key={tm} className="vj-chip" aria-pressed={me.call_time?.slice(0, 5) === tm} onClick={() => update({ call_time: tm })}>{tm.replace(/^0/, '')}</button>
              ))}
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 6 }}>
              {DAYS.map(([s, full], i) => (
                <button
                  key={full}
                  className="vj-chip"
                  style={{ padding: 0, fontSize: 'var(--vj-font-size-caption)' }}
                  aria-pressed={me.days[i]}
                  aria-label={full}
                  onClick={() => update({ days: me.days.map((d, j) => (j === i ? !d : d)) })}
                >
                  {s}
                </button>
              ))}
            </div>
          </section>

          <section className="vj-panel vj-stack">
            <span className="vj-label">{t('language')}</span>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8 }}>
              {([['hinglish', 'Hinglish'], ['hindi', 'हिंदी'], ['en', 'English']] as [Language, string][]).map(([id, label]) => (
                <button key={id} className="vj-chip" aria-pressed={lang === id} onClick={() => pickLang(id)}>{label}</button>
              ))}
            </div>
            <p style={{ fontSize: 'var(--vj-font-size-label)', fontWeight: 700 }}>{t('langNote')}</p>
          </section>

          <section className="vj-panel vj-stack-1">
            <span className="vj-label">{t('tellMe')}</span>
            {toggles.map(([k, label]) => (
              <button
                key={k}
                role="switch"
                aria-checked={me[k]}
                onClick={() => update({ [k]: !me[k] })}
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', minHeight: 56, background: 'none', border: 0, padding: 0, cursor: 'pointer', textAlign: 'left', fontSize: 'var(--vj-font-size-body)', fontWeight: 800 }}
              >
                <span>{label}</span>
                <span className="vj-toggle" data-on={me[k]}><span /></span>
              </button>
            ))}
          </section>
        </>
      )}
      <div className="vj-grow" />
      <BottomNav />
    </main>
  )
}
