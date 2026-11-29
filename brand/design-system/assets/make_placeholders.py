#!/usr/bin/env python3
"""Generate placeholder art for every asset slot, plus the asset manifest.

Placeholders are procedural "painted" studies in the Subah style (SVG with paint
filters). Each carries a visible PLACEHOLDER tag so it is never shipped by mistake.
Final art goes in final/<ID>.<ext>; run sync.py and every screen picks it up.

Usage: python3 make_placeholders.py   (then python3 sync.py)
"""
import json, math, random
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "placeholders"
OUT.mkdir(exist_ok=True)

PAPER, SAND, INK, SUN, SUNCORE, CLAY = "#E8DCC0", "#CDBD9E", "#1F1812", "#6B1A0B", "#8E2C18", "#B5573B"
OCHRE, GOLD, MOON, BARK, LOTUS, PETAL = "#8A5420", "#E3B964", "#F0DFA6", "#5A4B3A", "#B5536A", "#E8B0BC"
LEAF, LEAF2, LEAF3, SEA, MIST, DUSK = "#4F7A3E", "#6F9650", "#A9C46C", "#3F7C78", "#BFD6CC", "#3B3F6E"

DEFS = """<defs>
<filter id="rough" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".03" numOctaves="3" seed="4"/><feDisplacementMap in="SourceGraphic" scale="6"/></filter>
<filter id="wash" x="-20%" y="-20%" width="140%" height="140%"><feTurbulence type="fractalNoise" baseFrequency=".02 .04" numOctaves="3" seed="8" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="14" result="d"/><feGaussianBlur in="d" stdDeviation="1.6"/></filter>
<filter id="dry" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".9 .06" numOctaves="2" seed="5" result="t"/><feColorMatrix in="t" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -3 1.55" result="m"/><feComposite in="SourceGraphic" in2="m" operator="in"/></filter>
<filter id="ink"><feTurbulence type="fractalNoise" baseFrequency=".5" numOctaves="1" seed="2" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="2"/></filter>
<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3" seed="3"/><feColorMatrix values="0 0 0 0 .4  0 0 0 0 .32  0 0 0 0 .22  0 0 0 .5 0"/></filter>
<filter id="plaster"><feTurbulence type="fractalNoise" baseFrequency=".02 .03" numOctaves="4" seed="9"/><feColorMatrix values="0 0 0 0 .5  0 0 0 0 .4  0 0 0 0 .3  0 0 0 1.1 -.15"/></filter>
<filter id="weave"><feTurbulence type="turbulence" baseFrequency=".6 .02" numOctaves="1" seed="1"/><feColorMatrix values="0 0 0 0 .35  0 0 0 0 .25  0 0 0 0 .15  0 0 0 1.4 -.3"/></filter>
</defs>"""


def svg(sid, w, h, body, bg=PAPER, transparent=False, tag=True):
    ground = "" if transparent else f'<rect width="{w}" height="{h}" fill="{bg}"/><rect width="{w}" height="{h}" filter="url(#grain)" opacity=".55"/>'
    label = ""
    if tag:
        tw = 150
        label = (f'<g opacity=".88"><rect x="10" y="{h-34}" width="{tw}" height="24" rx="12" fill="{INK}"/>'
                 f'<text x="{10+tw/2}" y="{h-17.5}" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" '
                 f'letter-spacing="1" fill="{PAPER}">PLACEHOLDER · {sid}</text></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{DEFS}'
            f'{ground}{body}{label}</svg>')


# ---------- painted motifs ----------
def sun(cx, cy, r, col=SUN):
    return (f'<g filter="url(#rough)"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#3a0b04" stroke-width="{r*.08:.1f}" opacity=".5"/></g>'
            f'<circle cx="{cx-r*.15:.1f}" cy="{cy-r*.18:.1f}" r="{r*.5:.1f}" fill="{SUNCORE}" opacity=".5" filter="url(#wash)"/>')


def halo(cx, cy, r, n=20, rays=False):
    o = f'<circle cx="{cx}" cy="{cy}" r="{r*.72:.1f}" fill="{GOLD}" opacity=".45" filter="url(#wash)"/>'
    for i in range(n):
        a = i / n * 2 * math.pi
        x, y = cx + math.cos(a) * r * .62, cy + math.sin(a) * r * .62
        deg = math.degrees(a) + 90
        if rays:
            o += (f'<path d="M{cx} {cy} L{cx+math.cos(a-.05)*r:.1f} {cy+math.sin(a-.05)*r:.1f} L{cx+math.cos(a+.05)*r:.1f} {cy+math.sin(a+.05)*r:.1f}Z" '
                  f'fill="{GOLD}" opacity=".75" filter="url(#dry)"/>')
        else:
            o += (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r*.11:.1f}" ry="{r*.34:.1f}" transform="rotate({deg:.0f} {x:.1f} {y:.1f})" '
                  f'fill="{GOLD}" opacity="{.7 + (i % 3) * .1:.2f}" filter="url(#{"dry" if i % 2 else "wash"})"/>')
    return o


SAGE_PATHS = """
<path d="M60 590 C60 520 120 480 260 480 C400 480 460 520 460 590 C400 612 120 612 60 590Z" fill="{robe}"/>
<path d="M150 484 C140 404 170 332 260 322 C350 332 380 404 370 484 C330 498 190 498 150 484Z" fill="{shawl}"/>
<path d="M170 340 C210 380 260 410 340 400 C360 440 362 470 366 486 C320 470 230 470 160 460 C154 420 156 380 170 340Z" fill="{fold}" opacity=".55"/>
<path d="M225 330 C240 360 280 360 295 330 L290 320 L230 320Z" fill="{skin}"/>
<circle cx="260" cy="270" r="52" fill="{skin}"/>
<path d="M206 256 C202 196 318 196 314 256 C300 226 222 226 206 256Z" fill="{hair}"/>
<path d="M212 280 C218 350 242 372 260 372 C278 372 302 350 308 280 C296 322 276 332 260 332 C244 332 224 322 212 280Z" fill="{hair}"/>
<path d="M236 272 Q244 277 252 272 M268 272 Q276 277 284 272" stroke="{line}" stroke-width="3" fill="none" stroke-linecap="round"/>
<path d="M250 296 Q260 303 270 296" stroke="{fold}" stroke-width="3" fill="none" stroke-linecap="round"/>
<circle cx="260" cy="244" r="4" fill="{tilak}"/>
<g stroke="{line}" stroke-width="1.6" fill="{bead}"><circle cx="232" cy="378" r="7"/><circle cx="246" cy="390" r="7"/><circle cx="262" cy="397" r="7"/><circle cx="278" cy="393" r="7"/><circle cx="292" cy="382" r="7"/></g>
{tanpura}
<ellipse cx="226" cy="452" rx="20" ry="16" fill="{skin}"/><ellipse cx="350" cy="414" rx="18" ry="14" fill="{skin}"/>
"""
TANPURA = """<ellipse cx="150" cy="530" rx="64" ry="48" fill="{wood}" transform="rotate(-22 150 530)"/>
<path d="M170 506 L412 346" stroke="{wood}" stroke-width="16" stroke-linecap="round"/>
<circle cx="416" cy="343" r="10" fill="{gold}"/>
<path d="M158 524 L405 350 M170 534 L412 360 M146 520 L398 345" stroke="{string}" stroke-width="1.4" opacity=".8" fill="none"/>"""


