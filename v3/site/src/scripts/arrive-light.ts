// The light a visitor falls through on the front door, and lands in on a city page. Both
// pages draw it from these numbers, so the last frame of one is the first frame of the other:
// colour times `a` at the city's point, falling off as exp(-(d / (r * reach))^2), where reach
// is the distance from that point to the window's farthest corner. styles/city.css sets the
// same light as a gradient for the moment before the canvas starts.
export const GLOW = { a: 1.25, r: 1.2, color: [1, 0.87, 0.66] as const };
