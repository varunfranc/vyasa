import type { Metadata, Viewport } from 'next'
import { Mukta, Tiro_Devanagari_Hindi } from 'next/font/google'
import { Providers } from '@/components/Providers'
import './globals.css'

const mukta = Mukta({ weight: ['600', '700', '800'], subsets: ['devanagari', 'latin'], variable: '--font-mukta', display: 'swap' })
const tiro = Tiro_Devanagari_Hindi({ weight: '400', subsets: ['devanagari', 'latin'], variable: '--font-tiro', display: 'swap' })

export const metadata: Metadata = {
  title: 'Vyas ji',
  description: 'Roz subah, Vyas ji se paanch minute ki baat.',
  applicationName: 'Vyas ji',
}

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: '#E8DCC0',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="hi" className={`${mukta.variable} ${tiro.variable}`}>
      <body className="vj-page">
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}