def sage(cx, base, k, silhouette=False, with_tanpura=True):
    if silhouette:
        c = dict(robe=SUN, shawl=SUN, fold=SUN, skin=SUN, hair=SUN, line=SUN, tilak=SUN, bead=SUN)
        t = TANPURA.format(wood=SUN, gold=SUN, string=SUN)
    else:
        c = dict(robe=OCHRE, shawl="#B8793A", fold=OCHRE, skin="#C99A72", hair="#F1E9D6", line=INK, tilak=SUN, bead=BARK)
        t = TANPURA.format(wood=BARK, gold=GOLD, string=PAPER)
    body = SAGE_PATHS.format(tanpura=t if with_tanpura else "", **c)
    return f'<g transform="translate({cx-260*k:.1f} {base-600*k:.1f}) scale({k})" filter="url(#ink)">{body}</g>'


def branch(x0, y0, ang0, len0, seed, col=INK, width=4.2, depth_max=3):
    rnd = random.Random(seed)
    parts, leaves = [], []

    def grow(x, y, a, l, w, d):
        if d > depth_max or l < 8:
            return
        x2, y2 = x + math.cos(a) * l, y + math.sin(a) * l
        cx, cy = (x + x2) / 2 + (rnd.random() - .5) * l * .3, (y + y2) / 2 + (rnd.random() - .5) * l * .3
        parts.append(f'<path d="M{x:.1f} {y:.1f} Q{cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" stroke="{col}" stroke-width="{w:.1f}" fill="none" stroke-linecap="round"/>')
        for i in range(3 if d >= 2 else 2):
            grow(x2, y2, a + (1 if i % 2 else -1) * (.35 + rnd.random() * .45), l * (.62 + rnd.random() * .12), max(.8, w * .62), d + 1)
        if d >= 2:
            for i in range(3):
                lx, ly = x + (x2 - x) * (.4 + i * .25), y + (y2 - y) * (.4 + i * .25)
                la = a + (1.2 if i % 2 else -1.2) + (rnd.random() - .5) * .5
                leaves.append(f'<ellipse cx="{lx+math.cos(la)*5:.1f}" cy="{ly+math.sin(la)*5:.1f}" rx="2.2" ry="5.6" '
                              f'transform="rotate({math.degrees(la)+90:.0f} {lx:.1f} {ly:.1f})" fill="{col}"/>')
    grow(x0, y0, ang0, len0, width, 0)
    return f'<g filter="url(#ink)">{"".join(parts)}{"".join(leaves)}</g>'


def peepal(x, y, s, rot=0, col=INK):
    return (f'<g transform="translate({x} {y}) rotate({rot}) scale({s})" filter="url(#ink)">'
            f'<path d="M0 34 C-3 24 -28 16 -26 -2 C-24 -18 -6 -22 0 -26 C6 -22 24 -18 26 -2 C28 16 3 24 0 34Z" fill="{col}"/>'
            f'<path d="M0 34 L0 -20 M0 -4 L-14 -12 M0 -4 L14 -12 M0 10 L-13 2 M0 10 L13 2" stroke="{PAPER}" stroke-width="1.3" fill="none" opacity=".55"/></g>')


def lotus(cx, cy, s, stage="full"):
    angs = {"bud": [0], "half": [-22, 0, 22], "full": [-56, -28, 0, 28, 56]}[stage]
    o = f'<ellipse cx="{cx}" cy="{cy+4*s:.1f}" rx="{38*s:.1f}" ry="{7*s:.1f}" fill="{LEAF2}" opacity=".8" filter="url(#wash)"/>'
    o += '<g filter="url(#wash)">' + "".join(
        f'<path d="M{cx} {cy} Q{cx-18*s:.1f} {cy-44*s:.1f} {cx} {cy-84*s:.1f} Q{cx+18*s:.1f} {cy-44*s:.1f} {cx} {cy}Z" fill="{PETAL}" opacity=".85" transform="rotate({a} {cx} {cy})"/>'
        for a in angs) + "</g>"
    o += f'<g filter="url(#ink)" fill="none" stroke="{SUN}" stroke-width="{1.6*s:.1f}">' + "".join(
        f'<path d="M{cx} {cy} Q{cx-18*s:.1f} {cy-44*s:.1f} {cx} {cy-84*s:.1f} Q{cx+18*s:.1f} {cy-44*s:.1f} {cx} {cy}Z" transform="rotate({a} {cx} {cy})"/>'
        for a in angs) + "</g>"
    return o + f'<ellipse cx="{cx}" cy="{cy-6*s:.1f}" rx="{10*s:.1f}" ry="{4*s:.1f}" fill="{GOLD}"/>'


def tanpura_alone(cx, cy, s):
    return (f'<g transform="translate({cx} {cy}) scale({s})" filter="url(#ink)">'
            f'<ellipse cx="0" cy="120" rx="70" ry="76" fill="{OCHRE}"/><ellipse cx="-14" cy="104" rx="36" ry="40" fill="#B8793A" opacity=".5"/>'
            f'<rect x="-9" y="-190" width="18" height="250" rx="6" fill="{BARK}"/><circle cx="0" cy="-196" r="10" fill="{GOLD}"/>'
            f'<path d="M-4 -186 L-6 170 M-1 -186 L-2 170 M2 -186 L2 170 M5 -186 L6 170" stroke="{PAPER}" stroke-width="1" opacity=".85"/>'
            f'<circle cx="-12" cy="-150" r="5" fill="{GOLD}"/><circle cx="12" cy="-120" r="5" fill="{GOLD}"/></g>')


def bird(x, y, s):
    return (f'<path transform="translate({x} {y}) scale({s})" d="M4 30 C20 12 38 10 52 20 C62 14 74 12 86 16 C78 22 74 28 70 34 C60 48 36 52 18 42 C12 40 8 36 4 30Z M52 20 C44 8 34 4 22 6 C32 12 40 18 44 24Z" fill="{INK}"/>')


