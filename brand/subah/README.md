# Subah: Vyasa Ji identity v1 (draft)

First visual identity for Vyasa Ji. A painted morning: paper, one terracotta sun, ink branches, and an old sage with a tanpura. See `direction.md` for the reasoning.

## Files
| File | What |
|---|---|
| `identity-board-en.html` | The board in English (open in a browser) |
| `identity-board.html` | Same board with Hindi copy |
| `preview.html` | Three app screens (home, call, after-call), layout only |
| `direction.md` | Mood, art brief for the Vyasa Ji illustration, palette, type, risks |
| (tokens) | **Moved to `../design-system/`.** Use `design-system/tokens/dist/tokens.css`. |
| `screenshots/` | Small previews used in the PR |

## For the UI (Varun)
- Use `../design-system/` for tokens and components. Old names map to: `--vj-bg` → `--vj-bg-page`, `--vj-text` → `--vj-text-primary`, `--vj-primary` → `--vj-accent`.
- Body text 20 px minimum, weight 600+, Mukta. Buttons 72 px tall, 20 px radius, one primary per screen.
- Haldi and Kamal are decoration only. Never put text in them.
- Ship subsetted fonts (Devanagari + basic Latin) and one small paper texture, for low-end Android.
- The sage in the boards is a **placeholder study**. Final art is still to be made.

## For the pitch deck (Shubhang)
- 16:9 background Kaagaz `#E8DCC0`, text Syaahi `#1F1812`. Accent Sindoor `#6B1A0B` for one thing per slide.
- Titles in Tiro Devanagari Hindi (or Rozha One), body in Mukta Bold. Minimum 24 pt body in slides.
- One sun (a Sindoor circle) per slide as the only graphic motif; leave at least a third of each slide empty.
- No gradients, shadows or glossy effects.

## Not final
Illustrations are studies, reference images are used for mood only, and the Hindi/English name spelling (Vyasa Ji vs Vyasa Ji) is still open.
