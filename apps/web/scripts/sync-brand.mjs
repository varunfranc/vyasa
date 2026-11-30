// Copies Ashrut's design system (brand/design-system) into the web app so the
// brand folder stays the single source of truth. Runs before dev and build.
// Final art in assets/final/ wins over placeholders, slot by slot.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const app = resolve(here, '..')
const ds = resolve(app, '../../brand/design-system')

if (!existsSync(ds)) {
  console.warn('[sync-brand] brand/design-system not found, keeping existing copies')
  process.exit(0)
}

const styles = join(app, 'src/styles/brand')
const art = join(app, 'public/art')
mkdirSync(styles, { recursive: true })
mkdirSync(art, { recursive: true })

cpSync(join(ds, 'tokens/dist/tokens.css'), join(styles, 'tokens.css'))
// components.css expects tokens.css next to it via a comment only, so a plain copy works.
cpSync(join(ds, 'components/components.css'), join(styles, 'components.css'))

const manifest = JSON.parse(readFileSync(join(ds, 'assets/manifest.json'), 'utf8'))
const finals = existsSync(join(ds, 'assets/final'))
  ? readdirSync(join(ds, 'assets/final')).filter((f) => /\.(svg|webp|png|jpe?g|avif)$/i.test(f))
  : []
const slots = {}
for (const a of manifest.assets) {
  const final = finals.find((f) => f.split('.')[0] === a.id)
  const src = final ? join(ds, 'assets/final', final) : join(ds, 'assets', a.placeholder)
  const ext = src.split('.').pop()
  cpSync(src, join(art, `${a.id}.${ext}`))
  slots[a.id] = { src: `/art/${a.id}.${ext}`, final: Boolean(final), name: a.name }
}
writeFileSync(join(app, 'src/lib/art-slots.json'), JSON.stringify(slots, null, 2) + '\n')
console.log(`[sync-brand] tokens, components and ${manifest.assets.length} art slots copied (${finals.length} final)`)
