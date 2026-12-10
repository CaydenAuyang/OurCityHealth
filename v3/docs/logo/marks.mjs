// Three directions for the OurCityHealth mark (Cayden, 2026-12-10). None is in the site yet:
// he picks from the comparison sheet first (build-sheet.mjs). Each mark is drawn on a 48 unit
// square at three optical sizes: `tile` for a favicon (heavier strokes, fewer dashes, filling a
// night tile with rounded corners), `mark` for the masthead, and `big` for large lockups, where
// the strokes are lighter so the dashes and dots stay fine.
//
// The voices keep the site's own line styles and colours: official solid, news dashed, search
// dotted. The point of light is a city's sodium light, as on the globe.

export const NIGHT = { o: '#ffffff', n: '#ffb23f', s: '#5b9bf0', core: '#fff6e2', glow: '#ffb23f', bg: '#05070d', ring: 'rgb(255 255 255 / 0.55)' };
export const DAY = { o: '#0c1524', n: '#b06e00', s: '#2466cc', core: '#d98a00', glow: null, bg: '#f3f6fa', ring: 'rgb(12 21 36 / 0.45)' };

const f = (n) => Number(n.toFixed(2));
let uid = 0;

/** A city's light: a warm core, and by night a soft sodium glow around it. */
function light(x, y, core, glowR, c) {
  if (!c.glow) return `<circle cx="${x}" cy="${y}" r="${f(core)}" fill="${c.core}"/>`;
  const id = `och-glow-${++uid}`;
  return (
    `<defs><radialGradient id="${id}"><stop offset="0" stop-color="${c.glow}" stop-opacity="0.75"/><stop offset="0.45" stop-color="${c.glow}" stop-opacity="0.22"/><stop offset="1" stop-color="${c.glow}" stop-opacity="0"/></radialGradient></defs>` +
    `<circle cx="${x}" cy="${y}" r="${f(glowR)}" fill="url(#${id})"/>` +
    `<circle cx="${x}" cy="${y}" r="${f(core)}" fill="${c.core}"/>`
  );
}

/** The three strokes, in the site's styles, scaled to a weight. */
function strokes(c, w, small = false) {
  return {
    o: `fill="none" stroke="${c.o}" stroke-width="${f(w)}" stroke-linecap="round"`,
    n: `fill="none" stroke="${c.n}" stroke-width="${f(w)}" stroke-dasharray="${small ? `${f(w * 1.25)} ${f(w * 0.95)}` : `${f(w * 1.7)} ${f(w * 1.15)}`}" stroke-linecap="butt"`,
    s: `fill="none" stroke="${c.s}" stroke-width="${f(w * 1.2)}" stroke-dasharray="0.01 ${f(w * (small ? 1.75 : 1.85))}" stroke-linecap="round"`,
  };
}

const arc = (cx, cy, r, a0, a1) => {
  const p = (a) => [f(cx + r * Math.cos((a * Math.PI) / 180)), f(cy + r * Math.sin((a * Math.PI) / 180))];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  return `M${x0} ${y0}A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1} ${y1}`;
};

/* ---------- A. The ring: three arcs round one light, as the globe rings a city with a page ---------- */
const W = { tile: 1.7, mark: 1.15, big: 0.66 };
function ring(c, cut) {
  const small = cut === 'tile';
  const r = small ? 16.5 : 15;
  const w = 2.6 * W[cut];
  const gap = small ? 26 : 16;
  const k = strokes(c, w, small);
  const seg = (i) => arc(24, 24, r, -90 + 120 * i + gap / 2, -90 + 120 * (i + 1) - gap / 2);
  return (
    `<path d="${seg(0)}" ${k.o}/>` +
    `<path d="${seg(1)}" ${k.n}/>` +
    `<path d="${seg(2)}" ${k.s}/>` +
    light(24, 24, small ? 5.4 : 4, small ? 10 : 10.5, c)
  );
}

/* ---------- B. Three threads: the voices run in from three places and meet at one light ---------- */
function threads(c, cut) {
  const small = cut === 'tile';
  const w = 2.5 * (small ? 1.6 : W[cut]);
  const k = strokes(c, w, small);
  const L = small ? [37, 11] : [36, 12];
  const p = small
    ? [
        `M5 26C16 26 29 21 ${L}`,
        `M7 35.5C19 35.5 31 27 ${L}`,
        `M11 44C22 43.5 33 33 ${L}`,
      ]
    : [
        `M4 28C16 28 29 23 ${L}`,
        `M7 37C19 37 31 29 ${L}`,
        `M11.5 45C23 44.5 33 34 ${L}`,
      ];
  return (
    `<path d="${p[0].replace(/,/g, ' ')}" ${k.o}/>` +
    `<path d="${p[1].replace(/,/g, ' ')}" ${k.n}/>` +
    `<path d="${p[2].replace(/,/g, ' ')}" ${k.s}/>` +
    light(L[0], L[1], small ? 5.4 : 4, small ? 10.5 : 10, c)
  );
}

