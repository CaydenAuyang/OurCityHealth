// The night globe. Raw WebGL, no library. One full-screen pass ray-casts a sphere from a
// camera that can stand anywhere outside it and reads NASA's Black Marble image. One pass
// of point lights marks the urban centres. On pointer devices a last pass lays a drop of
// liquid over the picture: it lifts the ground under it and bends what it covers.
//
// The long exposure (Cayden, 15 December 2026) is drawn in those same two passes and adds none:
// when the visitor sets the Earth turning fast, every lamp in the image and every point light is
// drawn out along the path it has just travelled, as in a photograph taken from orbit with the
// shutter held open. With it come a thin warm band on the limb the cities are carried towards,
// and a few still stars behind the Earth.
import { LIGHT, vec3 } from './arrive-light';

export interface Light {
  lat: number;
  lon: number;
  size: number;
  page: number;
  name: string;
}
export type Vec3 = [number, number, number];
/** The place at the front of the sphere, in degrees. */
export interface View {
  lat: number;
  lon: number;
}
/** A camera outside a sphere of radius 1 that sits at the origin. Lengths on screen are CSS pixels. */
export interface Camera {
  eye: Vec3;
  right: Vec3;
  up: Vec3;
  fwd: Vec3;
  /** Focal length. */
  f: number;
  /** Where the camera's axis meets the window. It may lie outside it. */
  px: number;
  py: number;
}
export interface Drop {
  x: number;
  y: number;
  r: number;
}

const RAD = Math.PI / 180;
/** The resting camera's distance in sphere radii. Close enough that the limb curves like a planet's, not a ball's. */
export const DIST = 2.5;

const clamp16 = (n: number): number => Math.max(1, Math.min(16, Math.round(n)));
const dot = (a: Vec3, b: Vec3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const unit = (a: Vec3): Vec3 => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};
export const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

/** The resting camera: it looks at the sphere's centre, which the window shows at (cx, cy), and the limb is r pixels from it. */
export const homeCamera = (cx: number, cy: number, r: number): Camera => ({
  eye: [0, 0, DIST],
  right: [1, 0, 0],
  up: [0, 1, 0],
  fwd: [0, 0, -1],
  f: r * Math.sqrt(DIST * DIST - 1),
  px: cx,
  py: cy,
});

const rotation = (lat: number, lon: number): number[] => {
  // Rx(lat) * Ry(-lon), column-major for uniformMatrix3fv.
  const a = lat * RAD;
  const b = -lon * RAD;
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  const cb = Math.cos(b);
  const sb = Math.sin(b);
  // rows: [cb, 0, sb], [sa*sb, ca, -sa*cb], [-ca*sb, sa, ca*cb]
  return [cb, sa * sb, -ca * sb, 0, ca, sa, sb, -sa * cb, ca * cb];
};
const transpose = (m: number[]): number[] => [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]];
/** A place on the Earth as a point of the unit sphere, before any turning. */
export const geo = (lat: number, lon: number): Vec3 => {
  const cl = Math.cos(lat * RAD);
  return [cl * Math.sin(lon * RAD), Math.sin(lat * RAD), cl * Math.cos(lon * RAD)];
};
/** The same place once the sphere is turned to a view. */
export function place(lat: number, lon: number, view: View): Vec3 {
  const m = rotation(view.lat, view.lon);
  const g = geo(lat, lon);
  return [m[0] * g[0] + m[3] * g[1] + m[6] * g[2], m[1] * g[0] + m[4] * g[1] + m[7] * g[2], m[2] * g[0] + m[5] * g[1] + m[8] * g[2]];
}
/** Where a point of the sphere is in the window, and whether the camera can see it. */
export interface Seen {
  x: number;
  y: number;
  /** On the near side of the Earth. */
  front: boolean;
  /** Well clear of the limb: the camera stands at least 17 degrees above this point's horizon, so it is not seen edge on. */
  clear: boolean;
}
export function projectPoint(v: Vec3, cam: Camera): Seen {
  const rel: Vec3 = [v[0] - cam.eye[0], v[1] - cam.eye[1], v[2] - cam.eye[2]];
  const z = dot(rel, cam.fwd);
  const s = cam.f / Math.max(z, 1e-6);
  const over = dot(v, cam.eye);
  return { x: cam.px + dot(rel, cam.right) * s, y: cam.py - dot(rel, cam.up) * s, front: z > 0 && over > 1.05, clear: z > 0 && (over - 1) / Math.hypot(...rel) > 0.3 };
}
/** The place on the Earth that a point of the turned sphere is: the other way round from `place`. */
export function unturn(v: Vec3, view: View): { lat: number; lon: number } {
  const m = rotation(view.lat, view.lon);
  const g: Vec3 = [m[0] * v[0] + m[1] * v[1] + m[2] * v[2], m[3] * v[0] + m[4] * v[1] + m[5] * v[2], m[6] * v[0] + m[7] * v[1] + m[8] * v[2]];
  return { lat: Math.asin(Math.max(-1, Math.min(1, g[1]))) / RAD, lon: Math.atan2(g[0], g[2]) / RAD };
}
export const project = (lat: number, lon: number, view: View, cam: Camera): Seen => projectPoint(place(lat, lon, view), cam);
/** The point of the sphere under a point of the window, if the sphere is there. */
export function cast(x: number, y: number, cam: Camera): Vec3 | undefined {
  const dx = x - cam.px;
  const dy = cam.py - y;
  const rd = unit([
    cam.right[0] * dx + cam.up[0] * dy + cam.fwd[0] * cam.f,
    cam.right[1] * dx + cam.up[1] * dy + cam.fwd[1] * cam.f,
    cam.right[2] * dx + cam.up[2] * dy + cam.fwd[2] * cam.f,
  ]);
  const b = dot(cam.eye, rd);
  const disc = b * b - (dot(cam.eye, cam.eye) - 1);
  if (disc <= 0 || b >= 0) return undefined;
  const t = -b - Math.sqrt(disc);
  return [cam.eye[0] + t * rd[0], cam.eye[1] + t * rd[1], cam.eye[2] + t * rd[2]];
}
/** The view that brings a place on the Earth to a given point of the sphere as the camera sees it. */
export function aim(lat: number, lon: number, v: Vec3): View {
  const cl = Math.cos(lat * RAD);
  const sl = Math.sin(lat * RAD);
  const delta = Math.asin(Math.max(-1, Math.min(1, v[0] / Math.max(cl, 1e-6))));
  const tilt = Math.atan2(v[2], v[1]) - Math.atan2(cl * Math.cos(delta), sl);
  return { lat: tilt / RAD, lon: lon - delta / RAD };
}

