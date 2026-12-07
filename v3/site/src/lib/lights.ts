// The globe's lights, packed for the browser. Built once at build time and served
// as /globe/lights.json, so the page's HTML stays small and the numbers in it stay
// the ones a reader sees. Nothing here is shown as text.
import { loadCities, loadGlobeLights } from './data';
import { lightRadius } from './globe';

export interface PackedLights {
  /** Each light: longitude, latitude, core radius as a share of the globe's radius, and the index of its page in `pages`, or -1. */
  lights: [number, number, number, number][];
  /** Cities with a page, in the order `lights` points at. */
  pages: { id: string; name: string; names: string[] }[];
}

const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;

export function packLights(): PackedLights {
  const cities = new Map(loadCities().map((c) => [c.id, c]));
  const pages: PackedLights['pages'] = [];
  const lights = loadGlobeLights()
    // Small lights first, so the large ones are drawn on top.
    .sort((a, b) => lightRadius(a.population) - lightRadius(b.population))
    .map((l): [number, number, number, number] => {
      let page = -1;
      if (l.page) {
        const c = cities.get(l.id);
        page = pages.length;
        pages.push({ id: l.id, name: l.name, names: c ? [c.name, ...c.otherNames] : [l.name] });
      }
      return [round(l.lon, 3), round(l.lat, 3), round(lightRadius(l.population), 5), page];
    });
  return { lights, pages };
}
