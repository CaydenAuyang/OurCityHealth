// The OurCityHealth mark: direction A, the ring (Cayden picked it on 2026-12-10; B and C are
// dropped). Three arcs round one light, the way the globe rings every city that has a page. The
// arcs keep the site's line styles and colours: official solid, news dashed, search dotted. The
// light is a city's sodium light.
//
// Not in the site yet: Cayden picks the wordmark first (build-sheet.mjs).
//
// The geometry is built, not drawn by eye, so the three arcs are the same length and the three
// gaps the same width. Each arc fills the same angle, measured from its first ink to its last:
// the solid arc and the dashes have round ends, so each piece is shortened by half the stroke at
// either end, and the dots are placed so the first and last touch the arc's ends. Dashes and dots
// are separate shapes, not a dash pattern, so no renderer can end an arc on half a dash.
//
// Three optical cuts on a 48 unit square:
// - `tile`, the favicon. Drawn for 16 px, where a unit is a third of a pixel: a 2 px stroke, two
//   dashes and three dots (the most that stay apart at that size), gaps of at least 1.3 px. It
//   fills a night square with rounded corners.
// - `mark`, the masthead (32 to 40 px): three dashes and five dots.
// - `big`, lockups of 64 px and more: the same counts, lighter strokes.

export const NIGHT = { o: '#ffffff', n: '#ffb23f', s: '#5b9bf0', core: '#fff3d6', glow: '#ffb23f', bg: '#05070d' };
export const DAY = { o: '#0c1524', n: '#b06e00', s: '#2466cc', core: '#d98a00', glow: null, bg: '#f3f6fa' };

// Units of the 48 unit square: radius, stroke, dot, gap between arcs, gap inside the dashed arc,
// how many dashes and dots, the light's core and glow.
export const CUTS = {
  tile: { r: 16.5, w: 6, dot: 6.3, gap: 7.5, dashGap: 4.5, dashes: 2, dots: 3, core: 4.5, glow: 0 },
  mark: { r: 19, w: 3.3, dot: 4.1, gap: 6.5, dashGap: 3.3, dashes: 3, dots: 5, core: 3.4, glow: 9.5 },
  big: { r: 19.5, w: 2, dot: 2.7, gap: 5.5, dashGap: 2.6, dashes: 3, dots: 5, core: 2.8, glow: 9 },
};

const f = (n) => Number(n.toFixed(3));
const C = 24;
const pt = (r, a) => [C + r * Math.cos((a * Math.PI) / 180), C + r * Math.sin((a * Math.PI) / 180)];
/** A clockwise arc of radius r from angle a0 to a1, in degrees. */
const arcPath = (r, a0, a1) => {
  const [x0, y0] = pt(r, a0);
  const [x1, y1] = pt(r, a1);
  return `M${f(x0)} ${f(y0)}A${f(r)} ${f(r)} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${f(x1)} ${f(y1)}`;
};
const deg = (len, r) => (len / r) * (180 / Math.PI);

let uid = 0;
/** A city's light: a warm core, and by night a soft sodium glow round it. */
function light(c, k) {
  const core = `<circle cx="${C}" cy="${C}" r="${f(k.core)}" fill="${c.core}"/>`;
  if (!c.glow || !k.glow) return core;
  const id = `och-glow-${++uid}`;
  return (
    `<defs><radialGradient id="${id}"><stop offset="0" stop-color="${c.glow}" stop-opacity="0.7"/><stop offset="0.45" stop-color="${c.glow}" stop-opacity="0.2"/><stop offset="1" stop-color="${c.glow}" stop-opacity="0"/></radialGradient></defs>` +
    `<circle cx="${C}" cy="${C}" r="${f(k.glow)}" fill="url(#${id})"/>` +
    core
  );
}

/**
 * The three arcs' ink, as angles. Each arc takes a third of the circle less one gap; the gaps sit
 * at twelve, four and eight o'clock, so the solid arc runs from twelve to four, the dashed arc
 * along the bottom and the dotted arc from eight back to twelve.
 */
export function layout(cut) {
  const k = CUTS[cut];
  const gapDeg = deg(k.gap, k.r);
  const span = 120 - gapDeg;
  const start = (i) => -90 + 120 * i + gapDeg / 2;
  const cap = deg(k.w / 2, k.r);
  // Solid: one piece, its round ends inside the arc's angle.
  const solid = [[start(0) + cap, start(0) + span - cap]];
  // Dashed: pieces of equal length with equal gaps, the first and last ink on the arc's ends.
  const inner = deg(k.dashGap, k.r);
  const dashLen = (span - inner * (k.dashes - 1)) / k.dashes;
  const dashes = Array.from({ length: k.dashes }, (_, j) => {
    const a = start(1) + j * (dashLen + inner);
    return [a + cap, a + dashLen - cap];
  });
  // Dotted: dots with equal spacing, the first and last touching the arc's ends.
  const inset = deg(k.dot / 2, k.r);
  const step = (span - 2 * inset) / (k.dots - 1);
  const dots = Array.from({ length: k.dots }, (_, j) => start(2) + inset + j * step);
  return { k, span, gapDeg, solid, dashes, dots, start, cap, inset };
}

/** The ring's shapes for one cut, in one palette. */
export function ring(c, cut = 'mark') {
  const { k, solid, dashes, dots } = layout(cut);
  const stroke = (col) => `fill="none" stroke="${col}" stroke-width="${f(k.w)}" stroke-linecap="round"`;
  const dot = (a) => {
    const [x, y] = pt(k.r, a);
    return `<circle cx="${f(x)}" cy="${f(y)}" r="${f(k.dot / 2)}"/>`;
  };
  return (
    solid.map(([a, b]) => `<path d="${arcPath(k.r, a, b)}" ${stroke(c.o)}/>`).join('') +
    `<g ${stroke(c.n)}>${dashes.map(([a, b]) => `<path d="${arcPath(k.r, a, b)}"/>`).join('')}</g>` +
    `<g fill="${c.s}">${dots.map(dot).join('')}</g>` +
    light(c, k)
  );
}

/** The masthead's mark until now (three stacked lines), for comparison only. */
export function stacked(c) {
  const k = { o: `stroke="${c.o}" stroke-width="3.6"`, n: `stroke="${c.n}" stroke-width="3.6" stroke-dasharray="7.5 4.5"`, s: `stroke="${c.s}" stroke-width="4.6" stroke-linecap="round" stroke-dasharray="0.1 6.6"` };
  return `<g fill="none"><line x1="3" x2="45" y1="13" y2="13" ${k.o}/><line x1="3" x2="45" y1="24" y2="24" ${k.n}/><line x1="4.5" x2="45" y1="35" y2="35" ${k.s}/></g>`;
}

/** The mark as an SVG element string, cut for its size unless a cut is named. */
export function svg(c, { size = 48, cut = size >= 64 ? 'big' : 'mark', title } = {}) {
  const t = title ? `<title>${title}</title>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="${size}" height="${size}" ${title ? 'role="img"' : 'aria-hidden="true"'}>${t}${ring(c, cut)}</svg>`;
}

/** The favicon: the tile cut, filling a night square with rounded corners. */
export function tile({ size = 32 } = {}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="${size}" height="${size}" aria-hidden="true"><rect width="48" height="48" rx="10.5" fill="${NIGHT.bg}"/>${ring(NIGHT, 'tile')}</svg>`;
}
