// Finding a city by name. The front doors share this: the list is the globe's lights
// file, so a place with no page still answers, with the nearest place that has one.
import { base } from './core';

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

export const norm = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .trim();

/** Places whose name starts with the words typed, then those that contain them. Pages first. */
export function match(q: string, places: Place[], max = 4): Place[] {
  const n = norm(q);
  if (!n) return [];
  const rank = (p: Place): number => {
    const name = norm(p.name);
    const at = name.indexOf(n);
    if (at < 0) return -1;
    return (at === 0 ? 0 : 2) + (p.page >= 0 ? 0 : 1);
  };
  return places
    .map((p) => ({ p, r: rank(p) }))
    .filter((x) => x.r >= 0)
    .sort((a, b) => a.r - b.r || b.p.size - a.p.size)
    .slice(0, max)
    .map((x) => x.p);
}

const RAD = Math.PI / 180;
/** The nearest place that has a page, by distance over the ground. */
export function nearestPage(to: Place, places: Place[]): Place | undefined {
  let best: Place | undefined;
  let far = Infinity;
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
