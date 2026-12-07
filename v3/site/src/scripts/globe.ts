// The night globe. Raw WebGL, no library: one full-screen pass that ray-casts a sphere
// and reads NASA's Black Marble image, then one pass of point lights for the urban
// centres. A lens can sit anywhere on it and magnify what is under it.
export interface Light {
  lat: number;
  lon: number;
  size: number;
  page: number;
  name: string;
}
export interface View {
  /** The place at the front of the sphere, in degrees. */
  lat: number;
  lon: number;
  /** Sphere centre and limb radius in CSS pixels. */
  cx: number;
  cy: number;
  r: number;
}

const RAD = Math.PI / 180;
/** Camera distance in sphere radii. Close enough that the limb curves like a planet's, not a ball's. */
export const DIST = 2.5;
const K = 1 / Math.sqrt(DIST * DIST - 1);

const GLOBE_VS = `attribute vec2 a_p; void main(){ gl_Position = vec4(a_p, 0.0, 1.0); }`;
const GLOBE_FS = `
precision highp float;
uniform vec2 u_c; uniform float u_r; uniform float u_h; uniform float u_dpr;
uniform mat3 u_inv; uniform sampler2D u_tex; uniform vec3 u_lens; uniform float u_zoom;
uniform float u_gain; uniform float u_ready; uniform float u_fall;
const float D = ${DIST.toFixed(3)};
const vec3 NIGHT = vec3(0.0196, 0.0275, 0.051);
void main() {
  vec2 p = vec2(gl_FragCoord.x, u_h - gl_FragCoord.y) / u_dpr;
  vec2 dl = p - u_lens.xy;
  float d = length(dl);
  float inLens = 0.0;
  if (u_lens.z > 0.0 && d < u_lens.z && u_zoom > 1.001) {
    float a = u_zoom - 1.0;
    float u = (u_zoom - sqrt(u_zoom * u_zoom - 4.0 * a * (d / u_lens.z))) / (2.0 * a);
    p = u_lens.xy + dl * (u * u_lens.z / max(d, 0.0001));
    inLens = 1.0;
  }
  vec2 q = (p - u_c) / u_r;
  q.y = -q.y;
  vec3 dir = normalize(vec3(q * ${K.toFixed(6)}, -1.0));
  float B = D * dir.z;
  float disc = B * B - (D * D - 1.0);
  vec3 col = NIGHT;
  if (disc > 0.0) {
    float t = -B - sqrt(disc);
    vec3 n = vec3(0.0, 0.0, D) + t * dir;
    vec3 g = u_inv * n;
    float lon = atan(g.x, g.z);
    float lat = asin(clamp(g.y, -1.0, 1.0));
    vec2 uv = vec2(lon / 6.28318531 + 0.5, 0.5 - lat / 3.14159265);
    vec3 tex = texture2D(u_tex, uv).rgb;
    float facing = clamp(dot(n, -dir), 0.0, 1.0);
    float lum = max(tex.r, tex.g);
    float lit = smoothstep(0.16, 0.85, lum);
    // The ground stays close to the page's night; the lights go warm.
    vec3 ground = tex * vec3(0.5, 0.6, 0.86) * 0.62 + NIGHT * 0.5;
    vec3 lights = vec3(1.0, 0.76, 0.42) * lit * 1.5 + vec3(1.0, 0.93, 0.8) * pow(lit, 3.0) * 0.6;
    // Under the glass the faint lights come up.
    vec3 surf = (ground + lights * (u_gain + inLens * 0.45)) * mix(0.3, 1.0, pow(facing, 0.55));
    // A thin edge of air, inside the limb only.
    surf += vec3(0.2, 0.3, 0.52) * pow(1.0 - facing, 6.0) * 0.55;
    float edge = smoothstep(0.0, 0.0012 * D, disc);
    // Falling towards a city, the ground goes out and only the lights are left.
    col = mix(NIGHT, mix(NIGHT, surf, u_ready * (1.0 - u_fall)), edge);
  }
  // Glass: a little lift inside the lens, and a darker rim where it bends the light away.
  col += inLens * vec3(0.012, 0.016, 0.026);
  col *= 1.0 - inLens * 0.42 * smoothstep(0.78, 1.0, d / max(u_lens.z, 1.0));
  gl_FragColor = vec4(col, 1.0);
}`;
const LIGHT_VS = `
attribute vec3 a_pos; attribute float a_size; attribute float a_kind; attribute float a_seed;
uniform mat3 u_rot; uniform vec2 u_c; uniform float u_r; uniform float u_dpr; uniform vec2 u_res;
uniform vec3 u_lens; uniform float u_zoom; uniform float u_time; uniform float u_ready; uniform float u_scale; uniform float u_fall;
varying float v_a; varying float v_kind;
const float D = ${DIST.toFixed(3)};
void main() {
  vec3 v = u_rot * a_pos;
  vec2 q = v.xy / (D - v.z) / ${K.toFixed(6)};
  vec2 p = u_c + vec2(q.x, -q.y) * u_r;
  float vis = smoothstep(1.0 / D, 1.0 / D + 0.16, v.z);
  float size = a_size * u_scale * 2.3 * (1.0 + u_fall * 1.5);
  vec2 dl = p - u_lens.xy;
  float d = length(dl);
  if (u_lens.z > 0.0 && d < u_lens.z && u_zoom > 1.001) {
    float u = d / u_lens.z;
    float h = u * (u_zoom - (u_zoom - 1.0) * u);
    p = u_lens.xy + dl * (h / max(u, 0.0001));
    size *= mix(u_zoom, 1.0, u * u);
  }
  gl_Position = vec4(p.x / u_res.x * 2.0 - 1.0, 1.0 - p.y / u_res.y * 2.0, 0.0, 1.0);
  gl_PointSize = size * u_dpr * (0.55 + 0.45 * vis);
  float tw = 0.86 + 0.14 * sin(u_time * (1.2 + a_seed * 1.7) + a_seed * 40.0);
  v_a = vis * u_ready * mix(0.62, tw, a_kind);
  v_kind = a_kind;
}`;
const LIGHT_FS = `
precision mediump float;
varying float v_a; varying float v_kind;
void main() {
  float r = length(gl_PointCoord - 0.5) * 2.0;
  float core = smoothstep(0.3, 0.0, r);
  float glow = pow(max(0.0, 1.0 - r), 2.2);
  vec3 col = mix(vec3(1.0, 0.6, 0.22), vec3(1.0, 0.94, 0.8), core * mix(0.5, 1.0, v_kind)) * (glow * mix(0.4, 0.7, v_kind) + core * mix(0.35, 1.0, v_kind));
  // A light with a page behind it wears a thin ring.
  col += vec3(1.0, 0.74, 0.4) * smoothstep(0.07, 0.0, abs(r - 0.7)) * 0.24 * v_kind;
  gl_FragColor = vec4(col * v_a, 1.0);
}`;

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

