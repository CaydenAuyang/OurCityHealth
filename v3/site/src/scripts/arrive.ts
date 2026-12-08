// The arrival from the front door, which is this page's one big moment. The door ends with
// the city's light filling the window. This page opens on that same light (scripts/arrive-light.ts),
// with the page already set underneath it. The light then breaks into grains, from its far
// edges in towards the place the visitor fell to, and the last of it leaves as points that
// settle onto the city's lines, each taking its line's colour. The lines themselves are shown
// once, when the points have landed. Any key or press ends it at once.
// Loaded after first paint, and only when the door sent the visitor here. Without WebGL the
// light simply fades (styles/city.css), which is the still fallback.
import { LIGHT, vec3 } from './arrive-light';
import { onFrame } from './core';

/** How long it runs, in milliseconds. */
const MS = 1450;

const NOISE = `
float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(h2(i), h2(i + vec2(1.0, 0.0)), f.x), mix(h2(i + vec2(0.0, 1.0)), h2(i + vec2(1.0, 1.0)), f.x), f.y);
}`;
// The light, and how it breaks. Far from the city's point it goes first, in patches and then
// in grains; the core holds until last.
const FIELD_VS = `
attribute vec2 a_p;
void main() { gl_Position = vec4(a_p, 0.0, 1.0); }`;
const FIELD_FS = `
precision highp float;
uniform vec2 u_res; uniform vec2 u_o; uniform float u_reach; uniform float u_t; uniform float u_dpr;
${NOISE}
void main() {
  vec2 p = vec2(gl_FragCoord.x, u_res.y * u_dpr - gl_FragCoord.y) / u_dpr;
  float d = distance(p, u_o) / u_reach;
  vec3 col = mix(${vec3(LIGHT.edge)}, ${vec3(LIGHT.core)}, exp(-d * d / ${(LIGHT.r * LIGHT.r).toFixed(4)}));
  float core = exp(-d * d / 0.16);
  float eat = clamp(u_t / 0.6, 0.0, 1.0) * 1.9 - 0.9 * core;
  float th = 0.14 + 0.72 * (0.4 * vn(p / 110.0) + 0.2 * vn(p / 19.0) + 0.4 * h2(floor(p / 1.7)));
  float a = 1.0 - smoothstep(th - 0.09, th + 0.09, eat);
  gl_FragColor = vec4(col * a, a);
}`;
// The points. Each leaves the light near the city's point and settles on its place on a line.
const POINT_VS = `
attribute vec2 a_from;
attribute vec2 a_to;
attribute vec3 a_col;
attribute vec2 a_seed;
uniform float u_t;
uniform vec2 u_res;
uniform float u_dpr;
varying vec3 v_col;
varying float v_a;
void main() {
  float delay = 0.2 + 0.27 * a_seed.x;
  float t = clamp((u_t - delay) / 0.5, 0.0, 1.0);
  float e = 1.0 - pow(1.0 - t, 3.6);
  vec2 d = a_to - a_from;
  vec2 n = normalize(vec2(-d.y, d.x) + 0.0001);
  float sway = sin(e * 3.14159) * (a_seed.y - 0.5) * 0.34 * length(d);
  vec2 p = mix(a_from, a_to, e) + n * sway;
  vec2 clip = (p / u_res) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  gl_PointSize = mix(3.6, a_col.r < 0.1 ? 2.7 : 2.5, e) * u_dpr;
  v_col = mix(vec3(1.0, 0.66, 0.2), a_col, smoothstep(0.3, 0.92, e));
  v_a = smoothstep(0.0, 0.12, t) * mix(0.75, 1.0, e);
}`;
const POINT_FS = `
precision mediump float;
varying vec3 v_col;
varying float v_a;
void main() {
  float r = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.3, r) * v_a;
  gl_FragColor = vec4(v_col * a, a);
}`;

/** A voice's colour by day, read from the page so the points land in the colour of the line. */
function colourOf(path: SVGPathElement): [number, number, number] {
  const m = /rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)/.exec(getComputedStyle(path).stroke);
  return m ? [Number(m[1]) / 255, Number(m[2]) / 255, Number(m[3]) / 255] : [0.05, 0.08, 0.14];
}

