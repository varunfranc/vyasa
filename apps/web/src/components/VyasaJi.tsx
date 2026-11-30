'use client'
// Vyasa Ji, drawn live by Ashrut's character script (brand/design-system/character/vyasji.js).
// Full scene on Home and onboarding; portrait on the call screens, where he listens and speaks.
import { useEffect, useRef } from 'react'

export type VjState = 'resting' | 'listening' | 'speaking' | 'thinking' | 'greeting'
type View = 'full' | 'scene' | 'portrait'
type Controller = { setState(s: VjState): void; setLevel(l: number): void }
type Api = { mount(el: HTMLElement, opts: { view: View; state: VjState; outfit: string }): Controller }

// Width / height of each view's viewBox, so the box is sized before the drawing lands.
const RATIO: Record<View, string> = { full: '600 / 680', scene: '552 / 596', portrait: '1 / 1' }

/** Default outfit until Ashrut picks one (README "Open": pick one outfit). */
export const DEFAULT_OUTFIT = 'sindoor'

export function VyasaJi({
  view = 'full',
  state = 'resting',
  level,
  outfit = DEFAULT_OUTFIT,
  style,
}: {
  view?: View
  state?: VjState
  level?: number
  outfit?: string
  style?: React.CSSProperties
}) {
  const el = useRef<HTMLDivElement>(null)
  const ctl = useRef<Controller | null>(null)
  const initial = useRef({ view, state, outfit })

  useEffect(() => {
    let cancelled = false
    import('@/lib/vendor/vyasji.js').then((m) => {
      const api = ((m as { default?: Api }).default ?? m) as Api
      if (cancelled || !el.current) return
      ctl.current = api.mount(el.current, initial.current)
      // Let the drawing scale to the box.
      const svg = el.current.querySelector('svg')
      if (svg) {
        svg.setAttribute('width', '100%')
        svg.setAttribute('height', '100%')
      }
    })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    ctl.current?.setState(state)
  }, [state])
  useEffect(() => {
    if (state === 'speaking' && level !== undefined) ctl.current?.setLevel(level)
  }, [level, state])

  // The full scene sits in an arched window (a jharokha) with a hairline, not a bare square.
  const frame: React.CSSProperties = view === 'portrait'
    ? {}
    : { borderRadius: '50% 50% 20px 20px / 30% 30% 20px 20px', overflow: 'hidden', border: 'var(--vj-border-thin) solid var(--vj-border-subtle)', background: 'var(--vj-bg-surface)' }
  return <div ref={el} role="img" aria-label="Vyasa Ji" style={{ width: '100%', aspectRatio: RATIO[view], ...frame, ...style }} />
}
