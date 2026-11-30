'use client'
import { useEffect } from 'react'
import { I18nProvider } from '@/lib/i18n'
import { OnboardingMusic } from './OnboardingMusic'

// Evening skin (Sandhya) from 6 pm to 5 am, per the design system. ?theme=subah|sandhya overrides it.
function useTimeOfDayTheme() {
  useEffect(() => {
    const forced = new URLSearchParams(window.location.search).get('theme')
    const h = new Date().getHours()
    const theme = forced === 'subah' || forced === 'sandhya' ? forced : h >= 18 || h < 5 ? 'sandhya' : 'subah'
    if (theme === 'sandhya') document.documentElement.setAttribute('data-theme', 'sandhya')
    else document.documentElement.removeAttribute('data-theme')
  }, [])
}

export function Providers({ children }: { children: React.ReactNode }) {
  useTimeOfDayTheme()
  return (
    <I18nProvider>
      <OnboardingMusic />
      {children}
    </I18nProvider>
  )
}
