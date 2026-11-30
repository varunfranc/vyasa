'use client'
// Vyasa's still portrait with concentric rings that show the voice, instead of
// animating his face. Pattern from bond-sim's VoiceOrb: a requestAnimationFrame
// loop reads the latest level from a ref (no React re-render per frame), and an
// asymmetric critically-damped spring smooths it: quick to swell when speech
// starts, slow to settle, so the rings read as calm breathing rather than jitter.
import { useEffect, useRef } from 'react'
import { Art } from './ui'

/** Critically-damped spring with a fast attack and a slow release (from bond-sim). */
class AsymSpring {
  value = 0
  private v = 0
  constructor(private attack = 18, private release = 5) {}
  step(target: number, dt: number) {
    const h = Math.min(dt, 1 / 30) // clamp after tab refocus / long frames
    const w = target > this.value ? this.attack : this.release
    this.v += (w * w * (target - this.value) - 2 * w * this.v) * h
    this.value += this.v * h
    return this.value
  }
}

export type Talker = 'vyasa' | 'you' | 'none'

const RINGS = 3

export function VoiceRings({ talker, level }: { talker: Talker; level: number }) {
  const rings = useRef<(HTMLSpanElement | null)[]>([])
  const you = useRef<HTMLSpanElement | null>(null)
  const params = useRef({ talker, level })
  // Keep the latest values for the loop without restarting it (one-frame lag is invisible).
  useEffect(() => {
    params.current = { talker, level }
  })

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const sVyasa = new AsymSpring(16, 4)
    const sYou = new AsymSpring(16, 4)
    let raf = 0
    let prev = performance.now()
    const start = prev

    const frame = (now: number) => {
      const dt = (now - prev) / 1000
      prev = now
      const p = params.current
      const vyasa = sVyasa.step(p.talker === 'vyasa' ? Math.max(0.35, p.level) : 0, dt)
      const me = sYou.step(p.talker === 'you' ? 0.6 : 0, dt)
      const t = (now - start) / 1000

      // Vyasa: rings ripple outward; each ring is a phase of the same wave.
      rings.current.forEach((el, i) => {
        if (!el) return
        const phase = reduce ? 0.5 : ((t * 0.55 + i / RINGS) % 1)
        const scale = 1 + 0.06 + phase * (0.22 + vyasa * 0.18)
        const fade = (1 - phase) * vyasa
        el.style.transform = `scale(${scale.toFixed(3)})`
        el.style.opacity = fade.toFixed(3)
      })
      // You: one soft steady ring, so the person knows they are being heard.
      if (you.current) {
        you.current.style.transform = `scale(${(1.06 + me * 0.05).toFixed(3)})`
        you.current.style.opacity = (me * 0.9).toFixed(3)
      }
      if (!reduce) raf = requestAnimationFrame(frame)
    }
    if (reduce) for (let i = 0; i < 30; i++) frame(start + i * 33)
    else raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [])

  return (
    <div style={{ position: 'relative', width: '100%', aspectRatio: '1 / 1' }}>
      {Array.from({ length: RINGS }, (_, i) => (
        <span
          key={i}
          ref={(el) => { rings.current[i] = el }}
          aria-hidden="true"
          style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: '3px solid var(--vj-accent)', opacity: 0, willChange: 'transform, opacity' }}
        />
      ))}
      <span
        ref={you}
        aria-hidden="true"
        style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: '6px solid var(--vj-color-line-400)', opacity: 0, willChange: 'transform, opacity' }}
      />
      {/* His face stays still; only the rings move. */}
      <Art id="A02" alt="Vyasa Ji" style={{ position: 'relative', width: '100%', height: '100%', borderRadius: '50%' }} />
    </div>
  )
}
