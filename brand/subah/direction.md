# Direction 01: Subah (सुबह) — "the morning has been kept for you"

**Source mood:** the terracotta sun with an ink branch, the haloed figure on textured paper, the golden lotus rays, the pale lotus pond. Hand-painted, mineral pigments, paper grain, one calm focal point and a lot of quiet space.

## The idea
Every screen is one painted morning: a single round sun (the halo), one hand-drawn branch or leaf, a lot of unpainted paper. Vyasa Ji himself is the hero illustration: a sage seated under a peepal tree, tanpura resting on his knee, eyes soft, mid-music. When you open the app he is already playing. He looks up when you arrive.

## Vyasa Ji, the illustration (art brief)
- **Who:** a Vedic rishi in his late 60s. White hair and beard, kind lined face, a plain saffron-ochre dhoti and shawl, rudraksha mala, a simple tilak. *Not* the Buddha iconography in the references (ushnisha curls, monk's robe, mudra): Vyasa Ji is a Hindu sage and must read as one.
- **Instrument:** tanpura or veena resting across his lap, drawn with real proportions. The instrument is the mood: he is making music, not waiting for you.
- **Pose:** seated, relaxed, slight smile, eyes half-closed. Never staring into the camera.
- **Halo:** a soft sun disc behind the head in gold/terracotta. It doubles as the brand mark and the "call in progress" indicator.
- **Style:** flat gouache and watercolour wash with visible paper grain, loose ink linework, no gradients, no gloss, no 3D. Slightly rough edges on the sun disc as in the reference.
- **Delivery:** vector SVG plus a 2-3 colour raster texture, so it stays sharp and light on very low-end phones.
- **Rights:** original art only. Do not trace the reference images.

## Palette
| Token | Hex | Use | Contrast |
|---|---|---|---|
| Paper | `#E8DCC0` | main background | base |
| Sand | `#CDBD9E` | cards, dividers | ink on sand 9.5:1 |
| Ink | `#1F1812` | text, linework | 12.9:1 on paper |
| Sun (terracotta) | `#6B1A0B` | primary button, sun disc | 8.7:1 with paper text |
| Ochre | `#8A5420` | secondary accent, icons | 4.6:1, large text only |
| Halo gold | `#E3B964` | halo, highlights | decoration only |
| Peepal | `#5A4B3A` | secondary text | high |
| Lotus (single use) | `#B5536A` | success / blessing accent | decoration only |

Rules: one sun per screen. Text is always ink or sun on paper/sand. Gold and lotus are never used for text.

## Type (Hindi first)
- **UI and body:** a heavy Devanagari sans. Suggested **Mukta** 600/700 or **Hind** 600/700 (both have matched Latin), fallback Noto Sans Devanagari. Body 20 px minimum, key lines 26-32 px, **never light or regular weight**.
- **Display and thought of the day:** one warm serif used rarely: **Tiro Devanagari Hindi** or **Rozha One**. Wordmark only plus the daily thought.
- Wordmark: व्यास जी in a hand-lettered feel, with the halo sitting above the matra line like a rising sun.
- Subset the fonts to Devanagari plus Latin basics for the low-end Android build.

## Texture and motion
- Paper grain as one small tileable image (under 60 KB). No video, no large Lottie.
- Motion is a slow 4 s "breathing" scale of the halo (follows the pranayam), and a leaf that drifts on a long loop. Off if the phone is in battery saver.
- Sound cues: soft tanpura drone as the app's only sound, plus a single bell for the sign-off.

## The app is a phone call, so the app is a waiting room
- **Home:** the painted morning, Vyasa Ji playing. One large button: **"Abhi baat kijiye"**. Under it, the quiet line "Kal subah 6:30 par milte hain".
- **During a call:** halo breathes with the voice. No buttons except one big "Samaapt".
- **After the call:** the thought of the day on paper, and the one-tap "Aashirvaad bhejiye" (share blessing as a WhatsApp voice note).
- **Blessing-share landing:** a single painted card, the voice note plays on open. No home screen.

## Why it works for the ICP
Calm, rooted, and expensive without shouting. No bright offer colours, no gradients, no badges, nothing that resembles a loan or lottery app. Large type and a single obvious action. A figure the user can recognise as an elder they could trust.

## Risks
- Warm beige plus brown can feel dull on cheap LCD screens. Test on a real low-end Android early.
- Buddha-adjacent imagery would alienate some users. Keep him clearly a rishi.
- Paper texture can blur Devanagari. Keep text on flat colour, texture only behind it.