/* ---------- C. Where they meet: the three voices cross at one city's light and part again ---------- */
function meet(c, cut) {
  const small = cut === 'tile';
  const w = 2.5 * (small ? 1.6 : W[cut]);
  const k = strokes(c, w, small);
  // Three curves through one point, each leaving at its own angle: where the voices agree they
  // meet, and on either side of the city they part, as the lines of a city's score do.
  const e = small ? [5, 43] : [3, 45];
  const d = small ? [13, 6.5] : [14, 8];
  const L = [24, 24];
  const p = [
    `M${e[0]} ${L[1] + d[0]}C${e[0] + 9} ${L[1] + d[0]} ${L[0] - 8} ${L[1] + 2} ${L[0]} ${L[1]}S${e[1] - 9} ${L[1] - d[0]} ${e[1]} ${L[1] - d[0]}`,
    `M${e[0]} ${L[1] - d[1]}C${e[0] + 10} ${L[1] - d[1]} ${L[0] - 9} ${L[1]} ${L[0]} ${L[1]}S${e[1] - 10} ${L[1] + d[1]} ${e[1]} ${L[1] + d[1]}`,
    `M${e[0] + 2} ${L[1] - d[0] - 3}C${e[0] + 10} ${L[1] - d[0] - 3} ${L[0] - 6} ${L[1] - 4} ${L[0]} ${L[1]}S${e[1] - 8} ${L[1] + d[0] + 3} ${e[1] - 2} ${L[1] + d[0] + 3}`,
  ];
  return (
    `<path d="${p[0]}" ${k.o}/>` +
    `<path d="${p[1]}" ${k.n}/>` +
    `<path d="${p[2]}" ${k.s}/>` +
    light(L[0], L[1], small ? 5.4 : 4, small ? 10.5 : 10, c)
  );
}

/* ---------- Now: the masthead's mark today, for comparison ---------- */
function stacked(c) {
  const k = { o: `stroke="${c.o}" stroke-width="3.6"`, n: `stroke="${c.n}" stroke-width="3.6" stroke-dasharray="7.5 4.5"`, s: `stroke="${c.s}" stroke-width="4.6" stroke-linecap="round" stroke-dasharray="0.1 6.6"` };
  return `<g fill="none"><line x1="3" x2="45" y1="13" y2="13" ${k.o}/><line x1="3" x2="45" y1="24" y2="24" ${k.n}/><line x1="4.5" x2="45" y1="35" y2="35" ${k.s}/></g>`;
}

export const DIRECTIONS = [
  {
    id: 'ring',
    letter: 'A',
    name: 'The ring',
    idea: 'Three arcs round one light, the way the globe rings every city that has a page. Solid, dashed and dotted are the three voices; the light is the city.',
    draw: ring,
  },
  {
    id: 'threads',
    letter: 'B',
    name: 'Three threads',
    idea: 'The three voices run in from different places and meet at one point of light, as the lines on the front door run from the key to a city.',
    draw: threads,
  },
  {
    id: 'meet',
    letter: 'C',
    name: 'Where they meet',
    idea: 'The three voices cross at one city’s light and part again on either side, the way the lines of a city’s score come together and leave a gap where they disagree.',
    draw: meet,
  },
];

export const NOW = { id: 'now', name: 'Now', draw: (c) => stacked(c) };

/** The mark as an SVG element string, cut for its size unless a cut is named. */
export function svg(dir, c, { size = 48, cut = size > 64 ? 'big' : 'mark', title } = {}) {
  const t = title ? `<title>${title}</title>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="${size}" height="${size}" ${title ? 'role="img"' : 'aria-hidden="true"'}>${t}${dir.draw(c, cut)}</svg>`;
}

/** The favicon: the tile cut, filling a night square with rounded corners. */
export function tile(dir, { size = 32 } = {}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="${size}" height="${size}" aria-hidden="true"><rect width="48" height="48" rx="10.5" fill="${NIGHT.bg}"/>${dir.draw(NIGHT, 'tile')}</svg>`;
}