def diya(cx, cy, s):
    return (f'<circle cx="{cx}" cy="{cy-30*s:.1f}" r="{70*s:.1f}" fill="{GOLD}" opacity=".3" filter="url(#wash)"/>'
            f'<g filter="url(#rough)"><path d="M{cx-60*s:.1f} {cy} Q{cx} {cy+46*s:.1f} {cx+60*s:.1f} {cy} Q{cx+40*s:.1f} {cy-10*s:.1f} {cx} {cy-8*s:.1f} Q{cx-40*s:.1f} {cy-10*s:.1f} {cx-60*s:.1f} {cy}Z" fill="{CLAY}"/></g>'
            f'<path d="M{cx} {cy-14*s:.1f} Q{cx-12*s:.1f} {cy-40*s:.1f} {cx} {cy-66*s:.1f} Q{cx+12*s:.1f} {cy-40*s:.1f} {cx} {cy-14*s:.1f}Z" fill="#F4A52C"/>'
            f'<path d="M{cx} {cy-20*s:.1f} Q{cx-5*s:.1f} {cy-36*s:.1f} {cx} {cy-50*s:.1f} Q{cx+5*s:.1f} {cy-36*s:.1f} {cx} {cy-20*s:.1f}Z" fill="#FFE7A0"/>')


def dry_lines(x, y, w, h, col, n=24, seed=3):
    r = random.Random(seed)
    o = ""
    for i in range(n):
        yy = y + i * (h / n) + r.random() * 2
        x1, x2 = x + r.random() * 14, x + w - r.random() * 40
        o += f'<path d="M{x1:.1f} {yy:.1f} Q{(x1+x2)/2:.1f} {yy+(r.random()-.5)*5:.1f} {x2:.1f} {yy+(r.random()-.5)*3:.1f}" stroke="{col}" stroke-width="{1+r.random()*2.2:.1f}" fill="none" stroke-linecap="round" opacity="{.55+r.random()*.45:.2f}"/>'
    return f'<g filter="url(#dry)">{o}</g>'


def tree(cx, base, s, seed=11, fruit=False, blossoms=False):
    r = random.Random(seed)
    o = (f'<g filter="url(#ink)"><path d="M{cx-6*s:.1f} {base} Q{cx-3*s:.1f} {base-80*s:.1f} {cx} {base-150*s:.1f} L{cx+8*s:.1f} {base-150*s:.1f} Q{cx+8*s:.1f} {base-80*s:.1f} {cx+12*s:.1f} {base}Z" fill="#4A3426"/>'
         f'<path d="M{cx+2*s:.1f} {base-120*s:.1f} L{cx-60*s:.1f} {base-170*s:.1f} M{cx+4*s:.1f} {base-126*s:.1f} L{cx+66*s:.1f} {base-176*s:.1f}" stroke="#4A3426" stroke-width="{7*s:.1f}" stroke-linecap="round"/></g>')
    for _ in range(int(110 * min(1.5, s))):
        a, d = r.random() * 6.283, math.sqrt(r.random())
        o += f'<circle cx="{cx+math.cos(a)*d*130*s:.1f}" cy="{base-200*s+math.sin(a)*d*80*s:.1f}" r="{(8+r.random()*8)*s:.1f}" fill="{r.choice([LEAF, LEAF2, LEAF3, "#8DB063"])}" opacity=".92"/>'
    if fruit or blossoms:
        for _ in range(16):
            a, d = r.random() * 6.283, math.sqrt(r.random())
            col = GOLD if fruit else r.choice(["#FFFFFF", "#F4A52C"])
            o += f'<circle cx="{cx+math.cos(a)*d*120*s:.1f}" cy="{base-200*s+math.sin(a)*d*72*s:.1f}" r="{5*s:.1f}" fill="{col}"/>'
    return o


def generic(w, h, title, note="to be painted"):
    return (f'<ellipse cx="{w/2}" cy="{h/2}" rx="{w*.36:.0f}" ry="{h*.28:.0f}" fill="#F6EFE0" filter="url(#wash)"/>'
            f'<text x="{w/2}" y="{h/2-4}" text-anchor="middle" font-family="sans-serif" font-size="{max(14, w/26):.0f}" font-weight="700" fill="{BARK}">{title}</text>'
            f'<text x="{w/2}" y="{h/2+max(14, w/26)+4:.0f}" text-anchor="middle" font-family="sans-serif" font-size="{max(11, w/40):.0f}" fill="{BARK}" opacity=".8">{note}</text>')


def water(w, y, h, seed=3):
    return (f'<rect y="{y}" width="{w}" height="{h}" fill="{SEA}" filter="url(#wash)"/>' + dry_lines(0, y + 10, w, h - 20, GOLD, 12, seed))


# ---------- slot registry ----------
# id, name, group, final size, use, art(w, h) -> body, kwargs
S = []


def slot(sid, name, group, size, use, art, transparent=False, bg=PAPER):
    S.append(dict(id=sid, name=name, group=group, size=size, use=use, art=art, transparent=transparent, bg=bg))


def wh(size):
    W, H = map(int, size.split("x"))
    return 600, round(600 * H / W)


# A. Vyas Ji
def a_sage(variant):
    def f(w, h):
        o = halo(w / 2, h * .36, w * .34) + sun(w / 2, h * .36, w * .09)
        if variant == "bust":
            return o + f'<g transform="translate(0 {h*.25:.0f})">' + sage(w / 2, h * 1.25, w / 300, with_tanpura=False) + "</g>"
        if variant == "silhouette":
            return f'<circle cx="{w/2}" cy="{h*.36:.0f}" r="{w*.24:.0f}" fill="{PAPER}"/>' + sage(w / 2, h * .92, w / 560, silhouette=True)
        if variant == "hands":
            return (f'<g transform="translate({w*.5:.0f} {h*.5:.0f}) scale({w/300:.2f})" filter="url(#ink)">'
                    f'<path d="M-160 40 L160 -40" stroke="{BARK}" stroke-width="22" stroke-linecap="round"/>'
                    f'<path d="M-150 44 L156 -32 M-150 52 L158 -24" stroke="{PAPER}" stroke-width="1.5"/>'
                    f'<ellipse cx="-40" cy="20" rx="44" ry="28" fill="#C99A72"/><ellipse cx="60" cy="-6" rx="40" ry="26" fill="#C99A72"/>'
                    f'<g fill="{BARK}">' + "".join(f'<circle cx="{-90+i*10}" cy="{40+(i%2)*4}" r="5"/>' for i in range(6)) + "</g></g>")
        if variant == "sheet":
            return "".join(f'<g transform="translate({(i+.5)*w/6:.0f} 0)">' + sage(0, h * 1.05, w / 1500, with_tanpura=False) + "</g>" for i in range(6))
        label = {"hero": "", "listening": "listening", "speaking": "speaking", "blessing": "blessing", "breathing": "breathing", "sleeping": "sleeping"}[variant]
        o += sage(w / 2, h * .9, w / 560)
        if label:
            o += f'<text x="{w/2}" y="{h*.97:.0f}" text-anchor="middle" font-family="sans-serif" font-size="16" font-weight="700" fill="{BARK}">pose: {label}</text>'
        return o
    return f