export function arrive(): void {
  const head = document.querySelector<HTMLElement>('[data-cityhead]');
  const canvas = document.querySelector<HTMLCanvasElement>('[data-arrive-canvas]');
  if (!head || !canvas) return;
  let over = false;
  // The page as it is: lines shown once, the light gone. Nothing here restarts anything.
  const land = (fade: boolean): void => {
    if (over) return;
    over = true;
    head.classList.add('is-landed');
    removeEventListener('keydown', skip, true);
    removeEventListener('pointerdown', skip, true);
    if (!fade) return canvas.remove();
    canvas.classList.add('is-over');
    window.setTimeout(() => canvas.remove(), 450);
  };
  const skip = (): void => land(false);
  const paths = [...head.querySelectorAll<SVGPathElement>('.strip__live path[data-voice]')];
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true });
  if (!gl) return land(true);

  const w = window.innerWidth;
  const h = window.innerHeight;
  const dpr = Math.min(2, devicePixelRatio || 1);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);

  // Where the visitor fell to on the door, as a share of the window.
  let ox = w * 0.5;
  let oy = h * 0.46;
  try {
    const from = sessionStorage.getItem('och:from');
    sessionStorage.removeItem('och:from');
    if (from) {
      const [fx, fy] = from.split(',').map(Number);
      if (Number.isFinite(fx) && Number.isFinite(fy)) {
        ox = fx * w;
        oy = fy * h;
      }
    }
  } catch {}
  const reach = Math.hypot(Math.max(ox, w - ox), Math.max(oy, h - oy));

  // Points along each line, placed the way the line is drawn: solid, dashed or dotted.
  const data: number[] = [];
  const rand = (() => {
    let s = 20261207;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  })();
  const spread = Math.min(w, h) * 0.17;
  const push = (x: number, y: number, col: [number, number, number]): void => {
    // Out of the light's core: a bell around the city's point.
    const a = rand() * Math.PI * 2;
    const r = Math.sqrt(-2 * Math.log(1 - rand() * 0.999)) * spread;
    data.push(ox + Math.cos(a) * r, oy + Math.sin(a) * r, x, y, col[0], col[1], col[2], rand(), rand());
  };
  for (const path of paths) {
    const svg = path.ownerSVGElement;
    if (!svg) continue;
    const r = svg.getBoundingClientRect();
    const vb = svg.viewBox.baseVal;
    const sx = r.width / vb.width;
    const sy = r.height / vb.height;
    const total = path.getTotalLength();
    const steps = Math.max(2, Math.ceil(total / 1.5));
    const voice = path.dataset.voice ?? 'official';
    const col = colourOf(path);
    let prev: { x: number; y: number } | undefined;
    let run = 0;
    for (let i = 0; i <= steps; i++) {
      const p = path.getPointAtLength((i / steps) * total);
      const x = r.left + p.x * sx;
      const y = r.top + p.y * sy;
      if (prev) {
        const seg = Math.hypot(x - prev.x, y - prev.y);
        // A jump between two pieces of a broken line carries no points.
        if (seg < 40) {
          const n = Math.max(1, Math.round(seg / 0.8));
          for (let k = 0; k < n; k++) {
            const at = run + (seg * k) / n;
            if (voice === 'news' && at % 11 > 7) continue;
            if (voice === 'search' && at % 5.3 > 1.3) continue;
            push(prev.x + ((x - prev.x) * k) / n, prev.y + ((y - prev.y) * k) / n, col);
          }
          run += seg;
        }
      }
      prev = { x, y };
    }
  }

  const program = (vsSrc: string, fsSrc: string): WebGLProgram | null => {
    const prog = gl.createProgram();
    if (!prog) return null;
    for (const [type, src] of [
      [gl.VERTEX_SHADER, vsSrc],
      [gl.FRAGMENT_SHADER, fsSrc],
    ] as const) {
      const s = gl.createShader(type);
      if (!s) return null;
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) return null;
      gl.attachShader(prog, s);
    }
    gl.linkProgram(prog);
    return gl.getProgramParameter(prog, gl.LINK_STATUS) ? prog : null;
  };
  const field = program(FIELD_VS, FIELD_FS);
  const points = program(POINT_VS, POINT_FS);
  if (!field || !points) return land(true);

  const quad = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, quad);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const cloud = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, cloud);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
  const STRIDE = 9 * 4;
  const count = data.length / 9;

  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  gl.clearColor(0, 0, 0, 0);
  const U = (prog: WebGLProgram, n: string): WebGLUniformLocation | null => gl.getUniformLocation(prog, n);
  const A = (prog: WebGLProgram, n: string, size: number, stride: number, offset: number): number => {
    const loc = gl.getAttribLocation(prog, n);
    if (loc >= 0) {
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, stride, offset * 4);
    }
    return loc;
  };
  const draw = (t: number): void => {
    gl.clear(gl.COLOR_BUFFER_BIT);
    if (t < 0.62) {
      gl.useProgram(field);
      gl.bindBuffer(gl.ARRAY_BUFFER, quad);
      const loc = A(field, 'a_p', 2, 0, 0);
      gl.uniform2f(U(field, 'u_res'), w, h);
      gl.uniform2f(U(field, 'u_o'), ox, oy);
      gl.uniform1f(U(field, 'u_reach'), reach);
      gl.uniform1f(U(field, 'u_dpr'), dpr);
      gl.uniform1f(U(field, 'u_t'), t);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.disableVertexAttribArray(loc);
    }
    if (!count) return;
    gl.useProgram(points);
    gl.bindBuffer(gl.ARRAY_BUFFER, cloud);
    const locs = [A(points, 'a_from', 2, STRIDE, 0), A(points, 'a_to', 2, STRIDE, 2), A(points, 'a_col', 3, STRIDE, 4), A(points, 'a_seed', 2, STRIDE, 7)];
    gl.uniform2f(U(points, 'u_res'), w, h);
    gl.uniform1f(U(points, 'u_dpr'), dpr);
    gl.uniform1f(U(points, 'u_t'), t);
    gl.drawArrays(gl.POINTS, 0, count);
    locs.forEach((l) => l >= 0 && gl.disableVertexAttribArray(l));
  };

  // The first frame is the light whole, as the door left it. Only then does the gradient under it go.
  draw(0);
  canvas.classList.add('is-live');
  addEventListener('keydown', skip, true);
  addEventListener('pointerdown', skip, true);
  const t0 = performance.now();
  const off = onFrame((_, now) => {
    if (over) return off();
    const t = Math.min(1, (now - t0) / MS);
    draw(t);
    if (t === 1) {
      off();
      land(false);
    }
  });
}
