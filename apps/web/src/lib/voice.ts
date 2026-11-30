'use client'
// Vyas's voice for lines spoken outside a call (intro, onboarding).
// First choice: the backend renders the line in Vyas's Sarvam voice (cached per line).
// Fallback: the phone's own Hindi voice, so the app is never silent.
import type { Language } from './types'

let current: HTMLAudioElement | null = null
const cache = new Map<string, string>()

export function stopVoice() {
  current?.pause()
  current = null
  try {
    speechSynthesis.cancel()
  } catch {
    /* no speech engine */
  }
}

function browserVoice(text: string, lang: Language, onEnd?: () => void) {
  try {
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
    u.rate = 0.85
    const v = speechSynthesis.getVoices().find((x) => x.lang === u.lang)
    if (v) u.voice = v
    if (onEnd) u.onend = onEnd
    speechSynthesis.cancel()
    speechSynthesis.speak(u)
  } catch {
    onEnd?.()
  }
}

/** Speak a line. Call from a tap where possible: browsers only allow audio after one. */
export async function speakLine(text: string, lang: Language, onEnd?: () => void) {
  stopVoice()
  const key = `${lang}|${text}`
  try {
    let url = cache.get(key)
    if (!url) {
      const res = await fetch('/api/public/speak', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ text, language: lang }),
      })
      if (!res.ok) throw new Error(String(res.status))
      url = ((await res.json()) as { audio_url: string }).audio_url
      cache.set(key, url)
    }
    const a = new Audio(url)
    current = a
    if (onEnd) a.onended = onEnd
    await a.play()
  } catch {
    browserVoice(text, lang, onEnd)
  }
}
