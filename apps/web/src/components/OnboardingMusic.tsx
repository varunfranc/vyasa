'use client'
// Plays the tanpura on the splash, intro, signup and onboarding screens; fades it out anywhere else.
// It is started on load; browsers that need a tap first get it from the first tap after the splash
// (the intro's "Suniye" also starts it).
import { usePathname } from 'next/navigation'
import { useEffect } from 'react'
import { startMusic, stopMusic } from '@/lib/music'

const ONBOARDING = /^\/($|intro|signup|onboarding)/

export function OnboardingMusic() {
  const path = usePathname() ?? ''
  const on = ONBOARDING.test(path)
  useEffect(() => {
    if (!on) {
      stopMusic()
      return
    }
    startMusic() // on load: plays at once wherever the browser already allows sound
    // Not from a tap on the splash (Varun, 30 Nov): there a tap only moves on.
    if (path === '/') return
    const kick = () => startMusic()
    document.addEventListener('pointerdown', kick, { passive: true })
    document.addEventListener('keydown', kick)
    return () => {
      document.removeEventListener('pointerdown', kick)
      document.removeEventListener('keydown', kick)
    }
  }, [on, path])
  return null
}