slot("A01", "Vyas Ji, full figure (hero)", "A. Vyas Ji", "2400x3000", "Home scene, onboarding, deck cover", a_sage("hero"), transparent=False)
slot("A02", "Vyas Ji, bust", "A. Vyas Ji", "1200x1200", "Avatar, WhatsApp profile", a_sage("bust"))
slot("A03", "Pose: listening", "A. Vyas Ji", "2000x2400", "In-call while user speaks", a_sage("listening"))
slot("A04", "Pose: speaking", "A. Vyas Ji", "2000x2400", "In-call while he speaks", a_sage("speaking"))
slot("A05", "Pose: blessing", "A. Vyas Ji", "2000x2400", "Blessing share, sign-off", a_sage("blessing"))
slot("A06", "Pose: breathing", "A. Vyas Ji", "2000x2400", "Pranayam at call start", a_sage("breathing"))
slot("A07", "Pose: sleeping / waiting", "A. Vyas Ji", "2000x2400", "Between calls, night", a_sage("sleeping"))
slot("A08", "Hands on the tanpura", "A. Vyas Ji", "1600x1200", "Loading, music moments", a_sage("hands"))
slot("A09", "Face study sheet", "A. Vyas Ji", "3000x1000", "Reference for consistency", a_sage("sheet"))
slot("A10", "Silhouette mark", "A. Vyas Ji", "1600x1600", "One-colour logo use", a_sage("silhouette"))

# B. Elements
slot("B01", "Sun", "B. Elements", "1600x1600", "Hero element, call indicator", lambda w, h: sun(w / 2, h / 2, w * .3), True)
slot("B02", "Gold halo (petals)", "B. Elements", "2400x2400", "Behind Vyas Ji, call state", lambda w, h: halo(w / 2, h / 2, w * .44), True)
slot("B03", "Gold halo (rays)", "B. Elements", "2400x2400", "Variant halo", lambda w, h: halo(w / 2, h / 2, w * .44, 36, rays=True), True)
slot("B04", "Ink branch", "B. Elements", "2000x1600", "Corner accent", lambda w, h: branch(10, h - 10, -.55, w * .28, 11, width=5), True)
slot("B05", "Peepal leaves", "B. Elements", "2000x1600", "Accents, bullets",
     lambda w, h: "".join(peepal(w * x, h * y, 2.2, r) for x, y, r in [(.25, .3, 8), (.5, .55, -14), (.72, .3, 20), (.36, .75, -26), (.7, .74, 12)]), True)
slot("B06", "Lotus (bud, half, full)", "B. Elements", "1600x1200", "Blessing and gratitude",
     lambda w, h: lotus(w * .2, h * .75, 1.2, "bud") + lotus(w * .5, h * .75, 1.6, "half") + lotus(w * .8, h * .75, 1.8, "full"), True)
slot("B07", "Tanpura", "B. Elements", "1200x2400", "Music, loading", lambda w, h: tanpura_alone(w / 2, h * .55, w / 300), True)
slot("B08", "Rudraksha mala", "B. Elements", "1600x1600", "Ornament",
     lambda w, h: "".join(f'<circle cx="{w/2+math.cos(i/27*6.283)*w*.32:.1f}" cy="{h/2+math.sin(i/27*6.283)*h*.32:.1f}" r="{w*.028:.1f}" fill="{BARK}" stroke="{INK}" stroke-width="2" filter="url(#rough)"/>' for i in range(27)), True)
slot("B09", "Marigold garland", "B. Elements", "2400x600", "Celebration line, doorways",
     lambda w, h: "".join(f'<circle cx="{20+i*(w-40)/22:.1f}" cy="{h*.3+math.sin(i/22*math.pi)*h*.45:.1f}" r="{h*.11:.1f}" fill="{"#F0B44A" if i%2 else "#E0893A"}" filter="url(#rough)"/>' for i in range(23)), True)
slot("B10", "Brush dividers", "B. Elements", "2400x300", "Section breaks",
     lambda w, h: f'<g filter="url(#ink)"><path d="M10 {h*.55:.0f} C{w*.25:.0f} {h*.2:.0f} {w*.45:.0f} {h*.9:.0f} {w*.65:.0f} {h*.45:.0f} S{w*.9:.0f} {h*.35:.0f} {w-10} {h*.5:.0f}" stroke="{INK}" stroke-width="7" fill="none" stroke-linecap="round"/></g><path d="M10 {h*.7:.0f} C{w*.3:.0f} {h*.45:.0f} {w*.5:.0f} {h:.0f} {w-10} {h*.65:.0f}" stroke="{SUN}" stroke-width="2.5" fill="none" opacity=".7"/>', True)
slot("B11", "Painted frame", "B. Elements", "2000x2400", "Card borders",
     lambda w, h: f'<g filter="url(#rough)"><rect x="30" y="30" width="{w-60}" height="{h-60}" rx="18" fill="none" stroke="{INK}" stroke-width="7"/></g><g filter="url(#dry)"><path d="M30 120 L30 30 L120 30" stroke="{GOLD}" stroke-width="16" fill="none"/><path d="M{w-30} {h-120} L{w-30} {h-30} L{w-120} {h-30}" stroke="{GOLD}" stroke-width="16" fill="none"/></g>', True)
slot("B12", "Morning birds", "B. Elements", "2400x1200", "Call opening, skies",
     lambda w, h: "".join(bird(w * x, h * y, s) for x, y, s in [(.08, .3, 1.4), (.3, .15, 1), (.45, .5, 1.6), (.62, .2, .8), (.78, .45, 1.2), (.15, .7, .9), (.88, .15, .7), (.55, .78, 1)]), True)
slot("B13", "Diya (oil lamp)", "B. Elements", "1200x1200", "Next call time, dusk", lambda w, h: diya(w / 2, h * .66, w / 220), True)
slot("B14", "Paper texture (tile)", "B. Elements", "1024x1024", "Every screen's ground", lambda w, h: "", False)

# C. Scenes
def c01(w, h):
    return (sun(w * .5, h * .42, w * .3) + halo(w * .5, h * .5, w * .36) + tree(w * .18, h * .75, 1.1) +
            sage(w * .55, h * .82, w / 640) + branch(w, h * .2, 2.6, w * .22, 7) + bird(w * .7, h * .14, .9) + bird(w * .8, h * .2, .6) +
            f'<rect y="{h*.82:.0f}" width="{w}" height="{h*.18:.0f}" fill="{SAND}" filter="url(#wash)"/>')