/** Where a place is on screen for a view, and whether it is on the near side. */
export function project(lat: number, lon: number, view: View): { x: number; y: number; front: boolean } {
  const m = rotation(view.lat, view.lon);
  const cl = Math.cos(lat * RAD);
  const g = [cl * Math.sin(lon * RAD), Math.sin(lat * RAD), cl * Math.cos(lon * RAD)];
  const x = m[0] * g[0] + m[3] * g[1] + m[6] * g[2];
  const y = m[1] * g[0] + m[4] * g[1] + m[7] * g[2];
  const z = m[2] * g[0] + m[5] * g[1] + m[8] * g[2];
  const s = 1 / (DIST - z) / K;
  return { x: view.cx + x * s * view.r, y: view.cy - y * s * view.r, front: z > 1 / DIST + 0.02 };
}

/** How far north of the front of the sphere the surface under a screen point is, on the middle meridian, in degrees. */
export function elevation(py: number, view: View): number {
  const qy = (view.cy - py) / view.r;
  const len = Math.hypot(qy * K, 1);
  const dy = (qy * K) / len;
  const dz = -1 / len;
  const B = DIST * dz;
  const disc = B * B - (DIST * DIST - 1);
  if (disc <= 0) return 60;
  const t = -B - Math.sqrt(disc);
  return Math.atan2(t * dy, DIST + t * dz) / RAD;
}

