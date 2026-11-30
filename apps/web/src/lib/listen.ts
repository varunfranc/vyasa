'use client'
// Capture one spoken answer for onboarding.
// Preferred: record with MediaRecorder and transcribe on the backend (Sarvam, the same
// STT as calls) via POST /v1/public/transcribe. Works on iPhone Safari, where the
// browser's own SpeechRecognition often hears nothing after audio has just played.
// Fallback: the browser's SpeechRecognition (when the endpoint is missing or STT is off).
import { setMusicListening } from './music'
import type { Language } from './types'

export type Capture = { stop(): void; cancel(): void }
type Handlers = { onLevel?: (l: number) => void; onText: (t: string) => void; onMiss: () => void }

let endpoint: 'unknown' | 'yes' | 'no' = 'unknown'

/** Is the backend transcriber there? (A body-less POST answers 422 when it exists.) */
export async function probeTranscriber(): Promise<boolean> {
  if (endpoint !== 'unknown') return endpoint === 'yes'
  try {
    const r = await fetch('/api/public/transcribe', { method: 'POST' })
    endpoint = r.status === 404 || r.status === 503 ? 'no' : 'yes'
  } catch {
    endpoint = 'no'
  }
  return endpoint === 'yes'
}

export function browserCanListen() {
  return typeof window !== 'undefined' && ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window)
}
export function canRecord() {
  return typeof window !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined'
}

/** Record until the person pauses (1.4 s of quiet after speaking), then transcribe. */
async function recordAndTranscribe(lang: Language, h: Handlers): Promise<Capture> {
  setMusicListening(true) // keep the tanpura out of the recording
  let stream: MediaStream
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
  } catch (e) {
    setMusicListening(false)
    throw e
  }
  const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((m) => MediaRecorder.isTypeSupported(m)) ?? ''
  const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
  const chunks: Blob[] = []
  rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)

  const AC = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
  const ctx = new AC()
  const an = ctx.createAnalyser()
  an.fftSize = 512
  ctx.createMediaStreamSource(stream).connect(an)
  const buf = new Uint8Array(an.fftSize)
  const started = performance.now()
  let heardAt = 0
  let lastLoud = 0
  let cancelled = false
  let raf = 0

  const cleanup = () => {
    setMusicListening(false)
    cancelAnimationFrame(raf)
    stream.getTracks().forEach((t) => t.stop())
    ctx.close().catch(() => {})
  }
  const loop = () => {
    an.getByteTimeDomainData(buf)
    let sum = 0
    for (const v of buf) sum += ((v - 128) / 128) ** 2
    const level = Math.min(1, Math.sqrt(sum / buf.length) * 6)
    h.onLevel?.(level)
    const now = performance.now()
    if (level > 0.12) {
      if (!heardAt) heardAt = now
      lastLoud = now
    }
    const quietAfterSpeech = heardAt && now - lastLoud > 1400
    const nothingSaid = !heardAt && now - started > 7000
    const tooLong = now - started > 15000
    if (quietAfterSpeech || nothingSaid || tooLong) {
      if (rec.state === 'recording') rec.stop()
      return
    }
    raf = requestAnimationFrame(loop)
  }

  rec.onstop = async () => {
    cleanup()
    if (cancelled) return
    if (!heardAt) return h.onMiss()
    try {
      const form = new FormData()
      form.append('file', new Blob(chunks, { type: rec.mimeType || 'audio/webm' }), 'answer')
      form.append('language', lang)
      const r = await fetch('/api/public/transcribe', { method: 'POST', body: form })
      if (r.status === 404 || r.status === 503) endpoint = 'no'
      if (!r.ok) throw new Error(String(r.status))
      const text = ((await r.json()) as { text?: string }).text?.trim() ?? ''
      if (text) h.onText(text)
      else h.onMiss()
    } catch {
      h.onMiss()
    }
  }
  rec.start()
  raf = requestAnimationFrame(loop)
  return {
    stop: () => rec.state === 'recording' && rec.stop(),
    cancel: () => {
      cancelled = true
      if (rec.state === 'recording') rec.stop()
      else cleanup()
    },
  }
}

type RecResult = { 0: { transcript: string }; isFinal: boolean }
type Rec = {
  lang: string; interimResults: boolean; maxAlternatives: number; continuous: boolean
  start(): void; stop(): void; abort(): void
  onresult: ((e: { results: ArrayLike<RecResult> }) => void) | null
  onend: (() => void) | null; onerror: (() => void) | null
}

/** The browser's recognizer. Starts after a short pause so iOS can release the speaker. */
function browserRecognize(lang: Language, h: Handlers & { onInterim?: (t: string) => void }): Promise<Capture> {
  return new Promise((resolve) => {
    const W = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec }
    const Ctor = (W.SpeechRecognition ?? W.webkitSpeechRecognition)!
    const r = new Ctor()
    r.lang = lang === 'en' ? 'en-IN' : 'hi-IN'
    r.interimResults = true
    r.continuous = false
    r.maxAlternatives = 1
    let latest = ''
    let done = false
    const finish = (text: string) => {
      if (done) return
      done = true
      if (text) h.onText(text)
      else h.onMiss()
    }
    r.onresult = (e) => {
      let text = ''
      for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript
      latest = text.trim()
      h.onInterim?.(latest)
      if (e.results[e.results.length - 1].isFinal) finish(latest)
    }
    r.onend = () => finish(latest)
    r.onerror = () => finish(latest)
    setTimeout(() => {
      try {
        r.start()
      } catch {
        finish('')
      }
    }, 350)
    resolve({ stop: () => r.stop(), cancel: () => { done = true; r.abort() } })
  })
}

/** Listen for one answer, the best way this phone allows. */
export async function listenOnce(lang: Language, h: Handlers & { onInterim?: (t: string) => void }): Promise<Capture> {
  if (canRecord() && (await probeTranscriber())) {
    try {
      return await recordAndTranscribe(lang, h)
    } catch {
      /* mic permission refused or recorder failed: try the browser recognizer */
    }
  }
  if (browserCanListen()) return browserRecognize(lang, h)
  h.onMiss()
  return { stop() {}, cancel() {} }
}
