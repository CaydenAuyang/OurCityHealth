// The light a visitor falls through on the front door, and lands in on a city page. Both pages
// draw it from these numbers, so the last frame of one is the first frame of the other.
//
// The light fills the window: `core` at the city's point, `edge` at the window's farthest
// corner, mixed by exp(-(d / (r * reach))^2), where reach is the distance from the city's point
// to that corner. styles/city.css sets the same light as a gradient for the moment before the
// canvas starts, and styles/tokens.css names the two colours (--light-core, --light-edge).
export const LIGHT = {
  core: [1, 0.965, 0.886] as const,
  edge: [1, 0.831, 0.561] as const,
  r: 0.8,
};
/** The glow that grows out of the city on the front door before the light takes the window. */
export const GLOW = { a: 1.25, r: 1.2 };
/** A colour as a GLSL vec3. */
export const vec3 = (c: readonly [number, number, number]): string => `vec3(${c.map((n) => n.toFixed(3)).join(', ')})`;
