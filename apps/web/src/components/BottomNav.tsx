'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useT } from '@/lib/i18n'

export function BottomNav() {
  const { t } = useT()
  const path = usePathname()
  const items = [
    { href: '/home', label: t('navToday'), icon: <circle cx="12" cy="12" r="7" fill="currentColor" /> },
    { href: '/about', label: t('navAbout'), icon: <><circle cx="12" cy="8" r="4" fill="none" stroke="currentColor" strokeWidth="2.2" /><path d="M4 21a8 8 0 0 1 16 0" fill="none" stroke="currentColor" strokeWidth="2.2" /></> },
    { href: '/settings', label: t('navSettings'), icon: <><circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="2.2" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" /></> },
  ]
  return (
    <nav style={{ position: 'sticky', bottom: 0, display: 'flex', borderTop: 'var(--vj-border-thin) solid var(--vj-border-subtle)', background: 'var(--vj-bg-page)', margin: '0 calc(-1 * var(--vj-space-3)) calc(-1 * var(--vj-space-3))', paddingBottom: 'env(safe-area-inset-bottom)' }}>
      {items.map((it) => {
        const on = path === it.href
        return (
          <Link
            key={it.href}
            href={it.href}
            aria-current={on ? 'page' : undefined}
            style={{ flex: 1, minHeight: 64, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 2, textDecoration: 'none', fontSize: 'var(--vj-font-size-caption)', fontWeight: 800, color: on ? 'var(--vj-text-primary)' : 'var(--vj-text-secondary)' }}
          >
            <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">{it.icon}</svg>
            {it.label}
          </Link>
        )
      })}
    </nav>
  )
}