def c02(w, h):
    return halo(w / 2, h * .42, w * .46) + sun(w / 2, h * .42, w * .12) + sage(w / 2, h * .9, w / 520)


def c03(w, h):
    return sun(w / 2, h * .38, w * .26) + water(w, h * .55, h * .45) + lotus(w / 2, h * .66, 2.4) + f'<ellipse cx="{w*.6:.0f}" cy="{h*.48:.0f}" rx="10" ry="20" fill="{GOLD}" transform="rotate(30 {w*.6:.0f} {h*.48:.0f})"/>'


def c04(w, h, play=True):
    return (f'<g filter="url(#rough)"><rect x="40" y="40" width="{w-80}" height="{h-80}" rx="24" fill="none" stroke="{INK}" stroke-width="6"/></g>' +
            "".join(f'<circle cx="{60+i*(w-120)/16:.1f}" cy="70" r="9" fill="{"#F0B44A" if i%2 else "#E0893A"}"/>' for i in range(17)) +
            lotus(w / 2, h * .86, 2) + (f'<circle cx="{w/2}" cy="{h*.48:.0f}" r="{w*.12:.0f}" fill="{SUN}" opacity=".9"/><path d="M{w/2-18} {h*.48-26:.0f} L{w/2+28} {h*.48:.0f} L{w/2-18} {h*.48+26:.0f}Z" fill="{PAPER}"/>' if play else
            f'<text x="{w/2}" y="{h*.5:.0f}" text-anchor="middle" font-family="Tiro Devanagari Hindi, serif" font-size="34" fill="{BARK}">आशीर्वाद की पंक्ति</text>'))


def c05(w, h, dusk=False):
    o = (f'<rect width="{w}" height="{h*.6:.0f}" fill="#EFE3CC" filter="url(#plaster)" opacity=".9"/>'
         f'<rect y="{h*.6:.0f}" width="{w}" height="{h*.4:.0f}" fill="{CLAY}" filter="url(#plaster)"/>' +
         "".join(f'<rect x="{w*x:.0f}" y="{h*.2:.0f}" width="{w*.1:.0f}" height="{h*.22:.0f}" fill="#BCA784" stroke="#968060" stroke-width="2"/>' for x in (.1, .3, .7)) +
         tree(w * .5, h * .7, 1.2) + sage(w * .5, h * .9, w / 900) +
         "".join(f'<g transform="translate({w*x:.0f} {h*.88:.0f})"><path d="M-8 0 L-6 -26 Q0 -31 6 -26 L8 0Z" fill="{c}"/><circle cy="-34" r="6" fill="#C99A72"/></g>' for x, c in [(.2, "#3E8E8C"), (.78, "#A9465E"), (.88, "#F1E7D2")]))
    if dusk:
        o += f'<rect width="{w}" height="{h}" fill="{DUSK}" opacity=".45"/>' + "".join(f'<circle cx="{w*x:.0f}" cy="{h*y:.0f}" r="22" fill="{GOLD}" opacity=".5"/><circle cx="{w*x:.0f}" cy="{h*y:.0f}" r="7" fill="#FFE08A"/>' for x, y in [(.15, .5), (.35, .5), (.65, .5), (.85, .5)])
    return o


def c07(w, h):
    r = random.Random(5)
    o = (f'<rect width="{w}" height="{h}" fill="#52736C"/><rect y="{h*.62:.0f}" width="{w}" height="{h*.38:.0f}" fill="#2F5648"/>'
         f'<path d="M{w*.25:.0f} {h*.3:.0f} L{w*.75:.0f} {h*.3:.0f} L{w*.82:.0f} {h*.4:.0f} L{w*.18:.0f} {h*.4:.0f}Z" fill="#6B4A32"/>'
         f'<circle cx="{w/2}" cy="{h*.56:.0f}" r="{w*.2:.0f}" fill="{GOLD}" opacity=".2"/>' + sage(w / 2, h * .74, w / 1300))
    o += '<g stroke="#C9DDD4" stroke-width="1.6" opacity=".45">' + "".join(
        f'<line x1="{(x:=r.random()*w*1.1):.0f}" y1="{(y:=r.random()*h):.0f}" x2="{x-10:.0f}" y2="{y+32:.0f}"/>' for _ in range(140)) + "</g>"
    return o + f'<path d="M{w*.4:.0f} {h*.86:.0f} Q{w*.45:.0f} {h*.8:.0f} {w*.5:.0f} {h*.86:.0f}" stroke="#B3261E" stroke-width="6" fill="none"/>'


def c08(w, h):
    return (sun(w * .78, h * .4, h * .18) + tree(w * .2, h * .8, 1.3) +
            f'<rect y="{h*.8:.0f}" width="{w}" height="{h*.2:.0f}" fill="#9FB07A" filter="url(#wash)"/>'
            f'<g filter="url(#ink)"><rect x="{w*.38:.0f}" y="{h*.66:.0f}" width="{w*.3:.0f}" height="10" fill="{BARK}"/><rect x="{w*.4:.0f}" y="{h*.66:.0f}" width="8" height="{h*.14:.0f}" fill="{BARK}"/><rect x="{w*.65:.0f}" y="{h*.66:.0f}" width="8" height="{h*.14:.0f}" fill="{BARK}"/>'
            f'<path d="M{w*.5:.0f} {h*.66:.0f} L{w*.5:.0f} {h*.48:.0f} Q{w*.53:.0f} {h*.44:.0f} {w*.56:.0f} {h*.48:.0f} L{w*.56:.0f} {h*.66:.0f}Z" fill="#F1E7D2"/>'
            f'<circle cx="{w*.53:.0f}" cy="{h*.41:.0f}" r="{h*.04:.0f}" fill="#C99A72"/><path d="M{w*.515:.0f} {h*.4:.0f} q-6 18 4 34" stroke="{INK}" stroke-width="2" fill="none"/></g>' +
            bird(w * .6, h * .15, .9) + bird(w * .7, h * .22, .6) + bird(w * .52, h * .25, .5))


