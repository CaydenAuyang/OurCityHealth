// The lights on the globe: every urban centre in v3/data/baseline.json, and which of
// them have a page. Population only sets how large a light is drawn; it is never shown.
import fs from 'node:fs';
import path from 'node:path';
import { listedCities } from './data';

const DATA_DIR = path.resolve(process.env.OCH_DATA_DIR ?? path.join(process.cwd(), '..', 'data'));

export interface Lights {
  /** One row per light: latitude, longitude, drawn size in pixels, index into `pages` or -1, name. */
  lights: [number, number, number, number, string][];
  /** `voices` is how many of the three voices the page carries: 3 where it has figures, news and search. */
  pages: { id: string; name: string; country: string; voices: number }[];
}

const size = (population: number): number => Math.round(Math.min(19, 3.6 + Math.sqrt(Math.max(0, population) / 1e6) * 4.4) * 10) / 10;

export function loadLights(): Lights {
  const cities = listedCities();
  const pages = cities.map((c) => ({
    id: c.id,
    name: c.name,
    country: c.country,
    voices: (['official', 'news', 'search'] as const).filter((v) => c.issues.some((i) => i[v])).length,
  }));
  const lights: Lights['lights'] = [];
  const seen = new Set<string>();
  const file = path.join(DATA_DIR, 'baseline.json');
  if (fs.existsSync(file)) {
    const raw = JSON.parse(fs.readFileSync(file, 'utf8')) as { cities: Record<string, { name: string; lat: number; lon: number; population: number }> };
    for (const [id, c] of Object.entries(raw.cities)) {
      const page = cities.findIndex((p) => p.id === id);
      if (page >= 0) seen.add(id);
      lights.push([Math.round(c.lat * 1000) / 1000, Math.round(c.lon * 1000) / 1000, size(c.population), page, page >= 0 ? cities[page].name : c.name]);
    }
  }
  // A city with a page is always lit, whether or not the baseline lists it.
  cities.forEach((c, i) => {
    if (!seen.has(c.id)) lights.push([Math.round(c.lat.v * 1000) / 1000, Math.round(c.lon.v * 1000) / 1000, 9, i, c.name]);
  });
  return { lights, pages };
}
