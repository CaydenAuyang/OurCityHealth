// The arrival from a front door. The door ends in light; here that light breaks
// into points that settle onto the city's lines, and the page takes over from them.
// Loaded only after first paint, and only when a door sent the visitor here.
// Without WebGL the canvas simply fades (styles/city.css), which is the still fallback.
import { onFrame } from './core';

const VERT = `
attribute vec2 a_from;
attribute vec2 a_to;
attribute vec3 a_col;
attribute float a_seed;
uniform float u_t;
uniform vec2 u_res;
uniform float u_dpr;
varying vec3 v_col;
varying float v_a;
void main() {
  float lands = step(0.0, a_to.x);
  float delay = a_seed * 0.42;
  float t = clamp((u_t - delay) / 0.58, 0.0, 1.0);
  float e = 1.0 - pow(1.0 - t, 4.0);
  vec2 to = mix(a_from + vec2(0.0, -120.0 * a_seed), a_to, lands);
  vec2 d = to - a_from;
  vec2 n = normalize(vec2(-d.y, d.x) + 0.0001);
  float sway = sin(e * 3.14159) * (0.1 + 0.22 * fract(a_seed * 7.13)) * length(d) * (fract(a_seed * 3.7) - 0.5);
  vec2 p = mix(a_from, to, e) + n * sway;
  vec2 clip = (p / u_res) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  float open = smoothstep(0.0, 0.3, u_t);
  gl_PointSize = mix(mix(30.0, 5.0, open), mix(1.4, 2.3, lands), e) * u_dpr;
  v_col = mix(vec3(1.0, 0.87, 0.66), a_col, smoothstep(0.15, 0.85, e));
  v_a = mix(mix(0.34, 0.2, open), 0.92, e) * mix(1.0 - smoothstep(0.5, 1.0, t), 1.0, lands);
}`;
const FRAG = `
precision mediump float;
varying vec3 v_col;
varying float v_a;
void main() {
  float r = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.12, r) * v_a;
  gl_FragColor = vec4(v_col * a, a);
}`;

const COLORS: Record<string, [number, number, number]> = {
  official: [1, 1, 1],
  news: [1, 0.698, 0.247],
  search: [0.357, 0.608, 0.941],
};

export function arrive(): void {
  const root = document.documentElement;
  const head = document.querySelector<HTMLElement>('[data-cityhead]');
  const canvas = head?.querySelector<HTMLCanvasElement>('[data-arrive-canvas]');
  if (!head || !canvas) return;
  const land = (): void => {
    head.classList.add('is-landed');
    canvas.classList.add('is-over');
    window.setTimeout(() => {
      canvas.remove();
      delete root.dataset.arrive;
    }, 700);
  };
  const paths = [...head.querySelectorAll<SVGPathElement>('.strip__live path[data-voice]')];
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true });
  if (!gl || !paths.length) {
    head.classList.add('is-landed');
    return;
  }

  const box = canvas.getBoundingClientRect();
  const dpr = Math.min(2, devicePixelRatio || 1);
  canvas.width = Math.round(box.width * dpr);
  canvas.height = Math.round(box.height * dpr);

  // Where the light starts from: the point the visitor chose on the door, or the middle.
  let ox = box.width / 2;
  let oy = box.height / 2;
  try {
    const from = sessionStorage.getItem('och:from');
    sessionStorage.removeItem('och:from');
    if (from) {
      const [fx, fy] = from.split(',').map(Number);
      if (Number.isFinite(fx) && Number.isFinite(fy)) {
        ox = fx * box.width;
        oy = fy * box.height;
      }
    }
  } catch {}

  // Points along each line, placed the way the line is drawn: solid, dashed or dotted.
  const data: number[] = [];
  const rand = (() => {
    let s = 20261207;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  })();
  const push = (x: number, y: number, col: [number, number, number]): void => {
    const a = rand() * Math.PI * 2;
    const r = Math.sqrt(rand()) * Math.hypot(box.width, box.height) * 0.62;
    data.push(ox + Math.cos(a) * r, oy + Math.sin(a) * r * 0.7, x, y, col[0], col[1], col[2], rand());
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
    const col = COLORS[voice] ?? COLORS.official;
    let prev: { x: number; y: number } | undefined;
    let run = 0;
    for (let i = 0; i <= steps; i++) {
      const p = path.getPointAtLength((i / steps) * total);
      const x = r.left - box.left + p.x * sx;
      const y = r.top - box.top + p.y * sy;
      if (prev) {
        const seg = Math.hypot(x - prev.x, y - prev.y);
        // A jump between two pieces of a broken line carries no points.
        if (seg < 40) {
          const n = Math.max(1, Math.round(seg / 0.9));
          for (let k = 0; k < n; k++) {
            const at = run + (seg * k) / n;
            const px = prev.x + ((x - prev.x) * k) / n;
            const py = prev.y + ((y - prev.y) * k) / n;
            if (voice === 'news' && at % 11 > 7) continue;
            if (voice === 'search' && at % 5.2 > 1.4) continue;
            push(px + (rand() - 0.5) * 1.2, py + (rand() - 0.5) * 1.6, col);
          }
          run += seg;
        }
      }
      prev = { x, y };
    }
  }
  // Dust that never lands: it lifts and goes out.
  for (let i = 0; i < 1400; i++) {
    const a = rand() * Math.PI * 2;
    const r = Math.sqrt(rand()) * Math.hypot(box.width, box.height) * 0.6;
    data.push(ox + Math.cos(a) * r, oy + Math.sin(a) * r * 0.7, -1, -1, 1, 0.82, 0.55, rand());
  }

  const compile = (type: number, src: string): WebGLShader | null => {
    const s = gl.createShader(type);
    if (!s) return null;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    return gl.getShaderParameter(s, gl.COMPILE_STATUS) ? s : null;
  };
  const vs = compile(gl.VERTEX_SHADER, VERT);
  const fs = compile(gl.FRAGMENT_SHADER, FRAG);
  const prog = gl.createProgram();
  if (!vs || !fs || !prog) {
    head.classList.add('is-landed');
    return;
  }
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    head.classList.add('is-landed');
    return;
  }
  gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
  const STRIDE = 8 * 4;
  const attr = (name: string, size: number, offset: number): void => {
    const loc = gl.getAttribLocation(prog, name);
    if (loc < 0) return;
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, size, gl.FLOAT, false, STRIDE, offset * 4);
  };
  attr('a_from', 2, 0);
  attr('a_to', 2, 2);
  attr('a_col', 3, 4);
  attr('a_seed', 1, 7);
  gl.uniform2f(gl.getUniformLocation(prog, 'u_res'), box.width, box.height);
  gl.uniform1f(gl.getUniformLocation(prog, 'u_dpr'), dpr);
  const uT = gl.getUniformLocation(prog, 'u_t');
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE);
  gl.clearColor(0, 0, 0, 0);

  const count = data.length / 8;
  const MS = 2300;
  const t0 = performance.now();
  canvas.classList.add('is-live');
  const off = onFrame((_, now) => {
    const t = Math.min(1, (now - t0) / MS);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform1f(uT, t);
    gl.drawArrays(gl.POINTS, 0, count);
    if (t === 1) {
      off();
      land();
    }
  });
}