slot("C01", "Home screen scene", "C. Scenes", "1080x1920", "Home (dawn)", c01)
slot("C02", "Call in progress", "C. Scenes", "1080x1920", "In-call screen", c02)
slot("C03", "After the call", "C. Scenes", "1080x1920", "Thought of the day", c03)
slot("C04", "Blessing card", "C. Scenes", "1080x1350", "WhatsApp share landing", c04)
slot("C05", "Courtyard, golden hour", "C. Scenes", "1920x1280", "Community, deck", c05)
slot("C06", "Courtyard, dusk", "C. Scenes", "1920x1280", "Evening skin", lambda w, h: c05(w, h, True))
slot("C07", "Monsoon morning", "C. Scenes", "1920x1280", "Rainy-day skin", c07)
slot("C08", "Park bench morning (ad)", "C. Scenes", "1920x1080", "Launch ad, deck", c08)
slot("C09", "Onboarding 1: Namaste", "C. Scenes", "1080x1920", "Onboarding", lambda w, h: sun(w / 2, h * .4, w * .28) + generic(w, h * 1.3, "Namaste", "folded hands, marigold"))
slot("C10", "Onboarding 2: Phone call", "C. Scenes", "1080x1920", "Onboarding", lambda w, h: halo(w / 2, h * .4, w * .4) + generic(w, h * 1.3, "Phone call", "warm handset, halo, lotus"))

# D. Marks
def d01(w, h, round_=False):
    if round_:
        return f'<circle cx="{w/2}" cy="{h/2}" r="{w*.48:.0f}" fill="{SUN}"/>' + halo(w / 2, h / 2, w * .34, 16) + f'<circle cx="{w/2}" cy="{h/2}" r="{w*.16:.0f}" fill="{PAPER}"/>'
    return (f'<rect x="{w*.04:.0f}" y="{h*.04:.0f}" width="{w*.92:.0f}" height="{h*.92:.0f}" rx="{w*.22:.0f}" fill="{PAPER}" stroke="{SAND}" stroke-width="6"/>' +
            halo(w / 2, h * .46, w * .34, 16) + sun(w / 2, h * .46, w * .17) +
            f'<path d="M{w*.12:.0f} {h*.82:.0f} C{w*.35:.0f} {h*.74:.0f} {w*.6:.0f} {h*.72:.0f} {w*.9:.0f} {h*.58:.0f}" stroke="{INK}" stroke-width="7" fill="none" stroke-linecap="round" filter="url(#ink)"/>')


slot("D01", "App icon", "D. Marks", "1024x1024", "Play Store, home screen", lambda w, h: d01(w, h), True)
slot("D02", "App icon, round", "D. Marks", "1024x1024", "WhatsApp avatar", lambda w, h: d01(w, h, True), True)
slot("D03", "Wordmark (Devanagari)", "D. Marks", "2400x1000", "Logo",
     lambda w, h: halo(w * .3, h * .3, h * .26, 14) + sun(w * .3, h * .3, h * .1) + f'<text x="{w/2}" y="{h*.78:.0f}" text-anchor="middle" font-family="Tiro Devanagari Hindi, Noto Serif Devanagari, serif" font-size="{h*.42:.0f}" fill="{INK}">व्यास जी</text>', True)
slot("D04", "Wordmark (Latin)", "D. Marks", "2400x800", "Logo, deck",
     lambda w, h: f'<text x="{w/2}" y="{h*.68:.0f}" text-anchor="middle" font-family="Georgia, serif" font-size="{h*.48:.0f}" fill="{INK}">Vyas Ji</text>' + sun(w * .26, h * .2, h * .08), True)
ICONS1 = ["call", "mic", "calendar", "family", "journal", "diya", "share", "settings"]
ICONS2 = ["tithi", "rahu kaal", "weather", "music", "breath", "blessing", "lotus", "bell"]


