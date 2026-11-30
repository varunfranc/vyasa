'use client'
// Vyas's voice for lines spoken outside a call (intro, onboarding).
// First choice: POST /v1/public/speak renders the line in Vyas's Sarvam voice
// (cached per line on the server; a new line takes 2-4 s, repeats are instant).
// Fallback: the phone's own Hindi voice, so the app is never silent.
import type { Language } from './types'

let current: HTMLAudioElement | null = null
const urls = new Map<string, Promise<string>>()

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

/** Audio URL for a line, deduplicated so a prefetch and a play share one request. */
function audioUrl(text: string, lang: Language): Promise<string> {
  const key = `${lang}|${text}`
  let p = urls.get(key)
  if (!p) {
    p = fetch('/api/public/speak', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text, language: lang }),
    }).then(async (res) => {
      if (!res.ok) throw new Error(String(res.status))
      return ((await res.json()) as { audio_url: string }).audio_url
    })
    p.catch(() => urls.delete(key)) // let a later play retry, or fall back
    urls.set(key, p)
  }
  return p
}

/** Warm the server cache for lines the person is about to hear. */
export function prefetchLines(texts: string[], lang: Language) {
  for (const t of texts) if (t && t.length <= 300) audioUrl(t, lang).catch(() => {})
}

/** Speak a line. Call from a tap where possible: browsers only allow audio after one. */
export async function speakLine(text: string, lang: Language, onEnd?: () => void) {
  stopVoice()
  try {
    if (text.length > 300) throw new Error('too long')
    const a = new Audio(await audioUrl(text, lang))
    current = a
    if (onEnd) a.onended = onEnd
    await a.play()
  } catch {
    browserVoice(text, lang, onEnd)
  }
}