// The order the lights come on in. A place's turn depends on how far it is from the middle
// of the picture and on which region it falls in, so whole regions come on one after another.
const TURN = `
float h3(vec3 p) {
  p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
  p *= 17.0;
  return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float n3(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(mix(h3(i), h3(i + vec3(1.0, 0.0, 0.0)), f.x), mix(h3(i + vec3(0.0, 1.0, 0.0)), h3(i + vec3(1.0, 1.0, 0.0)), f.x), f.y),
    mix(mix(h3(i + vec3(0.0, 0.0, 1.0)), h3(i + vec3(1.0, 0.0, 1.0)), f.x), mix(h3(i + vec3(0.0, 1.0, 1.0)), h3(i + vec3(1.0, 1.0, 1.0)), f.x), f.y),
    f.z);
}
float turn(vec3 g) {
  float far = clamp(acos(clamp(dot(g, u_focus), -1.0, 1.0)) / 0.8, 0.0, 1.0);
  float t = far * 0.5 + n3(g * 4.4 + 7.0) * 0.5;
  return mix(t, floor(t * 8.0) / 8.0, 0.8) * 0.84;
}
float lit(vec3 g) {
  return smoothstep(0.0, 0.14, u_on - turn(g));
}`;

// Where words stand, the lamps are put out with a soft edge, so type lies on dark ground and
// never on a greyed light. Up to six boxes, in the picture's CSS pixels, each with its own edge.
const HUSH = `
uniform vec4 u_hush[6]; uniform float u_soft[6]; uniform float u_hushOn;
float keep(vec2 p) {
  float n = 4.0;
  for (int i = 0; i < 6; i++) {
    vec4 b = u_hush[i];
    vec2 e = (b.zw - b.xy) * 0.5;
    if (e.x > 0.0) {
      vec2 q = abs(p - (b.xy + b.zw) * 0.5) - e;
      n = min(n, (length(max(q, 0.0)) + min(max(q.x, q.y), 0.0)) / max(u_soft[i], 1.0));
    }
  }
  float k = smoothstep(0.0, 1.0, n);
  return mix(1.0, k * k, u_hushOn);
}`;
const QUAD_VS = `attribute vec2 a_p; void main(){ gl_Position = vec4(a_p, 0.0, 1.0); }`;
const GLOBE_FS = (derivatives: boolean): string => `
${derivatives ? '#extension GL_OES_standard_derivatives : enable' : ''}
precision highp float;
uniform vec2 u_pp; uniform float u_f; uniform vec3 u_eye; uniform mat3 u_cam;
uniform float u_h; uniform float u_dpr; uniform float u_aa; uniform float u_f0;
uniform mat3 u_inv; uniform sampler2D u_tex;
uniform float u_gain; uniform float u_on; uniform float u_body; uniform float u_fall; uniform vec3 u_focus;
uniform vec3 u_drop[4]; uniform float u_lift;
uniform vec4 u_bloom; uniform float u_out; uniform float u_light; uniform float u_blur; uniform vec2 u_size;
uniform float u_trail; uniform float u_taps; uniform float u_lod; uniform float u_dawn;
uniform float u_stars; uniform float u_starK; uniform vec2 u_sky; uniform vec4 u_veil[2];
const vec3 NIGHT = vec3(0.0196, 0.0275, 0.051);
const vec3 AIR = vec3(0.34, 0.55, 1.0);
// First light is the light a visitor falls into on a city page (scripts/arrive-light.ts).
const vec3 DAWN = ${vec3(LIGHT.edge)};
${TURN}
${HUSH}
// In the image the ground is blue and a lamp is not, which is how the two are told apart.
float lamp(vec3 t) { return smoothstep(0.01, 0.3, min(t.r, t.g) - 0.62 * t.b); }
// How far round towards the morning a point of the sphere (or of the sky beside it) lies. The
// Earth turns to the east, so a city in the night is carried east, towards its own sunrise, and
// with north up east is the right of the picture. The sun is fixed and behind the Earth, so the
// first light is on the right-hand limb and never on the left, which the cities come in from
// out of the evening.
// A phone's window shows the limb only a third of the way round to the right, so the light
// is whole by then.
float morning(vec3 n) { return smoothstep(0.02, 0.36, n.x); }
// A few stars behind the Earth. Each has a fixed place in a square of sky and a fixed
// brightness: nothing here changes with time, so none of them twinkles. A star is a soft round
// a little under a pixel across, so drifting from one pixel to the next it does not flicker
// either. The masthead's words put the stars under them out, as the lamps are put out under
// the headline.
float h2(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
float stars(vec3 rd, vec2 p) {
  vec2 s = rd.xy / max(-rd.z, 0.2) * u_starK + u_sky;
  vec2 cell = floor(s);
  // The sky repeats every 64 squares across, which is wider than any window, so a whole turn
  // of the Earth can bring it round without a seam.
  vec2 id = vec2(mod(cell.x, 64.0), cell.y);
  float pick = h2(id);
  if (pick > 0.16) return 0.0;
  vec2 at = 0.2 + 0.6 * vec2(h2(id + 11.3), h2(id + 27.1));
  float d = length(s - cell - at) / u_starK * u_f0;
  float mag = h2(id + 5.7);
  float veil = 4.0;
  for (int i = 0; i < 2; i++) {
    vec4 b = u_veil[i];
    vec2 e = (b.zw - b.xy) * 0.5;
    if (e.x > 0.0) {
      vec2 q = abs(p - (b.xy + b.zw) * 0.5) - e;
      veil = min(veil, (length(max(q, 0.0)) + min(max(q.x, q.y), 0.0)) / 18.0);
    }
  }
  return (0.22 + 0.78 * mag * mag) * exp(-d * d / 0.72) * smoothstep(0.0, 1.0, veil);
}
// The image read as a smooth surface (a cubic B-spline over sixteen texels, taken as four
// samples). Drawn many times its size, a plainly sampled image shows each texel as a block.
vec4 cubic(float v) {
  vec4 n = vec4(1.0, 2.0, 3.0, 4.0) - v;
  vec4 s = n * n * n;
  float x = s.x;
  float y = s.y - 4.0 * s.x;
  float z = s.z - 4.0 * s.y + 6.0 * s.x;
  return vec4(x, y, z, 6.0 - x - y - z) / 6.0;
}
vec3 smoothTex(vec2 uv) {
  vec2 st = uv * u_size - 0.5;
  vec2 f = fract(st);
  st -= f;
  vec4 xc = cubic(f.x);
  vec4 yc = cubic(f.y);
  vec4 s = vec4(xc.xz + xc.yw, yc.xz + yc.yw);
  vec4 off = (st.xxyy + vec2(-0.5, 1.5).xyxy + vec4(xc.yw, yc.yw) / s) / u_size.xxyy;
  float sx = s.x / (s.x + s.y);
  float sy = s.z / (s.z + s.w);
  return mix(
    mix(texture2D(u_tex, off.yw, -8.0).rgb, texture2D(u_tex, off.xw, -8.0).rgb, sx),
    mix(texture2D(u_tex, off.yz, -8.0).rgb, texture2D(u_tex, off.xz, -8.0).rgb, sx),
    sy
  );
}
void main() {
  vec2 p = vec2(gl_FragCoord.x, u_h - gl_FragCoord.y) / u_dpr;
  vec3 rd = normalize(u_cam * vec3(p.x - u_pp.x, u_pp.y - p.y, u_f));
  float b = dot(u_eye, rd);
  float c = dot(u_eye, u_eye) - 1.0;
  float disc = b * b - c;
  // Under the drop the dark ground comes up, as if the moon were on it.
  float lift = 0.0;
  if (u_lift > 0.0) {
    float f = 0.0;
    for (int i = 0; i < 4; i++) {
      vec2 d = p - u_drop[i].xy;
      f += u_drop[i].z * u_drop[i].z / (dot(d, d) + 1.0);
    }
    lift = smoothstep(0.7, 1.6, f) * u_lift;
  }
  vec3 col = NIGHT;
  if (b < 0.0) {
    if (disc > 0.0) {
      vec3 n = u_eye + (-b - sqrt(disc)) * rd;
      vec3 g = u_inv * n;
      float lon = atan(g.x, g.z);
      float lat = asin(clamp(g.y, -1.0, 1.0));
      vec2 uv = vec2(lon / 6.28318531 + 0.5, 0.5 - lat / 3.14159265);
      ${derivatives ? 'float ub = fract(uv.x + 0.5) - 0.5; if (fwidth(uv.x) > fwidth(ub)) uv.x = ub;' : ''}
      vec3 tex = texture2D(u_tex, uv).rgb;
      vec3 soft = texture2D(u_tex, uv, 3.4).rgb;
      // Close to the ground the image is drawn many times its size, and is read as a smooth surface.
      if (u_blur > 0.0) {
        vec3 near = smoothTex(uv);
        tex = mix(tex, near, u_blur);
        soft = mix(soft, near, u_blur);
      }
      // Where words stand the lamps are out, and the pale mark each one leaves in the image of the ground goes with it.
      float quiet = keep(p);
      vec3 land = mix(min(tex, vec3(0.085, 0.1, 0.15)), tex, quiet);
      float facing = clamp(dot(n, -rd), 0.0, 1.0);
      float bright = lamp(tex);
      float halo = smoothstep(0.0, 0.2, min(soft.r, soft.g) - 0.62 * soft.b);
      // The long exposure. The Earth turns about its own axis, so the ground that has just passed
      // under this pixel lies to its east along the same latitude: in the image, straight along a
      // row. Each lamp found there is one that crossed this pixel a moment ago, and the further
      // back, the fainter. The lamp itself stays sharp at the head of its line. With no turn to
      // speak of (u_trail is 0 at the slow turn and at rest) none of this runs.
      float streak = 0.0;
      if (u_trail > 0.0) {
        // The path is read a few times, each from a smaller copy of the image that is as soft as
        // the readings are far apart (u_lod), so the line is one stroke and not a row of beads.
        for (int i = 0; i < 16; i++) {
          if (float(i) >= u_taps) break;
          float k = (float(i) + 0.5) / u_taps;
          float w = 1.0 - k;
          streak += lamp(texture2D(u_tex, vec2(uv.x + u_trail * k, uv.y), u_lod).rgb) * w * w;
        }
        streak *= 3.0 / u_taps;
      }
      float on = lit(g);
      // A lamp warms as it comes on.
      vec3 warm = mix(vec3(1.0, 0.48, 0.18), vec3(1.0, 0.76, 0.42), on);
      vec3 lights = (warm * (bright * 2.0 + halo * 0.8 + streak * 2.6) + vec3(1.0, 0.93, 0.8) * pow(bright, 3.0) * 0.85) * on;
      float shade = mix(0.52, 1.0, pow(facing, 0.5));
      // The ground stays close to the page's night; the lights go warm.
      vec3 ground = (land * vec3(0.5, 0.62, 0.9) * (0.72 + 1.5 * lift) + NIGHT * 0.5 + vec3(0.012, 0.02, 0.04) * lift) * shade;
      // A lamp is far brighter than the picture can show, so its light is rolled off, not cut off.
      vec3 lamps = 1.0 - exp(-lights * quiet * shade * (u_gain + lift * 0.4) * 1.25);
      // Falling towards a city, the ground goes out and only the lights are left.
      vec3 surf = mix(NIGHT, ground, u_body * (1.0 - u_fall)) + lamps;
      // Air, seen edge on: a wide soft band, and a thin bright line where the limb is.
      // First light on the limb the cities are carried towards. The thin bright line of the air
      // is the same line as everywhere else on the limb: towards the morning it turns from the
      // air's blue to the warm of first light and brightens a little. Nothing is added to it.
      float dawn = morning(n) * u_dawn;
      vec3 rim = mix(AIR, DAWN, dawn) * (1.0 + 0.7 * dawn);
      surf += (AIR * pow(1.0 - facing, 5.0) * 0.3 + rim * pow(1.0 - facing, 18.0) * 0.46) * u_body;
      col = mix(NIGHT + rim * 0.76 * u_body, surf, smoothstep(0.0, u_aa, disc));
    } else {
      float high = sqrt(max(c + 1.0 - b * b, 1.0)) - 1.0;
      float dawn = morning(normalize(u_eye - b * rd)) * u_dawn;
      vec3 rim = mix(AIR, DAWN, dawn) * (1.0 + 0.7 * dawn);
      col += (rim * exp(-high * 420.0) * 0.6 + mix(AIR, DAWN, dawn * 0.7) * exp(-high * 60.0) * 0.16) * u_body;
      if (u_stars > 0.0) col += vec3(0.8, 0.87, 1.0) * stars(rd, p) * u_stars * u_body * (1.0 - u_fall);
    }
  } else if (u_stars > 0.0) col += vec3(0.8, 0.87, 1.0) * stars(rd, p) * u_stars * u_body * (1.0 - u_fall);
  // The end of the fall: the city's own light opens until it is all there is. The page the
  // visitor lands on starts from this same light (scripts/arrive.ts), so the two must agree.
  vec2 db = p - u_bloom.xy;
  float dd = dot(db, db);
  col += vec3(1.0, 0.87, 0.66) * u_bloom.z * exp(-dd / max(u_bloom.w * u_bloom.w, 1.0));
  vec3 light = mix(${vec3(LIGHT.edge)}, ${vec3(LIGHT.core)}, exp(-dd / max(u_light * u_light, 1.0)));
  gl_FragColor = vec4(mix(col, light, u_out), 1.0);
}`;
const LIGHT_VS = `
attribute vec3 a_pos; attribute float a_size; attribute float a_kind;
uniform mat3 u_rot; uniform vec2 u_pp; uniform float u_f; uniform vec3 u_eye; uniform mat3 u_cam;
uniform float u_dpr; uniform vec2 u_res; uniform float u_on; uniform float u_scale; uniform float u_near; uniform vec3 u_focus; uniform float u_out;
uniform vec2 u_arc; uniform float u_most;
varying float v_a; varying float v_kind; varying float v_ring; varying vec2 v_way; varying vec2 v_span;
${TURN}
${HUSH}
vec2 seen(vec3 v) {
  vec3 cc = (v - u_eye) * u_cam;
  return u_pp + u_f * vec2(cc.x, -cc.y) / max(cc.z, 0.0001);
}
void main() {
  vec3 v = u_rot * a_pos;
  vec3 rel = v - u_eye;
  vec3 cc = rel * u_cam;
  float z = max(cc.z, 0.0001);
  vec2 p = u_pp + u_f * vec2(cc.x, -cc.y) / z;
  float vis = smoothstep(0.0, 0.25, (dot(v, u_eye) - 1.0) / (length(u_eye) - 1.0)) * step(0.0, cc.z);
  // Nearer lights are drawn larger, so falling past them reads as depth.
  float grow = clamp(u_near / length(rel), 0.7, 26.0);
  float size = a_size * u_scale * 2.1 * grow * (0.55 + 0.45 * vis);
  // A light passed close by keeps its glow and loses its ring, which would otherwise swell into a hoop.
  v_ring = 1.0 - smoothstep(1.25, 2.4, grow);
  // The long exposure: where this light stood a moment ago, a little to the west along its own
  // latitude (u_arc is the cosine and sine of the way the Earth has turned with the shutter
  // open; 1 and 0 at the slow turn and at rest). The point is made large enough to hold the
  // whole line from there to here, and the line is drawn inside it.
  vec2 way = vec2(1.0, 0.0);
  float far = 0.0;
  if (u_arc.y > 0.0 && vis > 0.0) {
    vec2 was = seen(u_rot * vec3(a_pos.x * u_arc.x - a_pos.z * u_arc.y, a_pos.y, a_pos.z * u_arc.x + a_pos.x * u_arc.y));
    far = min(length(was - p), max(u_most / u_dpr - size, 0.0));
    if (far > 0.01) way = normalize(was - p);
    else far = 0.0;
    // The ring is for a city that can be pressed, and a line of light cannot.
    v_ring *= 1.0 - smoothstep(0.0, 0.4 * size, far);
  }
  vec2 mid = p + way * far * 0.5;
  gl_Position = vec4(mid.x / u_res.x * 2.0 - 1.0, 1.0 - mid.y / u_res.y * 2.0, 0.0, 1.0);
  gl_PointSize = (size + far) * u_dpr;
  // In the light's own radius: how long the line is, and how large the whole point.
  v_way = way;
  v_span = vec2(2.0 * far / max(size, 0.001), 2.0 * (size + far) / max(size, 0.001));
  v_a = vis * lit(a_pos) * mix(0.6, 1.0, a_kind) * (1.0 - u_out) * keep(p);
  v_kind = a_kind;
}`;
const LIGHT_FS = `
precision mediump float;
varying float v_a; varying float v_kind; varying float v_ring; varying vec2 v_way; varying vec2 v_span;
void main() {
  // The light is at the head of its line and the line runs back along the way it came, thinner
  // and fainter towards its end. With no line (v_span.x is 0) this is the round light as before.
  vec2 q = (gl_PointCoord - 0.5) * v_span.y + v_way * v_span.x * 0.5;
  float along = clamp(dot(q, v_way), 0.0, v_span.x);
  float back = v_span.x > 0.0 ? along / v_span.x : 0.0;
  float r = length(q - v_way * along) / mix(1.0, 0.5, back);
  float fade = (1.0 - back) * (1.0 - back);
  float core = smoothstep(0.3, 0.0, r) * fade;
  float glow = pow(max(0.0, 1.0 - r), 2.2) * fade;
  vec3 col = mix(vec3(1.0, 0.6, 0.22), vec3(1.0, 0.94, 0.8), core * mix(0.5, 1.0, v_kind)) * (glow * mix(0.36, 0.7, v_kind) + core * mix(0.3, 1.0, v_kind));
  // A light with a page behind it wears a thin ring.
  col += vec3(1.0, 0.78, 0.46) * smoothstep(0.07, 0.0, abs(length(q) - 0.7)) * 0.34 * v_kind * v_ring;
  gl_FragColor = vec4(col * v_a, 1.0);
}`;
// The drop. Four round bodies make one field; where it is strong the picture is seen through
// liquid. The edge is soft, it bends what is under it, and it catches light on one side.
const DROP_FS = `
precision highp float;
uniform sampler2D u_scene; uniform vec2 u_px; uniform float u_dpr;
uniform vec3 u_drop[4]; uniform float u_zoom; uniform float u_lift;
vec3 at(vec2 q) { return texture2D(u_scene, vec2(q.x * u_dpr / u_px.x, 1.0 - q.y * u_dpr / u_px.y)).rgb; }
void main() {
  vec2 p = vec2(gl_FragCoord.x, u_px.y - gl_FragCoord.y) / u_dpr;
  float f = 0.0;
  vec2 grad = vec2(0.0);
  vec2 cw = vec2(0.0);
  for (int i = 0; i < 4; i++) {
    vec2 d = p - u_drop[i].xy;
    float d2 = dot(d, d) + 1.0;
    float w = u_drop[i].z * u_drop[i].z / d2;
    f += w;
    grad -= 2.0 * w / d2 * d;
    cw += w * u_drop[i].xy;
  }
  vec2 away = p - cw / max(f, 0.0001);
  float m = smoothstep(0.64, 1.9, f) * u_lift;
  float band = 4.0 * m * (1.0 - m);
  float s = (1.0 - 1.0 / u_zoom) * m;
  // The edge splits the light a little, as a drop does.
  vec3 col = vec3(at(p - away * s * (1.0 + 0.07 * band)).r, at(p - away * s).g, at(p - away * s * (1.0 - 0.07 * band)).b);
  float len = length(grad) + 0.000001;
  float sd = (f - 1.0) / len;
  vec2 nrm = -grad / len;
  // No drawn outline. The edge is a thick, darker meniscus; a short bright arc where the light
  // strikes it, and a soft glow inside the far edge where that light comes out again.
  float rim = exp(-sd * sd / 3.0) * smoothstep(2.6, 1.3, f) * u_lift;
  float key = pow(max(dot(nrm, vec2(-0.5523, -0.8336)), 0.0), 3.0);
  float fill = pow(max(dot(nrm, vec2(0.6, 0.8)), 0.0), 2.0);
  col *= 1.0 - 0.36 * band;
  col += vec3(0.01, 0.015, 0.026) * m;
  col += rim * vec3(1.0) * (0.035 + 0.8 * key);
  col += band * fill * vec3(0.11, 0.1, 0.085) * u_lift;
  gl_FragColor = vec4(col, 1.0);
}`;

