// Build-time geography for the front door. Nothing here ships to the browser.
// Land outlines are Natural Earth 1:110m (public domain), as packaged by
// world-atlas. They are drawn shapes, not data the site reports on.
import { geoEquirectangular, geoGraticule10, geoOrthographic, geoPath } from 'd3-geo';
import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';
import { feature } from 'topojson-client';
import type { GeometryCollection, Topology } from 'topojson-specification';
import land110 from 'world-atlas/land-110m.json';
import { GLOBE_START } from './globe';

const topo = land110 as unknown as Topology<{ land: GeometryCollection }>;
const land = feature(topo, topo.objects.land) as FeatureCollection<Polygon | MultiPolygon>;

/** Size of the still globe's drawing, in SVG units. The globe's radius is half of it. */
export const STILL_SIZE = 1000;

/** Land and the 10-degree grid, as seen from where the globe starts, for the still image. */
export function stillPaths(): { land: string; grid: string } {
  const r = STILL_SIZE / 2;
  const proj = geoOrthographic()
    .rotate([-GLOBE_START.lon, -GLOBE_START.lat])
    .translate([r, r])
    .scale(r)
    .clipAngle(90)
    .precision(0.4);
  const path = geoPath(proj).digits(0);
  return { land: path(land) ?? '', grid: path(geoGraticule10()) ?? '' };
}

/** The whole world flat (longitude across, latitude down), as the WebGL globe's land texture. */
export function landTextureSvg(width = 2048): string {
  const height = width / 2;
  const proj = geoEquirectangular()
    .scale(width / (2 * Math.PI))
    .translate([width / 2, height / 2])
    .precision(0.2);
  const d = geoPath(proj).digits(0)(land) ?? '';
  // Red is land, green is the coastline drawn over it. The shader reads both channels.
  return [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`,
    `<rect width="${width}" height="${height}" fill="#000"/>`,
    `<path d="${d}" fill="#f00"/>`,
    `<path d="${d}" fill="none" stroke="#0f0" stroke-width="2.2" stroke-linejoin="round"/>`,
    '</svg>',
  ].join('');
}
