'use client'
// Blessing landing: opens straight to the note (one big tap to play, browsers
// block autoplay). The CTA starts signup with ref=slug so we know who brought them.
import Link from 'next/link'
import { use, useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import { useT } from '@/lib/i18n'
import type { Language, PublicBlessing } from '@/lib/types'
import { Art, StatusChips, Wordmark } from '@/components/ui'

export default function BlessingPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params)
  const { t, lang, setLang } = useT()
  const [b, setB] = useState<PublicBlessing | null>(null)
  const [playing, setPlaying] = useState(false)
  const audio = useRef<HTMLAudioElement>(null)

  useEffect(() => {
    api.publicBlessing(slug).then(setB).catch(() => {})
  }, [slug])

  function toggle() {
    const a = audio.current
    if (a && b?.audio_url) {
      if (a.paused) a.play().catch(() => {})
      else a.pause()
      return
    }
    // No audio (demo): read it with the phone's voice.
    try {
      if (playing) { speechSynthesis.cancel(); setPlaying(false); return }
      const u = new SpeechSynthesisUtterance(b?.text ?? '')
      u.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
      u.rate = 0.85
      u.onend = () => setPlaying(false)
      speechSynthesis.speak(u)
      setPlaying(true)
    } catch { /* ignore */ }
  }

  return (
    <main className="vj-screen vj-fit">
      <div className="vj-scroll">
      <div className="vj-row-between" style={{ minHeight: 48 }}>
        <Wordmark size={32} />
        <div style={{ display: 'flex', gap: 2, background: 'var(--vj-bg-sunken)', borderRadius: 999, padding: 4 }}>
          {([['hinglish', 'Hinglish'], ['hindi', 'हिंदी'], ['en', 'EN']] as [Language, string][]).map(([id, label]) => (
            <button key={id} onClick={() => setLang(id)} aria-pressed={lang === id} style={{ minWidth: 44, height: 40, borderRadius: 999, border: 0, padding: '0 10px', whiteSpace: 'nowrap', fontWeight: 800, fontSize: 'var(--vj-font-size-caption)', cursor: 'pointer', background: lang === id ? 'var(--vj-text-primary)' : 'transparent', color: lang === id ? 'var(--vj-bg-page)' : 'var(--vj-text-primary)' }}>{label}</button>
          ))}
        </div>
      </div>

      <Art id="B02" alt="" style={{ width: 'min(22%, 88px)', margin: '0 auto' }} />
      <p className="vj-label vj-center">{b ? `${b.recipient_name}, ${t('blessingFor')}` : ''}</p>
      <h1 className="vj-title vj-center" style={{ fontSize: 24 }}>{b ? `${b.sender_name} ${t('blessingSent')}` : ''}</h1>

      <section className="vj-panel vj-panel--raised vj-stack">
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <button onClick={toggle} aria-label={t('listen')} style={{ width: 64, height: 64, borderRadius: '50%', border: 0, background: 'var(--vj-text-primary)', color: 'var(--vj-bg-page)', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', flexShrink: 0 }}>
            {playing ? (
              <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" /><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" /></svg>
            ) : (
              <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" fill="currentColor" /></svg>
            )}
          </button>
          <div style={{ flex: 1, display: 'flex', gap: 3, alignItems: 'center', height: 40 }} aria-hidden="true">
            {[10, 18, 26, 14, 32, 22, 12, 28, 36, 20, 14, 30, 24, 16, 34, 26, 12, 22].map((h, i) => (
              <span key={i} style={{ width: 4, height: h, borderRadius: 2, background: 'var(--vj-text-primary)', opacity: playing ? 1 : 0.4, animation: playing ? `vj-talk 1.1s ease-in-out ${i * 0.07}s infinite` : 'none' }} />
            ))}
          </div>
          <span className="vj-caption">0:{String(b?.audio_seconds ?? 0).padStart(2, '0')}</span>
        </div>
        <p>&ldquo;{b?.text}&rdquo;</p>
        {b?.audio_url && <audio ref={audio} src={b.audio_url} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} preload="none" />}
      </section>

      </div>
      <div className="vj-actions">
      <StatusChips />
      <Link href={`/signup?ref=${encodeURIComponent(slug)}`} className="vj-btn">{t('wantCall')}</Link>
      <Link href="/gift" className="vj-btn vj-btn--quiet" style={{ fontSize: 'var(--vj-font-size-body)' }}>{t('sendToParents')}</Link>
      <p className="vj-caption vj-center">{t('trust')}</p>
      </div>
    </main>
  )
}
