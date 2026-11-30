'use client'
// The film's tanpura under the intro, signup and onboarding (Varun, 30 Nov). Same loop the agent
// plays under calls (backend/src/vyasa/agent/music.py). Web Audio, not <audio>.volume, because iPhone
// Safari ignores element volume; the decoded buffer also loops without a gap. Softer while Vyasa Ji
// speaks, nearly silent while the mic records, faded out when the person leaves onboarding.

const SRC = '/audio/tanpura.mp3'
const LEVEL = 0.22
const UNDER_VOICE = 0.08
const UNDER_MIC = 0.02

let ctx: AudioContext | null = null
let gain: GainNode | null = null
let source: AudioBufferSourceNode | null = null
let buffer: Promise<AudioBuffer> | null = null
let wanted = false
let speaking = false
let listening = false

function level() {
  if (!wanted) return 0
  if (listening) return UNDER_MIC
  return speaking ? UNDER_VOICE : LEVEL
}

function apply(seconds = 0.35) {
  if (!ctx || !gain) return
  gain.gain.setTargetAtTime(level(), ctx.currentTime, seconds)
}

/** Call from a tap (browsers only start audio after one). Safe to call repeatedly. */
export async function startMusic() {
  wanted = true
  try {
    // iPhone: Web Audio is "ambient" sound by default, muted by the silent switch, while his voice
    // (an <audio> element) is media. Without this the tanpura was heard only while he spoke.
    try {
      const session = (navigator as unknown as { audioSession?: { type: string } }).audioSession
      if (session) session.type = 'playback'
    } catch {
      /* older browsers: no audioSession */
    }
    if (!ctx) {
      const AC = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
      ctx = new AC()
      gain = ctx.createGain()
      gain.gain.value = 0
      gain.connect(ctx.destination)
      // A phone can suspend or interrupt the context when other audio starts or stops; bring it back.
      ctx.onstatechange = () => {
        if (wanted && ctx && ctx.state !== 'running' && ctx.state !== 'closed') ctx.resume().catch(() => {})
      }
    }
    if (ctx.state === 'suspended') await ctx.resume()
    if (!source) {
      buffer ??= fetch(SRC)
        .then((r) => r.arrayBuffer())
        .then((b) => ctx!.decodeAudioData(b))
      const buf = await buffer
      if (!wanted || source) return
      source = ctx.createBufferSource()
      source.buffer = buf
      source.loop = true
      source.connect(gain!)
      source.start()
    }
    apply(1.2) // gentle fade-in
  } catch {
    /* no music is fine: onboarding works without it */
  }
}

export function stopMusic() {
  wanted = false
  if (!ctx || !source) return
  apply(0.6)
  const s = source
  source = null
  setTimeout(() => {
    try {
      s.stop()
    } catch {
      /* already stopped */
    }
  }, 3000)
}

export const isMusicWanted = () => wanted

export function setMusicSpeaking(on: boolean) {
  speaking = on
  if (wanted && ctx && ctx.state !== 'running' && ctx.state !== 'closed') ctx.resume().catch(() => {})
  apply()
}

export function setMusicListening(on: boolean) {
  listening = on
  apply(0.15)
}
