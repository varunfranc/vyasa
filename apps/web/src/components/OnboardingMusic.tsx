'use client'
// Plays the tanpura on the splash, intro, signup and onboarding screens; fades it out anywhere else.
// Browsers start audio only after a tap, so the first tap or key press on those screens starts it.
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
    startMusic() // works at once if a tap already unlocked audio
    const kick = () => startMusic()
    document.addEventListener('pointerdown', kick, { passive: true })
    document.addEventListener('keydown', kick)
    return () => {
      document.removeEventListener('pointerdown', kick)
      document.removeEventListener('keydown', kick)
    }
  }, [on])
  return null
}
