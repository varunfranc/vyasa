import type { Metadata, Viewport } from 'next'
import { Anek_Devanagari } from 'next/font/google'
import { Providers } from '@/components/Providers'
import './globals.css'

// Body and UI: Anek Devanagari (OFL), Devanagari and Latin designed together.
const anek = Anek_Devanagari({ weight: ['500', '600', '700', '800'], subsets: ['devanagari', 'latin'], variable: '--font-anek', display: 'swap' })

export const metadata: Metadata = {
  title: 'Vyasa Ji',
  description: 'Roz subah, Vyasa Ji se paanch minute ki baat.',
  applicationName: 'Vyasa Ji',
  icons: { icon: '/art/D02.svg' },
}

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: '#FBF8F3',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="hi" className={anek.variable}>
      <head>
        {/* Headings and wordmark: Clash Display from Fontshare (ITF Free Font License; files are not redistributed). */}
        <link rel="preconnect" href="https://api.fontshare.com" />
        <link rel="stylesheet" href="https://api.fontshare.com/v2/css?f[]=clash-display@600,700&display=swap" />
      </head>
      <body className="vj-page">
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}
