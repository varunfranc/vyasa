# Brush and texture system (Subah v2)

Moves Subah from flat vector to **hand-painted**. This replaces the "no gradients, flat only" rule in v1: tonal variation is now allowed, but it must come from *paint* (wash bleeds, dry-brush breakup, pigment pooling), never from a digital gradient.

## 1. The painted look, in one sentence
Gouache and watercolour on handmade cotton paper, with ink linework: visible brush edges, pigment that pools and dries darker at the rim, bristle breakup where the brush ran dry, and paper grain showing through every colour.

## 2. Stroke vocabulary (each becomes a reusable brush or asset)
| Stroke | How it looks | Used for |
|---|---|---|
| **Wet wash** | A broad stroke with soft, feathered edges, a darker rim where it dried, uneven density | Skies, halos, the sun's glow, backgrounds |
| **Dry brush** | Bristle lines, broken edges, paper showing through | Halo petals, beard, grass, shawl folds, gold |
| **Ink contour** | Black-brown line, thick-to-thin, slightly wobbly, lifted at the end | Outlines of Vyas Ji, leaves, hands |
| **Pooled pigment** | A flat colour with a darker edge and a pale centre | Terracotta sun disc, robes |
| **Scumble** | A thin layer of lighter paint dragged over dark, patchy | Cloth, walls, tree bark |
| **Splatter** | Tiny flicks of paint | Pollen, sparks from the diya, stars, energy around the halo |
| **Stamp / block print** | A carved-block print with ink gaps and misregistration | Patterns, borders, share-card motifs |
| **Gold leaf** | Metallic haldi flakes with cracked edges | Halo rim, borders, the blessing moment |
| **Salt / bloom** | Soft blotch from a wet-in-wet bleed | Mist, cloud, lotus petals |

## 3. Textured environments (not flat backdrops)
Every scene has a **ground texture**, a **mid layer** and a **foreground layer**. Never a flat colour.
| Environment | Ground texture | Notes |
|---|---|---|
| Home / dawn | Handmade cotton paper, warm cream, flecks and fibres | The default surface for the app |
| Courtyard | Lime-plaster wall (chuna) with brush-marks and stains, clay-tile floor | For community scenes |
| Temple-bench morning | Sandstone and mossy stone | Park bench ad image |
| Dusk | Indigo wash over paper | Evening skin |
| Linen / cloth | Woven cotton weave, block-print dye | Share cards, stickers |
| Water | Wet-in-wet teal-green wash with gold dry-brush ripples | Ocean and lotus-pond scenes |

Layering rule: **ground** (texture) → **wash** (sky, glow) → **figure** (ink and pigment) → **foreground** (branch, leaves, dry-brush overlay). Each layer is a separate transparent PNG so the UI can add slow parallax and time-of-day colour.

## 4. Palette (unchanged, plus pigment shades)
Keep the 8 pigments (Kaagaz, Ret, Syaahi, Sindoor, Geru, Haldi, Chhaal, Kamal). Allow **tonal shades inside a stroke**: each pigment may vary ±10% in lightness within an artwork. Add two supporting water colours for the ocean assets only: **Samudra teal** `#3F7C78` and **Sea mist** `#BFD6CC`.

## 5. What this means for the UI
- Illustrations are layered **WebP/PNG** art, not vectors. Budget: under 150 KB per layer, under 400 KB per scene, hero lazily loaded.
- Texture overlays are tiled (1024 px) and shared across screens.
- Text and buttons stay on **flat panels** so Hindi stays legible.
- Animation: only slow parallax of layers and a 4 s halo breath.

## 6. Test for "is it painted enough?"
Squint at the image: you should see **edges that are not perfect, colour that is not even, and paper that shows through**. If it could have been made with a vector pen tool in ten minutes, redo it.
