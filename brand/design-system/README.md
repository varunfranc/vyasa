# Vyasa Ji design system v2.2

Minimal and calm: warm white by day, deep navy by evening, one sindoor accent, two typefaces, one character. Built for Indians over forty on low-cost Android phones.

**Open it:** `python3 -m http.server 4321` from the repo root, then http://localhost:4321/brand/design-system/showcase/

## What's here
| Path | What |
|---|---|
| `tokens/tokens.json` | Source of truth: colour, type, space, radius, motion, budgets. `python3 tokens/build.py` builds `dist/` and fails if any text pair is under its contrast minimum |
| `components/components.css` | Screen, buttons, cards, notice, lists, switches, days, breathing dot. Nothing overlaps text; rows never squash; tested at 320, 360, 412 px |
| `character/vyasji.js` | Vyasa Ji as live SVG: 4 outfits (sindoor, bhagwa, shwet, sardi) and 5 states (resting, greeting, listening, speaking, thinking) with blinking, nodding and a mouth driven by voice level. Also draws the logo mark |
| `assets/` | 8 image slots with drawn defaults in `defaults/`. Drop a final file named by slot ID in `final/`, run `python3 assets/sync.py` |
| `references/` | Two generated paintings used only as a style reference for the illustration. Not product art; do not ship |
| `showcase/index.html` | Living reference: a working prototype of every screen in the backend, the character, logo, user journey, voice and WhatsApp copy with persona notes, colour, a live font switcher, call states, components, assets |

## Principles
1. One thing at a time: one accent, one primary action, one figure.
2. Big and bold: body 20 px or more, weight 600 or more, 7:1 contrast for main text.
3. The screen says what the call is doing: ringing, listening, speaking, thinking, ended.
4. Guardrails stay internal. Never tell people "we don't sell"; just never sell.
5. Light on cheap phones: 80 KB per image, motion off with reduced motion.

## Character
- One illustration, drawn in code. The full scene: morning sun and glow, a soft overhanging branch, mist, a translucent lotus, lotus flowers at his feet follows the painting references in `references/`.
- Full scene on Home and onboarding; portrait on the incoming and in-call screens, where he listens and speaks.
- `VyasJi.mount(el, { outfit, view: 'full' | 'portrait', state })` returns `setState`, `setOutfit`, `setLevel(0..1)`. Hook `setLevel` to the agent's audio level for lip movement.

## Journey (from the backend)
Arrive (forwarded blessing or gift) → sign in by WhatsApp code → five onboarding questions → incoming call ("Uthaiye" / "Thodi der mein", one retry) → call stages (saans, vichaar, baatcheet, aaj, shaam, closing) → after-call → WhatsApp through the day → memories and settings (BAND/SHURU) → day 21. The day-21 screen is not designed yet.

## Type
- **Headings and wordmark: Clash Display** (Fontshare, ITF Free Font License: free for our app, site and logo; files are not redistributed). Pages load it from the Fontshare CSS API; `fonts/local/` is an optional offline copy that git ignores.
- **Body and UI: Anek Devanagari** (Ek Type, OFL): Devanagari and Latin designed together. Clash has no Devanagari, so Hindi in headings falls back to Anek.
- Body 20 px+, weight 600; headings Clash 600.

## Logo
Final: **Face in the sun** (`assets/defaults/A03.svg`, app icons D01/D02). The other five directions are kept in `showcase/logos.html` for the record.

## Open
- Day-21 message and pricing.
- Backend strings still say "Vyas ji"; the brand spelling is now Vyasa Ji.
- Pick one outfit as the default (the switcher is a design tool).
