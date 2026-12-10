// The mark's geometry: three arcs round one light, the way the globe rings every city that has a
// page. Solid for the official figures, dashed for the news, dotted for search. Cayden picked it
// on 2026-12-10 (the sheet and its reasons are in v3/docs/logo, which draws from this file too).
//
// Built from numbers, not by eye, so the three arcs are the same length and the three gaps the
// same width: each arc fills the same angle from its first ink to its last. The solid arc and the
// dashes have round ends, so each piece is shortened by half the stroke at either end, and the
// dots are placed so the first and last touch the arc's ends. Dashes and dots are separate shapes,
// not a dash pattern, so no renderer can end an arc on half a dash.
//
// Three optical cuts on a 48 unit square:
// - tile: the favicon, drawn for 16 px (a unit is a third of a pixel): a 2 px stroke, two dashes
//   and three dots, the most that stay apart at that size.
// - mark: the masthead, 32 to 40 px: three dashes and five dots.
// - big: 64 px and more, the same counts with lighter strokes.

/** Units of the 48 unit square: radius, stroke, dot, gap between arcs, gap inside the dashed arc,
 * how many dashes and dots, the light's core and glow. */
export const CUTS = {
  tile: { r: 16.5, w: 6, dot: 6.3, gap: 7.5, dashGap: 4.5, dashes: 2, dots: 3, core: 4.5, glow: 0 },
  mark: { r: 19, w: 3.3, dot: 4.1, gap: 6.5, dashGap: 3.3, dashes: 3, dots: 5, core: 3.4, glow: 9.5 },
  big: { r: 19.5, w: 2, dot: 2.7, gap: 5.5, dashGap: 2.6, dashes: 3, dots: 5, core: 2.8, glow: 9 },
};

const C = 24;
/** @param {number} n */
const f = (n) => Number(n.toFixed(3));
/** @param {number} r @param {number} a */
const pt = (r, a) => [C + r * Math.cos((a * Math.PI) / 180), C + r * Math.sin((a * Math.PI) / 180)];
/** A clockwise arc of radius r from angle a0 to a1, in degrees. @param {number} r @param {number} a0 @param {number} a1 */
const arc = (r, a0, a1) => {
  const [x0, y0] = pt(r, a0);
  const [x1, y1] = pt(r, a1);
  return `M${f(x0)} ${f(y0)}A${f(r)} ${f(r)} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${f(x1)} ${f(y1)}`;
};
/** @param {number} len @param {number} r */
const deg = (len, r) => (len / r) * (180 / Math.PI);

/**
 * The three arcs' ink, as angles. Each arc takes a third of the circle less one gap; the gaps sit
 * at twelve, four and eight o'clock, so the solid arc runs from twelve to four, the dashed arc
 * along the bottom and the dotted arc from eight back to twelve.
 * @param {keyof typeof CUTS} cut
 */
export function layout(cut) {
  const k = CUTS[cut];
  const gapDeg = deg(k.gap, k.r);
  const span = 120 - gapDeg;
  /** @param {number} i */
  const start = (i) => -90 + 120 * i + gapDeg / 2;
  const cap = deg(k.w / 2, k.r);
  const solid = [[start(0) + cap, start(0) + span - cap]];
  const inner = deg(k.dashGap, k.r);
  const dashLen = (span - inner * (k.dashes - 1)) / k.dashes;
  const dashes = Array.from({ length: k.dashes }, (_, j) => {
    const a = start(1) + j * (dashLen + inner);
    return [a + cap, a + dashLen - cap];
  });
  const inset = deg(k.dot / 2, k.r);
  const step = (span - 2 * inset) / (k.dots - 1);
  const dots = Array.from({ length: k.dots }, (_, j) => start(2) + inset + j * step);
  return { k, span, gapDeg, solid, dashes, dots, cap, inset };
}

/**
 * The shapes of one cut, ready to draw: path data for the solid arc and each dash, a centre for
 * each dot, and the light's core and glow radii.
 * @param {keyof typeof CUTS} cut
 */
export function shapes(cut) {
  const { k, solid, dashes, dots } = layout(cut);
  return {
    w: k.w,
    solid: solid.map(([a, b]) => arc(k.r, a, b)),
    dashes: dashes.map(([a, b]) => arc(k.r, a, b)),
    dots: dots.map((a) => {
      const [x, y] = pt(k.r, a);
      return { cx: f(x), cy: f(y), r: f(k.dot / 2) };
    }),
    core: k.core,
    glow: k.glow,
  };
}