export class Globe {
  readonly ok: boolean;
  lens = { x: 0, y: 0, r: 0, zoom: 1 };
  gain = 1;
  /** 0 to 1 as the camera falls towards a city: the ground fades and the lights swell. */
  fall = 0;
  ready = 0;
  scale = 1;
  private gl!: WebGLRenderingContext;
  private globe!: WebGLProgram;
  private points!: WebGLProgram;
  private quad!: WebGLBuffer;
  private buf: WebGLBuffer | null = null;
  private count = 0;
  private dpr = 1;
  private w = 0;
  private h = 0;
  private loc: Record<string, WebGLUniformLocation | null> = {};

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'high-performance' });
    if (!gl) {
      this.ok = false;
      return;
    }
    this.gl = gl;
    const g = this.program(GLOBE_VS, GLOBE_FS);
    const p = this.program(LIGHT_VS, LIGHT_FS);
    if (!g || !p) {
      this.ok = false;
      return;
    }
    this.globe = g;
    this.points = p;
    this.quad = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    // Until the image arrives the sphere is a single dark texel.
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([3, 5, 12]));
    this.ok = true;
    canvas.addEventListener('webglcontextlost', (e) => e.preventDefault());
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
    const key = `${prog === this.globe ? 'g' : 'p'}:${name}`;
    if (!(key in this.loc)) this.loc[key] = this.gl.getUniformLocation(prog, name);
    return this.loc[key];
  }

  /** The largest image side this device can hold. */
  get maxTexture(): number {
    return this.ok ? (this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE) as number) : 0;
  }

  setImage(img: HTMLImageElement | ImageBitmap): void {
    if (!this.ok) return;
    const gl = this.gl;
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  setLights(lights: Light[]): void {
    if (!this.ok) return;
    const gl = this.gl;
    const data = new Float32Array(lights.length * 6);
    lights.forEach((l, i) => {
      const cl = Math.cos(l.lat * RAD);
      data.set([cl * Math.sin(l.lon * RAD), Math.sin(l.lat * RAD), cl * Math.cos(l.lon * RAD), l.size + (l.page >= 0 ? 3 : 0), l.page >= 0 ? 1 : 0, (i * 0.6180339) % 1], i * 6);
    });
    this.buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    this.count = lights.length;
  }

  resize(w: number, h: number, dpr: number): void {
    if (!this.ok) return;
    this.w = w;
    this.h = h;
    this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.gl.viewport(0, 0, this.canvas.width, this.canvas.height);
  }

  draw(view: View, time: number): void {
    if (!this.ok) return;
    const gl = this.gl;
    const rot = rotation(view.lat, view.lon);
    gl.disable(gl.BLEND);
    gl.useProgram(this.globe);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    const ap = gl.getAttribLocation(this.globe, 'a_p');
    gl.enableVertexAttribArray(ap);
    gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0);
    gl.uniform2f(this.u(this.globe, 'u_c'), view.cx, view.cy);
    gl.uniform1f(this.u(this.globe, 'u_r'), view.r);
    gl.uniform1f(this.u(this.globe, 'u_h'), this.canvas.height);
    gl.uniform1f(this.u(this.globe, 'u_dpr'), this.dpr);
    gl.uniformMatrix3fv(this.u(this.globe, 'u_inv'), false, transpose(rot));
    gl.uniform3f(this.u(this.globe, 'u_lens'), this.lens.x, this.lens.y, this.lens.r);
    gl.uniform1f(this.u(this.globe, 'u_zoom'), this.lens.zoom);
    gl.uniform1f(this.u(this.globe, 'u_gain'), this.gain);
    gl.uniform1f(this.u(this.globe, 'u_ready'), this.ready);
    gl.uniform1f(this.u(this.globe, 'u_fall'), this.fall);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.disableVertexAttribArray(ap);

    if (!this.buf || !this.count) return;
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(this.points);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    const attrs: [string, number, number][] = [
      ['a_pos', 3, 0],
      ['a_size', 1, 3],
      ['a_kind', 1, 4],
      ['a_seed', 1, 5],
    ];
    const used: number[] = [];
    for (const [name, size, off] of attrs) {
      const l = gl.getAttribLocation(this.points, name);
      if (l < 0) continue;
      gl.enableVertexAttribArray(l);
      gl.vertexAttribPointer(l, size, gl.FLOAT, false, 24, off * 4);
      used.push(l);
    }
    gl.uniformMatrix3fv(this.u(this.points, 'u_rot'), false, rot);
    gl.uniform2f(this.u(this.points, 'u_c'), view.cx, view.cy);
    gl.uniform1f(this.u(this.points, 'u_r'), view.r);
    gl.uniform1f(this.u(this.points, 'u_dpr'), this.dpr);
    gl.uniform2f(this.u(this.points, 'u_res'), this.w, this.h);
    gl.uniform3f(this.u(this.points, 'u_lens'), this.lens.x, this.lens.y, this.lens.r);
    gl.uniform1f(this.u(this.points, 'u_zoom'), this.lens.zoom);
    gl.uniform1f(this.u(this.points, 'u_time'), time);
    gl.uniform1f(this.u(this.points, 'u_ready'), this.ready);
    gl.uniform1f(this.u(this.points, 'u_scale'), this.scale);
    gl.uniform1f(this.u(this.points, 'u_fall'), this.fall);
    gl.drawArrays(gl.POINTS, 0, this.count);
    used.forEach((l) => gl.disableVertexAttribArray(l));
  }
}
