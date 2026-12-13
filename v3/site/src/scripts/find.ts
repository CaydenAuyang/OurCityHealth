// Finding a city by name. The front doors share this: the list is the globe's lights
// file, so a place with no page still answers, with the nearest place that has one.
import { base } from './core';
import { fold } from '../lib/fold';

export interface Place {
  name: string;
  lat: number;
  lon: number;
  size: number;
  /** Index into `pages`, or -1 when the place has no page yet. */
  page: number;
}
export interface PageRef {
  id: string;
  name: string;
  country: string;
  /** How many of the three voices the page carries. */
  voices: number;
}
export interface Places {
  places: Place[];
  pages: PageRef[];
}

let file: Promise<Places> | undefined;
export const loadPlaces = (): Promise<Places> =>
  (file ??= fetch(`${base()}globe/lights.json`)
    .then((r) => r.json() as Promise<{ lights: [number, number, number, number, string][]; pages: PageRef[] }>)
    .then((f) => ({ pages: f.pages, places: f.lights.map(([lat, lon, size, page, name]) => ({ lat, lon, size, page, name })) })));

// Accents, case and letters such as ł and ı folded the same way as the footer's find field (lib/fold.ts).
export const norm = fold;

/** Places whose name starts with the words typed, then those with a later word that does. Pages first.
    Letters in the middle of a word do not count: "lon" is London, not Barcelona. */
export function match(q: string, places: Place[], max = 4): Place[] {
  const n = norm(q);
  if (!n) return [];
  const rank = (p: Place): number => {
    const name = norm(p.name);
    if (name.startsWith(n)) return p.page >= 0 ? 0 : 1;
    return name.split(/[\s\-']+/).some((word) => word.startsWith(n)) ? (p.page >= 0 ? 2 : 3) : -1;
  };
  return places
    .map((p) => ({ p, r: rank(p) }))
    .filter((x) => x.r >= 0)
    .sort((a, b) => a.r - b.r || b.p.size - a.p.size)
    .slice(0, max)
    .map((x) => x.p);
}

const RAD = Math.PI / 180;
/** About 600 km, as an angle: further than this, another city's page is no answer for a place. */
export const NEAR = 0.094;
/** The nearest place that has a page, by distance over the ground, if one is within `within` radians. */
export function nearestPage(to: Place, places: Place[], within = Infinity): Place | undefined {
  let best: Place | undefined;
  let far = within;
  for (const p of places) {
    if (p.page < 0) continue;
    const d = Math.acos(Math.min(1, Math.sin(to.lat * RAD) * Math.sin(p.lat * RAD) + Math.cos(to.lat * RAD) * Math.cos(p.lat * RAD) * Math.cos((to.lon - p.lon) * RAD)));
    if (d < far) {
      far = d;
      best = p;
    }
  }
  return best;
}
