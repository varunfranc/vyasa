'use client'
// Vyasa's voice for lines spoken outside a call (intro, onboarding).
// First choice: POST /v1/public/speak renders the line in Vyasa's Sarvam voice
// (cached per line on the server; a new line takes 2-4 s, repeats are instant).
// Fallback: the phone's own Hindi voice, so the app is never silent.
import type { Language } from './types'

let current: HTMLAudioElement | null = null
let run = 0 // bumps on every new utterance so a stale sequence stops
const urls = new Map<string, Promise<string>>()

export function stopVoice() {
  run++
  current?.pause()
  current = null
  try {
    speechSynthesis.cancel()
  } catch {
    /* no speech engine */
  }
}

function browserVoice(text: string, lang: Language): Promise<void> {
  return new Promise((resolve) => {
    try {
      const u = new SpeechSynthesisUtterance(text)
      u.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
      u.rate = 0.85
      const v = speechSynthesis.getVoices().find((x) => x.lang === u.lang)
      if (v) u.voice = v
      u.onend = () => resolve()
      u.onerror = () => resolve()
      speechSynthesis.speak(u)
    } catch {
      resolve()
    }
  })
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

async function playOne(text: string, lang: Language, myRun: number): Promise<void> {
  try {
    if (text.length > 300) throw new Error('too long')
    const url = await audioUrl(text, lang)
    if (myRun !== run) return
    const a = new Audio(url)
    current = a
    await new Promise<void>((resolve, reject) => {
      a.onended = () => resolve()
      a.onerror = () => reject(new Error('audio'))
      a.play().catch(reject)
    })
  } catch {
    if (myRun === run) await browserVoice(text, lang)
  }
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

/**
 * Say several lines in order with a calm pause between them, the way an elder
 * answers first and only then asks the next thing. onDone runs after the last line.
 */
export async function speakLines(lines: string[], lang: Language, opts: { gapMs?: number; onDone?: () => void } = {}) {
  stopVoice()
  const myRun = run
  const parts = lines.filter(Boolean)
  for (let i = 0; i < parts.length; i++) {
    if (myRun !== run) return
    await playOne(parts[i], lang, myRun)
    if (i < parts.length - 1) await sleep(opts.gapMs ?? 900)
  }
  if (myRun === run) opts.onDone?.()
}

/** Speak one line. Call from a tap where possible: browsers only allow audio after one. */
export function speakLine(text: string, lang: Language, onEnd?: () => void) {
  return speakLines([text], lang, { onDone: onEnd })
}