export class Globe {
  readonly ok: boolean;
  /** True while the browser has taken the picture's memory away (see the constructor). */
  private lost = false;
  /** Called once that memory is back and the programs are made again; the image and the lights are the caller's to put back. */
  restored: (() => void) | undefined;
  /** The browser has the picture's memory just now, so nothing can be drawn until it hands it back. */
  get away(): boolean {
    return this.lost;
  }
  /** How bright the lights are drawn. */
  gain = 1;
  /** 0 to 1 as the lights come on, region by region. */
  on = 0;
  /** 0 to 1: how much of the dark ground and the air is drawn. */
  body = 0;
  /** The place the lights come on from, as a point of the unturned sphere. */
  focus: Vec3 = [0, 0, 1];
  /** 0 to 1 as the camera falls towards a city: the ground fades and only lights are left. */
  fall = 0;
  /** Boxes where words stand (x0, y0, x1, y1 in CSS pixels), six of them; a box of no width is unused. */
  hush = new Float32Array(24);
  /** How far from each box the lamps take to come back, in CSS pixels. */
  soft = new Float32Array(6).fill(60);
  /** 0 to 1: how far the lamps under the words are put out. */
  hushOn = 0;
  /** The night image's size in texels. */
  private size: [number, number] = [1, 1];
  /** The city's light at the end of the fall: where, how strong, how wide. */
  bloom = { x: 0, y: 0, v: 0, r: 1 };
  /** 0 to 1 as that light takes the whole window (scripts/arrive-light.ts). */
  out = 0;
  /** How far that light reaches before it has fallen to 1/e, in pixels. */
  light = 1;
  /** The drop under the pointer: up to four bodies, how far it has opened, and how much it magnifies. */
  drops: Drop[] = [];
  lift = 0;
  zoom = 1.3;
  scale = 1;
  /** The long exposure: degrees the Earth has turned with the shutter open. Every light is drawn
      out that far behind itself. 0 draws the plain picture, and runs none of the extra work. */
  trail = 0;
  /** How many times the image is read along a lamp's path (up to 16). */
  taps = 12;
  /** 0 to 1: the first light on the limb the cities are carried towards. */
  dawn = 0;
  /** 0 to 1: the stars behind the Earth, and how far they have drifted, in squares of sky. */
  stars = 0;
  sky: [number, number] = [0, 0];
  /** A square of sky, in CSS pixels at the resting camera. One in six holds a star. */
  static readonly SKY = 38;
  /** Boxes where the masthead's words stand (x0, y0, x1, y1 in CSS pixels), two of them: no star shows under them. */
  veil = new Float32Array(8);
  /** The largest point this device draws, in its own pixels: a light's line is no longer than fits in one. */
  private most = 64;
  private gl!: WebGLRenderingContext;
  private globe!: WebGLProgram;
  private points!: WebGLProgram;
  private drop: WebGLProgram | null = null;
  private quad!: WebGLBuffer;
  private buf: WebGLBuffer | null = null;
  private count = 0;
  private dpr = 1;
  private w = 0;
  private h = 0;
  private f0 = 1;
  private loc = new Map<WebGLProgram, Record<string, WebGLUniformLocation | null>>();
  private target: { fbo: WebGLFramebuffer; tex: WebGLTexture; w: number; h: number } | null = null;
  private mips = false;

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'high-performance' });
    if (!gl) {
      this.ok = false;
      return;
    }
    this.gl = gl;
    this.ok = this.build();
    if (!this.ok) return;
    // A browser may take a page's graphics memory back: a phone does it to a page left in the
    // background, a desktop when its driver restarts. The context comes back empty, with every
    // program, buffer and texture gone, and nothing drawn with the old ones shows. So nothing is
    // drawn while it is away, and when it returns everything made here is made again and the
    // caller is asked for the image and the lights. Without this the Earth stayed black until
    // the page was loaded again.
    canvas.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
      this.lost = true;
    });
    canvas.addEventListener('webglcontextrestored', () => {
      this.lost = !this.build();
      if (!this.lost) this.restored?.();
    });
  }

  /** Everything the context holds that does not depend on the data: the programs, the square, a first texture. */
  private build(): boolean {
    const gl = this.gl;
    this.loc.clear();
    this.target = null;
    this.buf = null;
    this.count = 0;
    this.mips = false;
    const derivatives = Boolean(gl.getExtension('OES_standard_derivatives'));
    const g = this.program(QUAD_VS, GLOBE_FS(derivatives));
    const p = this.program(LIGHT_VS, LIGHT_FS);
    const quad = gl.createBuffer();
    if (!g || !p || !quad) return false;
    this.globe = g;
    this.points = p;
    this.drop = this.program(QUAD_VS, DROP_FS);
    this.quad = quad;
    this.most = (gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE) as Float32Array | null)?.[1] ?? 64;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    // Until the image arrives the sphere is a single dark texel.
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([3, 5, 12]));
    return true;
  }

  private program(vs: string, fs: string): WebGLProgram | null {
    const gl = this.gl;
    const make = (type: number, src: string): WebGLShader | null => {
      const s = gl.createShader(type);
      if (!s) return null;
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
        console.warn(gl.getShaderInfoLog(s));
        return null;
      }
      return s;
    };
    const a = make(gl.VERTEX_SHADER, vs);
    const b = make(gl.FRAGMENT_SHADER, fs);
    const p = gl.createProgram();
    if (!a || !b || !p) return null;
    gl.attachShader(p, a);
    gl.attachShader(p, b);
    gl.linkProgram(p);
    return gl.getProgramParameter(p, gl.LINK_STATUS) ? p : null;
  }
  private u(prog: WebGLProgram, name: string): WebGLUniformLocation | null {
    let of = this.loc.get(prog);
    if (!of) this.loc.set(prog, (of = {}));
    if (!(name in of)) of[name] = this.gl.getUniformLocation(prog, name);
    return of[name];
  }

  /** The largest image side this device can hold. */
  get maxTexture(): number {
    return this.ok ? (this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE) as number) : 0;
  }
  /** True when the drop can be drawn here. */
  get liquid(): boolean {
    return this.ok && Boolean(this.drop);
  }

  setImage(img: HTMLImageElement | ImageBitmap): void {
    if (!this.ok || this.lost) return;
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
    this.size = [img.width, img.height];
    // Smaller copies of the image keep far lights from shimmering as the Earth turns, and one
    // of them is the soft glow around the cities.
    const pow2 = (n: number): boolean => (n & (n - 1)) === 0;
    this.mips = pow2(img.width) && pow2(img.height);
    if (this.mips) gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, this.mips ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, this.mips ? gl.REPEAT : gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
    if (aniso && this.mips) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT) as number));
  }

  setLights(lights: Light[]): void {
    if (!this.ok || this.lost) return;
    const gl = this.gl;
    const data = new Float32Array(lights.length * 5);
    lights.forEach((l, i) => {
      const g = geo(l.lat, l.lon);
      data.set([g[0], g[1], g[2], l.size + (l.page >= 0 ? 1.5 : 0), l.page >= 0 ? 1 : 0], i * 5);
    });
    this.buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    this.count = lights.length;
  }

  /** Size the picture. `f0` is the resting camera's focal length, which the size of a light is measured against. */
  resize(w: number, h: number, dpr: number, f0: number): void {
    if (!this.ok) return;
    this.w = w;
    this.h = h;
    this.dpr = dpr;
    this.f0 = f0;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
  }

  /** A texture the size of the picture to draw the scene into, so the drop can bend it. */
  private scene(): boolean {
    const gl = this.gl;
    const W = this.canvas.width;
    const H = this.canvas.height;
    if (this.target && this.target.w === W && this.target.h === H) return true;
    const tex = this.target?.tex ?? gl.createTexture();
    const fbo = this.target?.fbo ?? gl.createFramebuffer();
    if (!tex || !fbo) return false;
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    const whole = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.activeTexture(gl.TEXTURE0);
    this.target = whole ? { fbo, tex, w: W, h: H } : null;
    return whole;
  }

  private drops3(): Float32Array {
    const out = new Float32Array(12);
    this.drops.slice(0, 4).forEach((d, i) => out.set([d.x, d.y, d.r], i * 3));
    return out;
  }

  draw(view: View, cam: Camera): void {
    if (!this.ok || this.lost) return;
    const gl = this.gl;
    const rot = rotation(view.lat, view.lon);
    const camM = [...cam.right, ...cam.up, ...cam.fwd];
    const wet = this.lift > 0.004 && this.drop !== null && this.drops.some((d) => d.r > 1) && this.scene();
    const drops = wet ? this.drops3() : null;
    gl.bindFramebuffer(gl.FRAMEBUFFER, wet ? this.target!.fbo : null);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);

    gl.disable(gl.BLEND);
    gl.useProgram(this.globe);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    const ap = gl.getAttribLocation(this.globe, 'a_p');
    gl.enableVertexAttribArray(ap);
    gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0);
    const G = (n: string): WebGLUniformLocation | null => this.u(this.globe, n);
    const far = Math.hypot(...cam.eye);
    gl.uniform2f(G('u_pp'), cam.px, cam.py);
    gl.uniform1f(G('u_f'), cam.f);
    gl.uniform3fv(G('u_eye'), cam.eye);
    gl.uniformMatrix3fv(G('u_cam'), false, camM);
    gl.uniform1f(G('u_h'), this.canvas.height);
    gl.uniform1f(G('u_dpr'), this.dpr);
    // One pixel at the limb, as a change in the ray's discriminant.
    gl.uniform1f(G('u_aa'), (2.4 * Math.sqrt(Math.max(far * far - 1, 1e-4))) / (cam.f * this.dpr));
    gl.uniformMatrix3fv(G('u_inv'), false, transpose(rot));
    gl.uniform1i(G('u_tex'), 0);
    gl.uniform1f(G('u_gain'), this.gain);
    gl.uniform1f(G('u_on'), this.on);
    gl.uniform1f(G('u_body'), this.body);
    gl.uniform1f(G('u_fall'), this.fall);
    gl.uniform3fv(G('u_focus'), this.focus);
    gl.uniform1f(G('u_lift'), wet ? this.lift : 0);
    if (drops) gl.uniform3fv(G('u_drop[0]'), drops);
    gl.uniform4f(G('u_bloom'), this.bloom.x, this.bloom.y, this.bloom.v, this.bloom.r);
    gl.uniform1f(G('u_out'), this.out);
    gl.uniform1f(G('u_light'), this.light);
    gl.uniform4fv(G('u_hush[0]'), this.hush);
    gl.uniform1fv(G('u_soft[0]'), this.soft);
    gl.uniform1f(G('u_hushOn'), this.hushOn);
    // How many screen pixels one texel of the image covers under the camera. Past about five the
    // image is read as a smooth surface, so the end of the fall has soft lights and no blocks.
    const mag = (2 * Math.PI * cam.f) / (Math.max(far - 1, 1e-4) * this.size[0]);
    gl.uniform1f(G('u_blur'), Math.min(1, Math.max(0, (mag - 5) / 4)));
    gl.uniform2f(G('u_size'), this.size[0], this.size[1]);
    // The long exposure, as a share of the way round the image; first light; the stars.
    const taps = clamp16(this.taps);
    gl.uniform1f(G('u_trail'), this.trail / 360);
    gl.uniform1f(G('u_taps'), taps);
    // How soft a copy of the image each reading along a lamp's path takes: one whose texels are
    // as wide as the readings are apart. The graphics card counts from the copy it would pick
    // for this pixel, and the image is drawn several pixels to the texel, so that is added back.
    const apart = ((this.trail / 360) * this.size[0]) / taps;
    gl.uniform1f(G('u_lod'), Math.min(7, Math.max(0, Math.log2(Math.max(apart, 1)) + 0.4 + Math.log2(Math.max(mag * this.dpr, 1)))));
    gl.uniform1f(G('u_dawn'), this.dawn);
    gl.uniform1f(G('u_stars'), this.stars);
    gl.uniform1f(G('u_f0'), this.f0);
    gl.uniform1f(G('u_starK'), this.f0 / Globe.SKY);
    gl.uniform2f(G('u_sky'), this.sky[0], this.sky[1]);
    gl.uniform4fv(G('u_veil[0]'), this.veil);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.disableVertexAttribArray(ap);

    if (this.buf && this.count) {
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE);
      gl.useProgram(this.points);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
      const attrs: [string, number, number][] = [
        ['a_pos', 3, 0],
        ['a_size', 1, 3],
        ['a_kind', 1, 4],
      ];
      const used: number[] = [];
      for (const [name, size, off] of attrs) {
        const l = gl.getAttribLocation(this.points, name);
        if (l < 0) continue;
        gl.enableVertexAttribArray(l);
        gl.vertexAttribPointer(l, size, gl.FLOAT, false, 20, off * 4);
        used.push(l);
      }
      const P = (n: string): WebGLUniformLocation | null => this.u(this.points, n);
      gl.uniformMatrix3fv(P('u_rot'), false, rot);
      gl.uniform2f(P('u_pp'), cam.px, cam.py);
      gl.uniform1f(P('u_f'), cam.f);
      gl.uniform3fv(P('u_eye'), cam.eye);
      gl.uniformMatrix3fv(P('u_cam'), false, camM);
      gl.uniform1f(P('u_dpr'), this.dpr);
      gl.uniform2f(P('u_res'), this.w, this.h);
      gl.uniform1f(P('u_on'), this.on);
      gl.uniform1f(P('u_scale'), this.scale);
      gl.uniform1f(P('u_near'), (cam.f / this.f0) * 1.9);
      gl.uniform3fv(P('u_focus'), this.focus);
      gl.uniform1f(P('u_out'), this.out);
      gl.uniform4fv(P('u_hush[0]'), this.hush);
      gl.uniform1fv(P('u_soft[0]'), this.soft);
      gl.uniform1f(P('u_hushOn'), this.hushOn);
      gl.uniform2f(P('u_arc'), Math.cos(this.trail * RAD), Math.sin(this.trail * RAD));
      gl.uniform1f(P('u_most'), this.most);
      gl.drawArrays(gl.POINTS, 0, this.count);
      used.forEach((l) => gl.disableVertexAttribArray(l));
    }

    if (!wet || !drops || !this.drop) return;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.disable(gl.BLEND);
    gl.useProgram(this.drop);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    const dp = gl.getAttribLocation(this.drop, 'a_p');
    gl.enableVertexAttribArray(dp);
    gl.vertexAttribPointer(dp, 2, gl.FLOAT, false, 0, 0);
    const D = (n: string): WebGLUniformLocation | null => this.u(this.drop!, n);
    gl.uniform1i(D('u_scene'), 1);
    gl.uniform2f(D('u_px'), this.canvas.width, this.canvas.height);
    gl.uniform1f(D('u_dpr'), this.dpr);
    gl.uniform3fv(D('u_drop[0]'), drops);
    gl.uniform1f(D('u_zoom'), this.zoom);
    gl.uniform1f(D('u_lift'), this.lift);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.disableVertexAttribArray(dp);
  }
}
