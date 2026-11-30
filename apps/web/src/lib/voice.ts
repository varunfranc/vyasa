'use client'
// Vyasa's voice for lines spoken outside a call (intro, onboarding, demo call).
// First choice: POST /v1/public/speak renders the line in Vyasa's Sarvam voice
// (cached per line on the server; a new line takes 2-4 s, repeats are instant).
// Fallback: the phone's own Hindi voice.
//
// The flow never waits on audio: a line counts as done when it ends, errors, is
// blocked, or runs past its length + 2 s. In-app browsers (WhatsApp, Instagram) on
// iOS block audio without a tap; then we mark the voice "blocked" so screens can
// show a "Suniye" button, and the conversation carries on in text.
import { setMusicSpeaking } from './music'
import type { Language } from './types'

let current: HTMLAudioElement | null = null
let run = 0 // bumps on every new utterance so a stale sequence stops
const urls = new Map<string, Promise<{ url: string; seconds: number }>>()

// "Blocked" = the browser refused to play without a tap. Screens subscribe to show "Suniye".
let blocked = false
const blockedListeners = new Set<(b: boolean) => void>()
function setBlocked(b: boolean) {
  if (blocked === b) return
  blocked = b
  blockedListeners.forEach((fn) => fn(b))
}
export const isVoiceBlocked = () => blocked
export function onVoiceBlocked(fn: (b: boolean) => void) {
  blockedListeners.add(fn)
  return () => {
    blockedListeners.delete(fn)
  }
}

/** WhatsApp / Instagram / Facebook in-app browsers: audio and mic are unreliable there. */
export function isInAppBrowser() {
  return typeof navigator !== 'undefined' && /WhatsApp|FBAN|FBAV|Instagram/i.test(navigator.userAgent)
}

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

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
/** Resolve when `p` settles or after `ms`, whichever comes first. */
const within = (p: Promise<unknown>, ms: number) => Promise.race([p.catch(() => {}), sleep(ms)])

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
function audioFor(text: string, lang: Language) {
  const key = `${lang}|${text}`
  let p = urls.get(key)
  if (!p) {
    p = fetch('/api/public/speak', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text, language: lang }),
    }).then(async (res) => {
      if (!res.ok) throw new Error(String(res.status))
      const j = (await res.json()) as { audio_url: string; audio_seconds?: number }
      return { url: j.audio_url, seconds: j.audio_seconds ?? 0 }
    })
    p.catch(() => urls.delete(key)) // let a later play retry, or fall back
    urls.set(key, p)
  }
  return p
}

/** Warm the server cache for lines the person is about to hear. */
export function prefetchLines(texts: string[], lang: Language) {
  for (const t of texts) if (t && t.length <= 300) audioFor(t, lang).catch(() => {})
}

// Rough speaking time for a line at Vyasa's slow pace, when the server doesn't say.
const estimate = (text: string) => Math.max(3, text.length / 12)

async function playOne(text: string, lang: Language, myRun: number): Promise<void> {
  setMusicSpeaking(true) // the tanpura steps back while he talks
  try {
    await sayOne(text, lang, myRun)
  } finally {
    setMusicSpeaking(false)
  }
}

async function sayOne(text: string, lang: Language, myRun: number): Promise<void> {
  let seconds = 0
  try {
    if (text.length > 300) throw new Error('too long')
    // A new line takes 2-4 s to render; past 6 s, give up and use the phone's voice.
    const a0 = await Promise.race([
      audioFor(text, lang),
      sleep(6000).then(() => {
        throw new Error('slow')
      }),
    ])
    seconds = a0.seconds
    if (myRun !== run) return
    const a = new Audio(a0.url)
    current = a
    const ended = new Promise<void>((resolve) => {
      a.onended = () => resolve()
      a.onerror = () => resolve()
    })
    try {
      await a.play()
      setBlocked(false)
    } catch {
      setBlocked(true) // needs a tap: carry on in text, offer "Suniye"
      return
    }
    await within(ended, ((seconds || estimate(text)) + 2) * 1000)
  } catch {
    if (myRun !== run) return
    // No server voice: try the phone's voice, but never wait longer than the line would take.
    await within(browserVoice(text, lang), (estimate(text) + 2) * 1000)
  }
}

/**
 * Say several lines in order with a calm pause between them, the way an elder
 * answers first and only then asks the next thing. onDone always runs (unless a
 * newer utterance replaced this one), even if audio is blocked or fails.
 */
export async function speakLines(lines: string[], lang: Language, opts: { gapMs?: number; onDone?: () => void } = {}) {
  stopVoice()
  const myRun = run
  const parts = lines.filter(Boolean)
  for (let i = 0; i < parts.length; i++) {
    if (myRun !== run) return
    await playOne(parts[i], lang, myRun)
    if (i < parts.length - 1 && !blocked) await sleep(opts.gapMs ?? 900)
  }
  if (myRun === run) opts.onDone?.()
}

/** Speak one line. Call from a tap where possible: browsers only allow audio after one. */
export function speakLine(text: string, lang: Language, onEnd?: () => void) {
  return speakLines([text], lang, { onDone: onEnd })
}
