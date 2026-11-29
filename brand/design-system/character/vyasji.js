/* Vyas Ji, the character, as a live SVG.
 *
 *   VyasJi.svg({ outfit: 'sindoor', view: 'full' | 'portrait', state: 'resting' }) -> SVG string
 *   VyasJi.mount(el, opts)            renders into el and returns a controller
 *   controller.setState('listening')  resting | listening | speaking | thinking | greeting
 *   controller.setOutfit('shwet')     sindoor | bhagwa | shwet | sardi
 *   controller.setLevel(0..1)         drives the mouth while speaking (voice level)
 *
 * Works in the browser (window.VyasJi) and in Node (module.exports) for exporting static SVGs.
 * States: resting = eyes closed, slow breath. listening = eyes open, blinks, small nods.
 * speaking = eyes half open, mouth follows the voice. thinking = eyes closed, head tilted, brows up.
 * greeting = eyes open, a slow nod. All motion stops for prefers-reduced-motion.
 */
(function (root) {
  const SKIN = '#C98F62', SKIN2 = '#B47A50', SKIN3 = '#9E6640', HAIR = '#F4EFE7', HAIR2 = '#E0D7C9', INK = '#1C1916';
  const LINE = '#2A2018', LW = 3;
  const OL = `stroke="${LINE}" stroke-width="${LW}" stroke-linejoin="round" stroke-linecap="round"`;
  const WOOD = '#8A5A32', WOOD2 = '#6E4628', WOOD3 = '#C9A27A', PEG = '#4A2F1A', BEAD = '#4A3426';

  const OUTFITS = {
    sindoor: { label: 'Sindoor', note: 'Bare chest, sindoor shawl over the left shoulder, cream dhoti',
      dhoti: '#EFE6D6', dhoti2: '#DCCFBA', top: null, upper: SKIN, fore: SKIN,
      drape: { fill: '#9A3B1C', shade: '#7A2A12' }, mat: '#E6D8C2', mat2: '#D6C6AC', thread: true },
    bhagwa: { label: 'Bhagwa', note: 'Saffron robe and a deeper saffron drape',
      dhoti: '#E39444', dhoti2: '#C97A30', top: { fill: '#EDA250', shade: '#D58A3B' }, upper: '#EDA250', fore: SKIN,
      drape: { fill: '#C8602A', shade: '#A14C1F' }, mat: '#E6D8C2', mat2: '#D6C6AC' },
    shwet: { label: 'Shwet', note: 'White kurta and dhoti, a sindoor stole',
      dhoti: '#F7F3EA', dhoti2: '#E2DACB', top: { fill: '#FBF8F1', shade: '#E7E0D2' }, upper: '#FBF8F1', fore: '#FBF8F1',
      stole: { fill: '#9A3B1C', shade: '#7A2A12' }, mat: '#E2D3BB', mat2: '#CDBC9F' },
    sardi: { label: 'Sardi', note: 'Winter: a plum wool shawl over a cream kurta',
      dhoti: '#EFE6D6', dhoti2: '#DCCFBA', top: { fill: '#EFE6D6', shade: '#DCCFBA' }, upper: '#6B2B3F', fore: '#EFE6D6',
      shawl: { fill: '#6B2B3F', shade: '#521F30', edge: '#D8B98A' }, mat: '#E6D8C2', mat2: '#D6C6AC' }
  };

  const f = n => Math.round(n * 10) / 10;

  // A limb as a smooth tapered shape along a polyline (points [[x,y],...], widths per point)
  function limb(pts, ws, fill) {
    const L = [], R = [];
    for (let i = 0; i < pts.length; i++) {
      const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
      let dx = b[0] - a[0], dy = b[1] - a[1]; const len = Math.hypot(dx, dy) || 1; dx /= len; dy /= len;
      const w = ws[i] / 2;
      L.push([pts[i][0] - dy * w, pts[i][1] + dx * w]); R.push([pts[i][0] + dy * w, pts[i][1] - dx * w]);
    }
    let d = `M${f(L[0][0])} ${f(L[0][1])}`;
    for (let i = 1; i < L.length; i++) d += ` L${f(L[i][0])} ${f(L[i][1])}`;
    for (let i = R.length - 1; i >= 0; i--) d += ` L${f(R[i][0])} ${f(R[i][1])}`;
    return `<path d="${d} Z" fill="${fill}" ${OL}/>`;
  }

  function body(o) {
    let s = '';
    // seat and legs
    
    s += `<path d="M84 694 C78 628 120 592 196 588 C240 586 270 598 300 606 C330 598 360 586 404 588 C480 592 522 628 516 694 C430 716 170 716 84 694 Z" fill="${o.dhoti}" ${OL}/>`;
    s += `<path d="M90 690 C170 704 430 704 510 690 C470 676 380 668 300 676 C220 668 130 676 90 690 Z" fill="${o.dhoti2}" opacity=".7"/>`;
    s += `<path d="M120 660 Q190 622 270 640 M330 640 Q410 622 480 660 M200 698 Q300 676 400 698" fill="none" stroke="${o.dhoti2}" stroke-width="3" stroke-linecap="round"/>`;
    // the visible foot, resting on the opposite thigh
    s += `<path d="M316 648 C318 632 342 624 372 624 C394 624 412 630 414 641 C416 651 404 657 390 657 C366 659 334 659 316 652 Z" fill="${SKIN}" ${OL}/><path d="M318 650 C340 646 370 646 392 652" fill="none" stroke="${SKIN2}" stroke-width="2.5" stroke-linecap="round"/>`;
    s += `<path d="M404 630 q7 3 6 12 M396 628 q6 4 5 12" fill="none" stroke="${LINE}" stroke-width="2" stroke-linecap="round"/>`;
    // back hair falling behind the shoulders
    s += `<path d="M246 236 C236 296 232 326 220 350 L380 350 C368 326 364 296 354 236 Z" fill="${HAIR2}"/>`;
    // torso
    const torso = 'M206 348 C194 424 210 526 226 606 L374 606 C390 526 406 424 394 348 C360 322 240 322 206 348 Z';
    s += `<path d="${torso}" fill="${o.top ? o.top.fill : SKIN}" ${OL}/>`;
    s += `<path d="M230 400 C226 470 234 540 244 604 L226 604 C212 530 206 460 214 392 Z" fill="${o.top ? o.top.shade : SKIN2}" opacity=".8"/>`;
    if (!o.top) s += `<path d="M300 440 C296 500 298 560 300 600" fill="none" stroke="${SKIN2}" stroke-width="3" stroke-linecap="round"/><path d="M246 380 Q262 392 280 388 M320 388 Q338 392 354 380" fill="none" stroke="${SKIN2}" stroke-width="2.5" stroke-linecap="round"/>`;
    if (o.top) s += `<path d="M300 400 L300 604" stroke="${o.top.shade}" stroke-width="3" stroke-linecap="round"/>`;
    if (o.thread) s += `<path d="M366 336 L232 590" stroke="${HAIR}" stroke-width="2.2" stroke-linecap="round" opacity=".85"/>`;
    if (o.drape) s += `<path d="M402 344 C370 320 330 318 308 324 L210 556 L214 608 L352 608 C382 540 400 440 402 344 Z" fill="${o.drape.fill}" ${OL}/><path d="M356 360 L270 588 M380 404 L326 594" fill="none" stroke="${o.drape.shade}" stroke-width="3" stroke-linecap="round"/><path d="M308 324 L210 556" stroke="#FFFFFF" stroke-opacity=".28" stroke-width="3" stroke-linecap="round"/>`;
    if (o.stole) s += `<path d="M262 326 C252 400 250 500 254 600 L282 600 C280 500 282 400 288 334 Z" fill="${o.stole.fill}" ${OL}/><path d="M338 326 C348 400 350 500 346 600 L318 600 C320 500 318 400 312 334 Z" fill="${o.stole.fill}" ${OL}/><path d="M268 360 L268 596 M332 360 L332 596" stroke="${o.stole.shade}" stroke-width="2.5"/>`;
    if (o.shawl) s += `<path d="M200 352 C230 318 280 314 300 330 C320 314 370 318 400 352 C412 430 404 520 392 606 L330 606 C334 520 324 430 300 392 C276 430 266 520 270 606 L208 606 C196 520 188 430 200 352 Z" fill="${o.shawl.fill}" ${OL}/><path d="M300 392 C276 430 266 520 270 606 M300 392 C324 430 334 520 330 606" fill="none" stroke="${o.shawl.edge}" stroke-width="3"/><path d="M232 420 L240 600 M368 420 L360 600" stroke="${o.shawl.shade}" stroke-width="3" stroke-linecap="round"/>`;
    // mala
    s += `<g fill="${BEAD}">`;
    for (let i = 0; i <= 14; i++) { const t = i / 14 * 2 - 1; s += `<circle cx="${f(300 + 58 * t)}" cy="${f(350 + 74 * (1 - t * t))}" r="5"/>`; }
    s += '</g>';
    return s;
  }

  function tanpura() {
    let s = `<path d="M182 566 L204 566 L178 112 L162 114 Z" fill="${WOOD2}" ${OL}/>`;
    s += `<ellipse cx="196" cy="612" rx="74" ry="64" fill="${WOOD}" ${OL}/><ellipse cx="180" cy="596" rx="44" ry="36" fill="#9E6B3E"/>`;
    s += `<ellipse cx="198" cy="574" rx="48" ry="13" fill="${WOOD3}"/><rect x="186" y="568" width="24" height="5" rx="2" fill="${WOOD2}"/>`;
    s += `<g stroke="${HAIR}" stroke-width="1.2" opacity=".9">`;
    [0, 1, 2, 3].forEach(i => { s += `<line x1="${190 + i * 5}" y1="570" x2="${165 + i * 3.4}" y2="120"/>`; });
    s += '</g>';
    // pegs, attached to the neck, two per side
    [[132, 'L'], [158, 'R'], [184, 'L'], [210, 'R']].forEach(([y, side]) => {
      const nx = 162 + (y - 114) * (20 / 452) + (side === 'R' ? 16 : 0); // neck edge at y
      s += side === 'L' ? `<rect x="${f(nx - 15)}" y="${y - 3}" width="16" height="6" rx="3" fill="${PEG}"/><circle cx="${f(nx - 16)}" cy="${y}" r="4.5" fill="${PEG}"/>`
                        : `<rect x="${f(nx - 1)}" y="${y - 3}" width="16" height="6" rx="3" fill="${PEG}"/><circle cx="${f(nx + 16)}" cy="${y}" r="4.5" fill="${PEG}"/>`;
    });
    s += `<circle cx="170" cy="108" r="7" fill="#9A3B1C"/>`;
    return s;
  }

  function arms(o) {
    let s = '';
    // his right arm (viewer left), fingers on the strings
    s += `<path d="M232 342 C206 344 192 366 188 400 C184 430 178 450 174 474 C170 492 164 506 162 522 L192 524 C196 506 202 490 208 472 C214 450 222 426 232 404 Z" fill="${o.fore}" ${OL}/>`;
    if (o.upper !== o.fore) s += `<path d="M232 342 C206 344 192 366 188 400 C184 430 180 450 178 468 L210 470 C216 448 222 426 232 404 Z" fill="${o.upper}" ${OL}/>`;
    s += `<path d="M200 380 C196 410 190 440 186 462" fill="none" stroke="${SKIN2}" stroke-width="2.5" stroke-linecap="round" opacity="${o.fore === SKIN ? .8 : 0}"/>`;
    s += `<g transform="translate(176 530) rotate(8) scale(1.35)"><path d="M-14 -10 C-4 -16 12 -14 16 -4 C18 6 12 14 2 16 C-8 17 -16 10 -16 0 Z" fill="${SKIN}" ${OL}/>`;
    [[-10, 12], [-3, 15], [5, 14]].forEach(([dx, dy]) => { s += `<path d="M${dx} ${dy - 6} q-1 10 -4 15" stroke="${LINE}" stroke-width="9" stroke-linecap="round" fill="none"/><path d="M${dx} ${dy - 6} q-1 10 -4 15" stroke="${SKIN}" stroke-width="6" stroke-linecap="round" fill="none"/>`; });
    s += `<path d="M14 0 q8 4 9 12" stroke="${LINE}" stroke-width="9" stroke-linecap="round" fill="none"/><path d="M14 0 q8 4 9 12" stroke="${SKIN}" stroke-width="6" stroke-linecap="round" fill="none"/></g>`;
    // his left arm (viewer right), hand resting on the knee in gyan mudra
    s += `<path d="M368 342 C394 344 408 366 412 400 C416 430 420 456 424 480 C428 510 432 548 440 584 L414 592 C408 556 402 520 396 488 C392 462 380 430 368 404 Z" fill="${o.fore}" ${OL}/>`;
    if (o.upper !== o.fore) s += `<path d="M368 342 C394 344 408 366 412 400 C416 430 420 452 422 472 L392 474 C388 452 380 430 368 404 Z" fill="${o.upper}" ${OL}/>`;
    s += `<g transform="translate(436 594) rotate(10) scale(1.3)"><path d="M-18 -6 C-12 -14 10 -14 18 -6 C22 2 16 10 4 11 C-8 12 -18 6 -18 -6 Z" fill="${SKIN}" ${OL}/>`;
    [[16, -4], [18, 2], [14, 8]].forEach(([x, y]) => { s += `<path d="M${x} ${y} l16 4" stroke="${LINE}" stroke-width="9" stroke-linecap="round"/><path d="M${x} ${y} l16 4" stroke="${SKIN}" stroke-width="6" stroke-linecap="round"/>`; });
    s += `<circle cx="-8" cy="-2" r="5.5" fill="${SKIN}" stroke="${LINE}" stroke-width="2.4"/></g>`;
    return s;
  }

  function head() {
    let s = `<g class="vj-head">`;
    s += `<ellipse cx="250" cy="230" rx="9" ry="16" fill="${SKIN2}" ${OL}/><ellipse cx="350" cy="230" rx="9" ry="16" fill="${SKIN2}" ${OL}/>`;
    s += `<ellipse cx="300" cy="222" rx="50" ry="60" fill="${SKIN}" ${OL}/>`;
    s += `<ellipse cx="272" cy="246" rx="14" ry="9" fill="#D69C70" opacity=".6"/><ellipse cx="328" cy="246" rx="14" ry="9" fill="#D69C70" opacity=".6"/>`;
    s += `<path d="M248 228 C242 164 268 142 300 142 C332 142 358 164 352 228 C346 194 332 174 300 172 C268 174 254 194 248 228 Z" fill="${HAIR}" ${OL}/>`;
    s += `<ellipse cx="300" cy="132" rx="28" ry="23" fill="${HAIR}" ${OL}/><path d="M276 138 Q300 148 324 138" fill="none" stroke="${BEAD}" stroke-width="3" stroke-linecap="round" opacity=".7"/>`;
    s += `<path d="M300 180 L300 200" stroke="#9A3B1C" stroke-width="4" stroke-linecap="round"/><circle cx="300" cy="206" r="3.2" fill="#9A3B1C"/>`;
    s += `<g class="vj-brows"><path d="M266 208 Q281 198 294 206 M306 206 Q319 198 334 208" fill="none" stroke="${HAIR}" stroke-width="7" stroke-linecap="round"/></g>`;
    // eyes: closed arcs and open eyes; CSS shows one or the other
    s += `<g class="vj-eyes-closed"><path d="M272 222 Q282 229 292 222 M308 222 Q318 229 328 222" fill="none" stroke="${INK}" stroke-width="2.6" stroke-linecap="round"/></g>`;
    s += `<g class="vj-eyes-open">`;
    [[282, 222], [318, 222]].forEach(([x, y]) => {
      s += `<g class="vj-eye" style="transform-origin:${x}px ${y}px"><path d="M${x - 11} ${y} Q${x} ${y - 8} ${x + 11} ${y} Q${x} ${y + 6} ${x - 11} ${y} Z" fill="#FBF7F0"/><circle cx="${x}" cy="${y}" r="4.6" fill="#2B1D14"/><circle cx="${x + 1.4}" cy="${y - 1.4}" r="1.2" fill="#FFF"/><path d="M${x - 12} ${y} Q${x} ${y - 9} ${x + 12} ${y}" fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="round"/></g>`;
    });
    s += `</g>`;
    s += `<path d="M300 218 Q295 242 303 248" fill="none" stroke="${SKIN3}" stroke-width="2.4" stroke-linecap="round"/>`;
    // mouth sits under the moustache; it opens with the voice level
    s += `<ellipse class="vj-mouth" cx="300" cy="273" rx="9" ry="3" fill="#5A2E22"/>`;
    s += `<path d="M252 242 C250 294 268 344 300 394 C332 344 350 294 348 242 C340 264 326 280 300 282 C274 280 260 264 252 242 Z" fill="${HAIR}" ${OL}/>`;
    s += `<path d="M284 304 Q291 346 300 380 M316 304 Q309 346 300 380 M268 278 Q276 314 288 336 M332 278 Q324 314 312 336" fill="none" stroke="${HAIR2}" stroke-width="2.4" stroke-linecap="round"/>`;
    s += `<path d="M300 256 C288 251 272 255 260 270 C276 265 290 265 300 262 C310 265 324 265 340 270 C328 255 312 251 300 256 Z" fill="${HAIR}"/>`;
    s += `</g>`;
    return s;
  }

  const STYLE = `<style>
    .vj-char .vj-breath{transform-origin:300px 700px;animation:vjBreath 5s ease-in-out infinite}
    .vj-char .vj-head{transform-origin:300px 300px;transition:transform .6s cubic-bezier(.4,0,.2,1)}
    .vj-char .vj-brows{transition:transform .5s}
    .vj-char .vj-eyes-open{display:none}
    .vj-char.is-listening .vj-eyes-open,.vj-char.is-speaking .vj-eyes-open,.vj-char.is-greeting .vj-eyes-open{display:inline}
    .vj-char.is-listening .vj-eyes-closed,.vj-char.is-speaking .vj-eyes-closed,.vj-char.is-greeting .vj-eyes-closed{display:none}
    .vj-char .vj-eye{animation:vjBlink 4.6s infinite}
    .vj-char.is-speaking .vj-eye{transform:scaleY(.82)}
    .vj-char.is-listening .vj-head{animation:vjNod 3.2s ease-in-out infinite}
    .vj-char.is-greeting .vj-head{animation:vjNod 2.4s ease-in-out 1}
    .vj-char.is-speaking .vj-head{animation:vjBob 2.8s ease-in-out infinite}
    .vj-char.is-thinking .vj-head{transform:rotate(-5deg)}
    .vj-char.is-thinking .vj-brows{transform:translateY(-3px)}
    .vj-char.is-thinking .vj-breath{animation-duration:7s}
    .vj-char .vj-mouth{transform-origin:300px 273px;transform:scaleY(var(--vj-mouth,1));transition:transform .08s linear}
    @keyframes vjBreath{50%{transform:translateY(-1.5px) scaleY(1.006)}}
    @keyframes vjBlink{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.08)}}
    @keyframes vjNod{0%,100%{transform:rotate(0)}40%{transform:rotate(1.5deg) translateY(2px)}60%{transform:rotate(0) translateY(0)}}
    @keyframes vjBob{0%,100%{transform:translateY(0)}50%{transform:translateY(1.5px) rotate(-.6deg)}}
    @media (prefers-reduced-motion:reduce){.vj-char *{animation:none!important;transition:none!important}}
  </style>`;

  const VIEWS = {
    full: { box: '0 70 600 680', bg: true },
    scene: { box: '24 150 552 596', bg: true },
    portrait: { box: '176 92 248 248', bg: true, clip: true }
  };

  /* The lotus: translucent coral petals that deepen where they overlap. Used behind Vyas Ji and for blessings. */
  function lotus(o) {
    o = Object.assign({ x: 120, y: 200, scale: .4, colour: '#EC7468', fid: 'l' }, o || {});
    const P = [[0, 470, 92], [-24, 420, 100], [24, 420, 100], [-46, 350, 106], [46, 350, 106], [-68, 290, 112], [68, 290, 112], [-84, 250, 118], [84, 250, 118]];
    let g = `<g transform="translate(${o.x} ${o.y}) scale(${o.scale})" style="mix-blend-mode:multiply">`;
    P.forEach(([a, L, w]) => {
      const d = `M0 0 C${-w} ${-L * .26} ${-w * .9} ${-L * .7} ${-w * .12} ${-L * .93} L0 ${-L} L${w * .12} ${-L * .93} C${w * .9} ${-L * .7} ${w} ${-L * .26} 0 0 Z`;
      let veins = '';
      for (let v = -3; v <= 3; v++) veins += `<path d="M0 0 Q${f(v * w * .22)} ${f(-L * .55)} ${f(v * w * .06)} ${f(-L * .96)}" fill="none" stroke="#D85A50" stroke-width="1.2" opacity=".28"/>`;
      g += `<g transform="rotate(${a})"><path d="${d}" fill="${o.colour}" opacity=".30"/>${veins}</g>`;
    });
    return g + `</g>`;
  }

  function svg(opts) {
    opts = opts || {};
    const o = OUTFITS[opts.outfit] || OUTFITS.sindoor, v = VIEWS[opts.view] || VIEWS.full, state = opts.state || 'resting';
    const SUN = '#D46F55', GOLD = '#DDA53C', GOLD2 = '#F0CB78', PAPER = '#F7F0E3', RUG = '#A8432A', RUG2 = '#8C3420';
    const fid = opts.id || 'x';
    const HY = 362;
    const defs = `<defs>
      <filter id="vjBrush-${fid}" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="2" seed="7" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="6"/></filter>
      <filter id="vjDry-${fid}" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".9 .12" numOctaves="2" seed="4" result="t"/><feColorMatrix in="t" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.1 1.45" result="m"/><feComposite in="SourceGraphic" in2="m" operator="in" result="d"/><feTurbulence type="fractalNoise" baseFrequency=".03" numOctaves="2" seed="9" result="n2"/><feDisplacementMap in="d" in2="n2" scale="5"/></filter>
      <filter id="vjSun-${fid}" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="3" seed="2" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="12"/></filter>
      <filter id="vjGrain-${fid}"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="5"/><feColorMatrix values="0 0 0 0 .45  0 0 0 0 .38  0 0 0 0 .28  0 0 0 .14 0"/></filter>
    </defs>`;
    let halo = `<circle cx="300" cy="236" r="150" fill="${SUN}" opacity=".9"/>`;
    if (!v.clip) {
      let bg = `<rect x="0" y="70" width="600" height="680" fill="${PAPER}"/><rect x="0" y="70" width="600" height="680" filter="url(#vjGrain-${fid})"/>`;
      // translucent lotus rising behind him: overlapping coral petals, multiplied, with fine veins
      const petals = lotus({ x: 300, y: 650, scale: 1, fid });
      // brushy terracotta sun
      const sun = `<g filter="url(#vjSun-${fid})"><circle cx="300" cy="${HY}" r="122" fill="${SUN}"/><circle cx="288" cy="${HY - 12}" r="92" fill="#DC7C60" opacity=".45"/></g>`;
      // ink peepal branch, veined heart-shaped leaves
      const leaf = (x, y, r, sc, dark) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${sc})"><path d="M0 0 C-4 -6 -22 -14 -24 -32 C-26 -48 -12 -56 0 -46 C12 -56 26 -48 24 -32 C22 -14 4 -6 0 0 Z M0 -46 C0 -54 2 -60 6 -66" fill="${dark ? LINE : PAPER}" stroke="${LINE}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>${dark ? '' : `<path d="M0 -4 L0 -42 M0 -14 L-12 -24 M0 -14 L12 -24 M0 -26 L-14 -36 M0 -26 L14 -36" fill="none" stroke="${LINE}" stroke-width="1.4" stroke-linecap="round" opacity=".7"/>`}</g>`;
      let branch = `<g filter="url(#vjBrush-${fid})"><path d="M-6 222 C40 196 84 170 132 140 C164 120 190 104 222 92 M84 170 C92 150 96 136 104 116 M140 136 C150 152 166 160 186 166 M170 114 C176 98 186 88 200 80" fill="none" stroke="${LINE}" stroke-width="5" stroke-linecap="round"/></g>`;
      branch += leaf(40, 214, 200, .9) + leaf(70, 186, 160, .85) + leaf(104, 118, 0, .8) + leaf(120, 152, 200, .75, true) + leaf(186, 168, 220, .8) + leaf(200, 80, 20, .75) + leaf(226, 94, 70, .7) + leaf(160, 128, -30, .7);
      // rug with gold border and fringe
      let rug = `<path d="M120 680 L480 680 L520 738 L80 738 Z" fill="${RUG}" stroke="${LINE}" stroke-width="3" stroke-linejoin="round"/><path d="M138 688 L462 688 L494 730 L106 730 Z" fill="none" stroke="${GOLD}" stroke-width="3"/>`;
      for (let k = 0; k < 9; k++) { const y = 684 + k * 6.2; rug += `<path d="M${f(120 - (y - 680) * .69)} ${f(y)} l-16 2 M${f(480 + (y - 680) * .69)} ${f(y)} l16 2" stroke="${LINE}" stroke-width="2.4" stroke-linecap="round"/>`; }
      rug += `<ellipse cx="300" cy="712" rx="160" ry="14" fill="${RUG2}" opacity=".8"/>`;
      halo = defs + bg + sun + petals + rug; // peepal branch off until the leaf illustration arrives
    } else {
      halo = defs + `<rect x="150" y="70" width="300" height="300" fill="${PAPER}"/><g filter="url(#vjSun-${fid})"><circle cx="300" cy="236" r="150" fill="${SUN}"/></g>`;
    }
    const fig = `<g class="vj-breath">${body(o)}${v.clip ? '' : tanpura()}${arms(o)}${head()}</g>`;
    const inner = halo + (v.clip ? fig : `<g transform="translate(84 202) scale(.72)">${fig}</g>`);
    const clip = v.clip ? `<defs><clipPath id="vjc-${opts.id || 'p'}"><circle cx="300" cy="216" r="124"/></clipPath></defs><g clip-path="url(#vjc-${opts.id || 'p'})">${inner}</g>` : inner;
    let out = clip;
    if (opts.static) {
      const open = ['listening', 'speaking', 'greeting'].includes(state);
      out = out.replace(open ? /<g class="vj-eyes-closed">.*?<\/g>/ : /<g class="vj-eyes-open">(?:<g class="vj-eye".*?<\/g>)+<\/g>/, '');
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${v.box}" class="vj-char is-${state}" role="img" aria-label="Vyas Ji"${opts.static ? ` width="${v.box.split(' ')[2]}" height="${v.box.split(' ')[3]}"` : ''}>${opts.static ? '' : STYLE}${out}</svg>`;
  }

  function mount(el, opts) {
    opts = Object.assign({ outfit: 'sindoor', view: 'full', state: 'resting', id: Math.random().toString(36).slice(2, 7) }, opts || {});
    const draw = () => { el.innerHTML = svg(opts); };
    draw();
    const node = () => el.querySelector('svg');
    return {
      setState(s) { opts.state = s; const n = node(); n.setAttribute('class', 'vj-char is-' + s); if (s !== 'speaking') n.style.removeProperty('--vj-mouth'); },
      setOutfit(k) { opts.outfit = k; draw(); },
      setLevel(l) { node().style.setProperty('--vj-mouth', (1 + Math.max(0, Math.min(1, l)) * 2.4).toFixed(2)); },
      get state() { return opts.state; }, get outfit() { return opts.outfit; }
    };
  }

  /* The mark: Vyas Ji's head in one line weight, inside the sindoor sun. */
  function mark(opts) {
    opts = Object.assign({ bg: '#9A3B1C', fg: '#FBF8F3', line: '#9A3B1C', size: 240, round: true, id: 'm' }, opts || {});
    const { bg, fg, line } = opts, cid = 'vjm-' + opts.id;
    const shape = opts.round ? `<circle cx="120" cy="120" r="120" fill="${bg}"/>` : `<rect width="240" height="240" rx="54" fill="${bg}"/>`;
    const clip = opts.round ? `<circle cx="120" cy="120" r="120"/>` : `<rect width="240" height="240" rx="54"/>`;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" width="${opts.size}" height="${opts.size}" role="img" aria-label="Vyas Ji"><defs><clipPath id="${cid}">${clip}</clipPath></defs>${shape}
<g clip-path="url(#${cid})">
<path d="M18 252 C24 206 66 182 120 182 C174 182 216 206 222 252 Z" fill="${fg}" opacity=".9"/>
<g fill="${fg}">
<ellipse cx="120" cy="44" rx="21" ry="17"/>
<path d="M80 106 C76 64 96 50 120 50 C144 50 164 64 160 106 C162 140 150 170 120 214 C90 170 78 140 80 106 Z"/>
</g>
<g fill="none" stroke="${line}" stroke-linecap="round" stroke-linejoin="round">
<path d="M101 48 Q120 56 139 48" stroke-width="3.4"/>
<path d="M86 82 C95 70 108 67 120 67 C132 67 145 70 154 82" stroke-width="3.6"/>
<path d="M120 74 L120 90" stroke-width="5"/>
<path d="M99 106 Q107 113 115 106 M125 106 Q133 113 141 106" stroke-width="3.6"/>
<path d="M92 130 C104 124 113 124 120 128 C127 124 136 124 148 130" stroke-width="3.8"/>
<path d="M111 150 Q115 176 120 198 M129 150 Q125 176 120 198 M98 140 Q104 160 112 172 M142 140 Q136 160 128 172" stroke-width="2.6" opacity=".5"/>
</g></g></svg>`;
  }

  const api = { svg, mount, mark, lotus: (o) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-300 -490 600 600" role="img" aria-label="Lotus">${lotus(Object.assign({ x: 0, y: 0, scale: 1 }, o || {}))}</svg>`, OUTFITS, STATES: ['resting', 'listening', 'speaking', 'thinking', 'greeting'] };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.VyasJi = api;
})(typeof window !== 'undefined' ? window : globalThis);
