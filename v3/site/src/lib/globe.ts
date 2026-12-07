// The globe's projection. The still image (drawn at build time), the city
// lights and the WebGL globe all use this one function, so the three line up
// to the pixel when the live globe fades in over the still one.
//
// Orthographic, centered on (lon0, lat0). Same convention as d3-geo's
// geoOrthographic().rotate([-lon0, -lat0]): x to the east, y to the north.

export const RAD = Math.PI / 180;

/** Where the globe faces before anyone touches it: Europe and the Atlantic, tilted north. */
export const GLOBE_START = { lon: -18, lat: 30 } as const;

/** How far north or south the globe can be tilted, in degrees. */
export const GLOBE_TILT_LIMIT = 70;

export interface Projected {
  /** Right of the center, in globe radii. */
  x: number;
  /** Above the center, in globe radii. */
  y: number;
  /** Toward the viewer. Above zero is the near side. */
  z: number;
}

export function project(lon: number, lat: number, lon0: number, lat0: number): Projected {
  const l = (lon - lon0) * RAD;
  const p = lat * RAD;
  const p0 = lat0 * RAD;
  const cp = Math.cos(p);
  return {
    x: cp * Math.sin(l),
    y: Math.cos(p0) * Math.sin(p) - Math.sin(p0) * cp * Math.cos(l),
    z: Math.sin(p0) * Math.sin(p) + Math.cos(p0) * cp * Math.cos(l),
  };
}

/** Wraps a longitude into -180..180. */
export const wrapLon = (lon: number): number => ((((lon + 180) % 360) + 360) % 360) - 180;

/**
 * A light's core radius, as a share of the globe's radius, from the city's
 * population. Area grows with population (radius with its square root), within
 * limits so the smallest lights still show and the largest do not swamp a region.
 * Cities with no population figure get the smallest size.
 */
export function lightRadius(population: number | null): number {
  if (!population) return 0.0032;
  return Math.min(0.0125, Math.max(0.0032, 0.0021 + 0.0022 * Math.sqrt(population / 1e6)));
}

/** How far a light's glow reaches, in core radii. */
export const LIGHT_GLOW = 4.5;
