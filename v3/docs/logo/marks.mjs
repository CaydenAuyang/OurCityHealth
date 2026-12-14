// The OurCityHealth mark, drawn for the logo sheet and the SVG files. The geometry is the site's
// own (v3/site/src/lib/ring.mjs), so the sheet and the site cannot drift apart. Cayden picked
// direction A, the ring, on 2026-12-10 and dropped B and C; then wordmark 1, the headline serif
// as one word, "OurCityHealth".

import { CUTS, layout, shapes } from '../../site/src/lib/ring.mjs';

export { CUTS, layout };

export const NIGHT = { o: '#ffffff', n: '#ffb23f', s: '#5b9bf0', core: '#fff6e2', glow: '#ffb23f', bg: '#05070d' };
export const DAY = { o: '#0c1524', n: '#b06e00', s: '#2466cc', core: '#d98a00', glow: null, bg: '#f3f6fa' };

let uid = 0;
/** The ring's shapes for one cut, in one palette. */
export function ring(c, cut = 'mark') {
  const s = shapes(cut);
  const stroke = (col) => `fill="none" stroke="${col}" stroke-width="${s.w}" stroke-linecap="round"`;
  let light = `<circle cx="24" cy="24" r="${s.core}" fill="${c.core}"/>`;
  if (c.glow && s.glow) {
    const id = `och-glow-${++uid}`;
    light =
      `<defs><radialGradient id="${id}"><stop offset="0" stop-color="${c.glow}" stop-opacity="0.7"/><stop offset="0.45" stop-color="${c.glow}" stop-opacity="0.2"/><stop offset="1" stop-color="${c.glow}" stop-opacity="0"/></radialGradient></defs>` +
      `<circle cx="24" cy="24" r="${s.glow}" fill="url(#${id})"/>` +
      light;
  }
  return (
    s.solid.map((d) => `<path d="${d}" ${stroke(c.o)}/>`).join('') +
    `<g ${stroke(c.n)}>${s.dashes.map((d) => `<path d="${d}"/>`).join('')}</g>` +
    `<g fill="${c.s}">${s.dots.map((d) => `<circle cx="${d.cx}" cy="${d.cy}" r="${d.r}"/>`).join('')}</g>` +
    light
  );
}

/** The masthead's mark until 10 December 2026 (three stacked lines), for comparison only. */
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
export function tile({ size = 32, rx = 10.5 } = {}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="${size}" height="${size}" aria-hidden="true"><rect width="48" height="48" rx="${rx}" fill="${NIGHT.bg}"/>${ring(NIGHT, 'tile')}</svg>`;
}

/** The home-screen icon (apple-touch-icon): full bleed, since the phone rounds the corners itself,
 * with the masthead cut set in from the edge. */
export function touch({ size = 180 } = {}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-12 -12 72 72" width="${size}" height="${size}" aria-hidden="true"><rect x="-12" y="-12" width="72" height="72" fill="${NIGHT.bg}"/>${ring(NIGHT, 'mark')}</svg>`;
}