def icon_sheet(names):
    def f(w, h):
        o = ""
        for i, n in enumerate(names):
            x, y = (i % 4 + .5) * w / 4, (i // 4 + .5) * h / 2
            o += (f'<circle cx="{x:.0f}" cy="{y-10:.0f}" r="{w*.07:.0f}" fill="none" stroke="{INK}" stroke-width="5" filter="url(#ink)"/>'
                  f'<text x="{x:.0f}" y="{y+w*.12:.0f}" text-anchor="middle" font-family="sans-serif" font-size="15" font-weight="700" fill="{BARK}">{n}</text>')
        return o
    return f


slot("D05", "Icon set 1", "D. Marks", "768x384", "UI icons", icon_sheet(ICONS1), True)
slot("D06", "Icon set 2", "D. Marks", "768x384", "UI icons", icon_sheet(ICONS2), True)
slot("D07", "WhatsApp sticker pack", "D. Marks", "2048x1024", "Stickers",
     lambda w, h: "".join(f'<g transform="translate({(i%4+.5)*w/4:.0f} {(i//4+.5)*h/2:.0f})"><circle r="{w*.1:.0f}" fill="#fff"/><circle r="{w*.09:.0f}" fill="{PAPER}"/>' + sage(0, w * .07, w / 6000, with_tanpura=False) + "</g>" for i in range(8)), True)
slot("D08", "Share card template", "D. Marks", "1080x1350", "Blessing share",
     lambda w, h: c04(w, h, play=False))

# E. Patterns
def e01(w, h):
    o = ""
    for i in range(6):
        for j in range(6):
            x, y = (i + .5) * w / 6, (j + .5) * h / 6
            o += f'<path d="M{x:.0f} {y-30:.0f} C{x+20:.0f} {y-14:.0f} {x+20:.0f} {y+10:.0f} {x:.0f} {y+28:.0f} C{x-20:.0f} {y+10:.0f} {x-20:.0f} {y-14:.0f} {x:.0f} {y-30:.0f}Z" fill="{SUN}"/><circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="{GOLD}"/>'
    return f'<g filter="url(#dry)">{o}</g>'


slot("E01", "Block-print pattern", "E. Patterns", "1024x1024", "Share cards, borders", e01)
slot("E02", "Jaali lattice", "E. Patterns", "1024x1024", "Rare moments",
     lambda w, h: "".join(f'<path d="M{x} {y-28} L{x+28} {y} L{x} {y+28} L{x-28} {y}Z" fill="none" stroke="{OCHRE}" stroke-width="2.4" opacity=".7"/><circle cx="{x}" cy="{y}" r="4" fill="{OCHRE}" opacity=".7"/>' for x in range(30, 600, 56) for y in range(30, 600, 56)))
slot("E03", "Rangoli", "E. Patterns", "1600x1600", "Floor motif",
     lambda w, h: f'<rect width="{w}" height="{h}" fill="{CLAY}" filter="url(#plaster)"/>' + "".join(f'<circle cx="{w/2}" cy="{h/2}" r="{r}" fill="none" stroke="#fff" stroke-width="5" stroke-dasharray="{d}"/>' for r, d in [(220, "2 14"), (180, "0"), (140, "30 10"), (100, "0"), (60, "4 8")]) + "".join(f'<path d="M{w/2} {h/2-200} Q{w/2+30} {h/2-120} {w/2} {h/2-60} Q{w/2-30} {h/2-120} {w/2} {h/2-200}Z" fill="#fff" transform="rotate({a} {w/2} {h/2})"/>' for a in range(0, 360, 45)))
slot("E04", "Gold-leaf swatch", "E. Patterns", "1600x1600", "Halos, borders", lambda w, h: f'<rect x="60" y="60" width="{w-120}" height="{h-120}" fill="{GOLD}" filter="url(#rough)"/>' + dry_lines(60, 80, w - 120, h - 160, "#FFF3C4", 30, 8), True)
slot("E05", "Sindoor wall wash", "E. Patterns", "1600x1600", "Warm walls", lambda w, h: f'<rect width="{w}" height="{h}" fill="{CLAY}"/><rect width="{w}" height="{h}" filter="url(#plaster)"/>')
slot("E06", "Rain overlay", "E. Patterns", "1600x1600", "Monsoon skin",
     lambda w, h: '<g stroke="#6F8E86" stroke-width="2" opacity=".7">' + "".join(f'<line x1="{(x:=random.Random(i).random()*w):.0f}" y1="{(y:=random.Random(i*7).random()*h):.0f}" x2="{x-10:.0f}" y2="{y+34:.0f}"/>' for i in range(120)) + "</g>", True)
slot("E07", "Paper grain overlay", "E. Patterns", "1600x1600", "Multiply over flat panels", lambda w, h: f'<rect width="{w}" height="{h}" filter="url(#grain)"/>', True)
slot("E08", "Water ripples", "E. Patterns", "1600x1200", "Ponds, ocean", lambda w, h: "".join(f'<ellipse cx="{w*x:.0f}" cy="{h*y:.0f}" rx="{r*1.6}" ry="{r*.45}" fill="none" stroke="{INK}" stroke-width="3" opacity="{1-r/140:.2f}" filter="url(#ink)"/>' for x, y in [(.3, .4), (.7, .65)] for r in (30, 60, 95, 130)), True)

# F. Samudra Manthan
slot("R01", "Moon (Chandra)", "F. Samudra Manthan", "1600x1600", "Evening skin",
     lambda w, h: f'<circle cx="{w/2}" cy="{h*.45:.0f}" r="{w*.3:.0f}" fill="{GOLD}" opacity=".3" filter="url(#wash)"/><g filter="url(#rough)"><circle cx="{w/2}" cy="{h*.45:.0f}" r="{w*.2:.0f}" fill="{MOON}"/><circle cx="{w/2}" cy="{h*.45:.0f}" r="{w*.2:.0f}" fill="none" stroke="{GOLD}" stroke-width="8"/></g><path d="M{w*.15:.0f} {h*.7:.0f} Q{w*.4:.0f} {h*.6:.0f} {w*.6:.0f} {h*.7:.0f} T{w*.9:.0f} {h*.68:.0f} L{w*.9:.0f} {h*.76:.0f} Q{w*.5:.0f} {h*.82:.0f} {w*.15:.0f} {h*.78:.0f}Z" fill="{SAND}" filter="url(#wash)"/>', True)
slot("R02", "Amrit kalash", "F. Samudra Manthan", "1600x1600", "Thought of the day",
     lambda w, h: f'<circle cx="{w/2}" cy="{h*.4:.0f}" r="{w*.28:.0f}" fill="{GOLD}" opacity=".25" filter="url(#wash)"/><g filter="url(#rough)"><path d="M{w*.36:.0f} {h*.36:.0f} Q{w*.24:.0f} {h*.6:.0f} {w*.38:.0f} {h*.8:.0f} L{w*.62:.0f} {h*.8:.0f} Q{w*.76:.0f} {h*.6:.0f} {w*.64:.0f} {h*.36:.0f}Z" fill="{CLAY}"/><ellipse cx="{w/2}" cy="{h*.36:.0f}" rx="{w*.16:.0f}" ry="{h*.04:.0f}" fill="{GOLD}"/></g>' + dry_lines(w * .3, h * .5, w * .4, h * .06, GOLD, 4) + "".join(f'<circle cx="{w*x:.0f}" cy="{h*y:.0f}" r="{s}" fill="{GOLD}"/>' for x, y, s in [(.5, .26, 9), (.58, .2, 6), (.43, .22, 5)]), True)
slot("R03", "Kamadhenu (cow)", "F. Samudra Manthan", "2000x1600", "Home companion", lambda w, h: generic(w, h, "Kamadhenu", "white cow, marigold garland"), True)
slot("R04", "Airavata (white elephant)", "F. Samudra Manthan", "2000x1600", "Community scenes", lambda w, h: generic(w, h, "Airavata", "white elephant, lotus in trunk"), True)
slot("R05", "White horse", "F. Samudra Manthan", "2000x1600", "Morning energy", lambda w, h: generic(w, h, "Uchchaihshravas", "white horse, gentle gallop"), True)
slot("R06", "Wish tree (Parijata)", "F. Samudra Manthan", "1600x2000", "Journal screen", lambda w, h: tree(w / 2, h * .9, 1.5, 21, fruit=True, blossoms=False), True)
slot("R07", "Kaustubha jewel", "F. Samudra Manthan", "1200x1200", "Milestones",
     lambda w, h: f'<path d="M{w*.15:.0f} {h*.25:.0f} Q{w/2} {h*.05:.0f} {w*.85:.0f} {h*.25:.0f}" stroke="{GOLD}" stroke-width="6" fill="none" stroke-dasharray="3 9"/><g filter="url(#rough)"><path d="M{w/2} {h*.3:.0f} L{w*.68:.0f} {h*.45:.0f} L{w*.62:.0f} {h*.7:.0f} L{w*.38:.0f} {h*.7:.0f} L{w*.32:.0f} {h*.45:.0f}Z" fill="#8E1F26"/><path d="M{w/2} {h*.3:.0f} L{w*.68:.0f} {h*.45:.0f} L{w/2} {h*.5:.0f} L{w*.32:.0f} {h*.45:.0f}Z" fill="#C0383F"/></g>', True)
slot("R08", "Conch (Shankha)", "F. Samudra Manthan", "1200x1200", "Call cue, bell",
     lambda w, h: f'<g filter="url(#rough)"><path d="M{w*.15:.0f} {h*.6:.0f} Q{w*.2:.0f} {h*.25:.0f} {w*.55:.0f} {h*.3:.0f} Q{w*.85:.0f} {h*.35:.0f} {w*.85:.0f} {h*.55:.0f} Q{w*.8:.0f} {h*.78:.0f} {w*.45:.0f} {h*.74:.0f} Q{w*.28:.0f} {h*.72:.0f} {w*.15:.0f} {h*.6:.0f}Z" fill="#F4EBD5"/><path d="M{w*.15:.0f} {h*.6:.0f} Q{w*.2:.0f} {h*.25:.0f} {w*.55:.0f} {h*.3:.0f} Q{w*.85:.0f} {h*.35:.0f} {w*.85:.0f} {h*.55:.0f}" fill="none" stroke="{GOLD}" stroke-width="8"/></g><g filter="url(#ink)" stroke="{OCHRE}" stroke-width="4" fill="none"><path d="M{w*.4:.0f} {h*.4:.0f} Q{w*.6:.0f} {h*.44:.0f} {w*.65:.0f} {h*.58:.0f}"/><path d="M{w*.36:.0f} {h*.5:.0f} Q{w*.52:.0f} {h*.54:.0f} {w*.56:.0f} {h*.66:.0f}"/></g>', True)
slot("R09", "Lotus", "F. Samudra Manthan", "1600x1200", "Blessings", lambda w, h: lotus(w / 2, h * .8, 3), True)
slot("R10", "Sharanga (bow)", "F. Samudra Manthan", "1200x2000", "Daily goal",
     lambda w, h: f'<g filter="url(#ink)"><path d="M{w*.55:.0f} {h*.08:.0f} Q{w*.15:.0f} {h*.5:.0f} {w*.55:.0f} {h*.92:.0f}" stroke="{BARK}" stroke-width="14" fill="none" stroke-linecap="round"/><path d="M{w*.55:.0f} {h*.08:.0f} L{w*.55:.0f} {h*.92:.0f}" stroke="{INK}" stroke-width="2.5"/></g><g filter="url(#dry)"><path d="M{w*.55:.0f} {h*.08:.0f} Q{w*.15:.0f} {h*.5:.0f} {w*.55:.0f} {h*.92:.0f}" stroke="{GOLD}" stroke-width="5" fill="none"/></g>', True)
slot("R11", "Mandara and rope", "F. Samudra Manthan", "1600x1600", "Loading: the churn",
     lambda w, h: f'<path d="M{w*.15:.0f} {h*.85:.0f} L{w/2} {h*.12:.0f} L{w*.85:.0f} {h*.85:.0f}Z" fill="{OCHRE}" filter="url(#wash)"/><g filter="url(#dry)"><path d="M{w*.15:.0f} {h*.85:.0f} L{w/2} {h*.12:.0f} L{w*.85:.0f} {h*.85:.0f}Z" fill="#D9B27A" opacity=".7"/></g><g filter="url(#ink)" stroke="{INK}" stroke-width="6" fill="none">' + "".join(f'<path d="M{w*(.26+i*.04):.0f} {h*(.72-i*.1):.0f} Q{w/2} {h*(.8-i*.1):.0f} {w*(.74-i*.04):.0f} {h*(.72-i*.1):.0f}"/>' for i in range(5)) + "</g>", True)
slot("R12", "Kurma (tortoise)", "F. Samudra Manthan", "1600x1200", "Patient loader",
     lambda w, h: f'<g filter="url(#rough)"><path d="M{w*.2:.0f} {h*.7:.0f} Q{w*.2:.0f} {h*.3:.0f} {w/2} {h*.3:.0f} Q{w*.8:.0f} {h*.3:.0f} {w*.8:.0f} {h*.7:.0f}Z" fill="#6F8E5A"/><path d="M{w*.8:.0f} {h*.64:.0f} Q{w*.92:.0f} {h*.6:.0f} {w*.94:.0f} {h*.7:.0f} Q{w*.86:.0f} {h*.75:.0f} {w*.8:.0f} {h*.72:.0f}Z" fill="#B7A06F"/><rect x="{w*.25:.0f}" y="{h*.68:.0f}" width="{w*.1:.0f}" height="{h*.08:.0f}" rx="10" fill="#B7A06F"/><rect x="{w*.62:.0f}" y="{h*.68:.0f}" width="{w*.1:.0f}" height="{h*.08:.0f}" rx="10" fill="#B7A06F"/></g><g filter="url(#ink)" stroke="{INK}" stroke-width="4" fill="none"><path d="M{w*.38:.0f} {h*.7:.0f} L{w*.42:.0f} {h*.34:.0f} M{w/2} {h*.7:.0f} L{w/2} {h*.32:.0f} M{w*.62:.0f} {h*.7:.0f} L{w*.58:.0f} {h*.34:.0f} M{w*.24:.0f} {h*.56:.0f} Q{w/2} {h*.5:.0f} {w*.76:.0f} {h*.56:.0f}"/></g>', True)
slot("Ra", "Ocean (seamless)", "F. Samudra Manthan", "3000x1200", "Churn backgrounds", lambda w, h: water(w, 0, h, 4), False, SEA)
slot("Rb", "The churning", "F. Samudra Manthan", "1920x1080", "Onboarding story",
     lambda w, h: water(w, h * .55, h * .45) + f'<path d="M{w*.35:.0f} {h*.8:.0f} L{w/2} {h*.2:.0f} L{w*.65:.0f} {h*.8:.0f}Z" fill="{OCHRE}" filter="url(#wash)"/>' + "".join(f'<ellipse cx="{w/2}" cy="{h*.75:.0f}" rx="{r*1.8}" ry="{r*.4}" fill="none" stroke="{GOLD}" stroke-width="3" opacity="{1.1-r/160:.2f}"/>' for r in (40, 80, 120, 160)) + "".join(f'<circle cx="{w*x:.0f}" cy="{h*y:.0f}" r="4" fill="#F3E3A5"/>' for x, y in [(.3, .3), (.4, .2), (.6, .25), (.7, .35), (.55, .12)]), False, "#BFD6CC")
slot("Rc", "Dawn after the churning", "F. Samudra Manthan", "1080x1920", "Home (alt)",
     lambda w, h: sun(w / 2, h * .46, w * .26) + water(w, h * .55, h * .45) + lotus(w * .3, h * .7, 1.6) + sage(w * .62, h * .66, w / 1100), False, "#EBD9B4")


def main():
    manifest = {"version": 1, "note": "Generated by make_placeholders.py, updated by sync.py. Status 'final' = a real file in final/.", "assets": []}
    for s in S:
        w, h = wh(s["size"])
        (OUT / f'{s["id"]}.svg').write_text(svg(s["id"], w, h, s["art"](w, h), bg=s["bg"], transparent=s["transparent"]))
        manifest["assets"].append({k: s[k] for k in ("id", "name", "group", "size", "use")} | {
            "placeholder": f'placeholders/{s["id"]}.svg', "final": None, "status": "placeholder"})
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {len(S)} placeholders and manifest.json")


if __name__ == "__main__":
    main()
