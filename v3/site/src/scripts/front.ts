// The front door: the globe (momentum, keyboard, the dive), the city search and
// the liquid reveal. Every effect has a reduced-motion version and a keyboard
// path (DESIGN.md section 8). The WebGL part is loaded after first paint, and
// only where it works; until then, and wherever it does not, the still image
// and the plain links do the same job.
import { GLOBE_TILT_LIMIT, project, wrapLon } from '../lib/globe';
import type { GlobeGL } from './globe-gl';

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const smooth = (a: number, b: number, t: number) => {
  const x = clamp((t - a) / (b - a), 0, 1);
  return x * x * (3 - 2 * x);
};

/* ------------------------------------------------------------------ globe */

const root = document.querySelector<HTMLElement>('[data-globe]');
const lights = root ? [...root.querySelectorAll<HTMLAnchorElement>('a[data-city]')] : [];
const cityOf = (a: HTMLAnchorElement) => ({ lon: Number(a.dataset.lon), lat: Number(a.dataset.lat) });

const state = {
  lon0: Number(root?.dataset.lon0 ?? 0),
  lat0: Number(root?.dataset.lat0 ?? 0),
  /** Degrees per second, from a flick or an arrow key. */
  vLon: 0,
  vLat: 0,
  /** Where an eased turn is heading (focus on a far city). */
  aim: null as null | { lon: number; lat: number },
  dragging: false,
  lastTouch: 0,
  diving: false,
};

let gl: GlobeGL | null = null;
let canvas: HTMLCanvasElement | null = null;
let frame = 0;
let last = 0;
let visible = true;
const rShare = Number(root?.dataset.rShare ?? 0.45);

/** Idle spin, in degrees a second. Off with reduced motion, while touched, and for a while after. */
const SPIN = 4;
/** How fast a flick dies away: the share of speed kept after one second. */
const KEEP_PER_SECOND = 0.04;

function placeLights() {
  for (const a of lights) {
    const { lon, lat } = cityOf(a);
    const p = project(lon, lat, state.lon0, state.lat0);
    a.style.left = `${(50 + p.x * rShare * 100).toFixed(3)}%`;
    a.style.top = `${(50 - p.y * rShare * 100).toFixed(3)}%`;
    const far = p.z <= 0.06;
    if (a.classList.contains('is-far') !== far) a.classList.toggle('is-far', far);
    // Near the rim a light dims, as it would on a real globe.
    a.style.opacity = far ? '' : String(clamp(p.z * 4, 0.35, 1));
  }
}

function view(day = 0) {
  if (!root || !canvas) return undefined;
  const w = root.clientWidth;
  return { lon0: state.lon0, lat0: state.lat0, cx: w / 2, cy: w / 2, r: w * rShare, day };
}

function tick(now: number) {
  frame = 0;
  if (!gl || state.diving) return;
  const dt = Math.min(0.05, (now - (last || now)) / 1000);
  last = now;
  const still = reduced.matches;
  if (state.aim) {
    // An eased turn toward a city: close a share of the distance each frame.
    const k = still ? 1 : 1 - Math.exp(-dt * 7);
    const dLon = wrapLon(state.aim.lon - state.lon0);
    const dLat = state.aim.lat - state.lat0;
    state.lon0 = wrapLon(state.lon0 + dLon * k);
    state.lat0 += dLat * k;
    if (Math.abs(dLon) < 0.05 && Math.abs(dLat) < 0.05) state.aim = null;
  } else if (!state.dragging) {
    const keep = KEEP_PER_SECOND ** dt;
    state.vLon *= keep;
    state.vLat *= keep;
    if (Math.abs(state.vLon) < 0.05) state.vLon = 0;
    if (Math.abs(state.vLat) < 0.05) state.vLat = 0;
    const idle = now - state.lastTouch > 3000;
    const spin = still || !idle ? 0 : SPIN * smooth(3000, 4500, now - state.lastTouch);
    state.lon0 = wrapLon(state.lon0 + (state.vLon + spin) * dt);
    state.lat0 = clamp(state.lat0 + state.vLat * dt, -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT);
  }
  const v = view();
  if (v) gl.draw(v);
  placeLights();
  const moving = state.aim || state.dragging || state.vLon || state.vLat || !reduced.matches;
  if (moving && visible && !document.hidden) frame = requestAnimationFrame(tick);
  else last = 0;
}

function wake() {
  if (!frame && gl && !state.diving) frame = requestAnimationFrame(tick);
}

function resize() {
  if (!root || !gl) return;
  gl.resize(root.clientWidth, root.clientWidth);
  const v = view();
  if (v) gl.draw(v);
}

/* Dragging, with momentum when let go. */
function bindPointer(el: HTMLElement) {
  let startX = 0;
  let startY = 0;
  let px = 0;
  let py = 0;
  let pt = 0;
  let id = -1;
  let moved = false;
  el.addEventListener('pointerdown', (e) => {
    if (!gl || state.diving || e.button !== 0) return;
    id = e.pointerId;
    startX = px = e.clientX;
    startY = py = e.clientY;
    pt = e.timeStamp;
    moved = false;
    state.vLon = state.vLat = 0;
    state.aim = null;
    state.lastTouch = performance.now();
  });
  el.addEventListener('pointermove', (e) => {
    if (e.pointerId !== id || !gl) return;
    if (!moved && Math.hypot(e.clientX - startX, e.clientY - startY) < 6) return;
    if (!moved) {
      moved = true;
      state.dragging = true;
      el.setPointerCapture(id);
      el.classList.add('is-dragging');
    }
    const r = el.clientWidth * rShare;
    const deg = 180 / Math.PI / r;
    const dx = e.clientX - px;
    const dy = e.clientY - py;
    const dt = Math.max(1, e.timeStamp - pt) / 1000;
    state.lon0 = wrapLon(state.lon0 - dx * deg);
    // Touch tilts only when the page cannot scroll that way (touch-action: pan-y).
    state.lat0 = clamp(state.lat0 + dy * deg, -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT);
    // Speed, smoothed over the last few moves, for the flick.
    const a = Math.min(1, dt / 0.05);
    state.vLon = state.vLon * (1 - a) + (-dx * deg) / dt * a;
    state.vLat = state.vLat * (1 - a) + (dy * deg) / dt * a;
    px = e.clientX;
    py = e.clientY;
    pt = e.timeStamp;
    state.lastTouch = performance.now();
    wake();
  });
  const end = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    id = -1;
    if (!moved) return;
    state.dragging = false;
    el.classList.remove('is-dragging');
    // A pause before letting go means no flick.
    if (e.timeStamp - pt > 80 || reduced.matches) state.vLon = state.vLat = 0;
    state.vLon = clamp(state.vLon, -720, 720);
    state.vLat = clamp(state.vLat, -360, 360);
    state.lastTouch = performance.now();
    wake();
  };
  el.addEventListener('pointerup', end);
  el.addEventListener('pointercancel', end);
  // A drag that ends on a light is not a click on it.
  el.addEventListener(
    'click',
    (e) => {
      if (moved) {
        e.preventDefault();
        e.stopPropagation();
        moved = false;
      }
    },
    true,
  );
}

/* Arrow keys turn the globe. With motion, a press gives it a push; without, it steps. */
function bindKeys(el: HTMLElement) {
  el.addEventListener('keydown', (e) => {
    if (!gl || state.diving || e.target !== el) return;
    const step = e.shiftKey ? 45 : 15;
    const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[e.key];
    if (!d) return;
    e.preventDefault();
    state.lastTouch = performance.now();
    state.aim = { lon: wrapLon(state.lon0 + d[0]), lat: clamp(state.lat0 + d[1], -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT) };
    wake();
  });
}

/* Focus on a city that is round the back turns the globe to it. */
function bindLights() {
  for (const a of lights) {
    a.addEventListener('focus', () => {
      state.lastTouch = performance.now();
      if (!gl) return;
      const { lon, lat } = cityOf(a);
      if (project(lon, lat, state.lon0, state.lat0).z < 0.5) {
        state.aim = { lon, lat: clamp(lat * 0.6, -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT) };
        wake();
      }
    });
    a.addEventListener('pointerenter', () => showUnder(a.dataset.city));
    a.addEventListener('focus', () => showUnder(a.dataset.city));
    a.addEventListener('click', (e) => {
      if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
      e.preventDefault();
      dive(a);
    });
  }
}

/* ------------------------------------------------------------------- dive */

/**
 * From the globe into the city, night to day, in 1.2 seconds. Any key, click or
 * tap skips to the city page. With reduced motion, or without the live globe,
 * it is a cut.
 */
function dive(a: HTMLAnchorElement) {
  const href = a.href;
  const go = () => window.location.assign(href);
  if (state.diving) return go();
  if (!gl || !canvas || !root || reduced.matches) return go();
  state.diving = true;
  cancelAnimationFrame(frame);
  frame = 0;
  const pre = document.createElement('link');
  pre.rel = 'prefetch';
  pre.href = href;
  document.head.append(pre);

  // The canvas leaves the box and covers the window, with the globe where it was.
  const box = root.getBoundingClientRect();
  const W = window.innerWidth;
  const H = window.innerHeight;
  const from = { lon: state.lon0, lat: state.lat0, cx: box.left + box.width / 2, cy: box.top + box.height / 2, r: box.width * rShare };
  const to = cityOf(a);
  const dLon = wrapLon(to.lon - from.lon);
  // Large enough that the window sits well inside the city's patch of the sphere.
  const rEnd = Math.max(W, H) * 9;
  const veil = document.createElement('div');
  veil.className = 'dive-veil';
  document.body.append(veil);
  canvas.classList.add('is-diving');
  document.documentElement.classList.add('is-diving');
  gl.resize(W, H, 1);
  a.classList.add('is-target');

  const DURATION = 1200;
  const t0 = performance.now();
  let done = false;
  const skip = () => {
    if (done) return;
    done = true;
    go();
  };
  window.addEventListener('keydown', skip, { once: true });
  window.addEventListener('pointerdown', skip, { once: true });

  const step = (now: number) => {
    if (done) return;
    const t = clamp((now - t0) / DURATION, 0, 1);
    const turn = easeInOut(clamp(t / 0.6, 0, 1));
    const zoom = smooth(0.15, 1, t) ** 1.6;
    const v = {
      lon0: wrapLon(from.lon + dLon * turn),
      lat0: from.lat + (to.lat - from.lat) * turn,
      cx: from.cx + (W / 2 - from.cx) * easeInOut(t),
      cy: from.cy + (H / 2 - from.cy) * easeInOut(t),
      r: from.r * Math.exp(Math.log(rEnd / from.r) * zoom),
      day: smooth(0.35, 0.85, t),
    };
    gl?.draw(v);
    root.style.setProperty('--dive', String(t));
    veil.style.opacity = String(smooth(0.8, 1, t));
    if (t < 1) requestAnimationFrame(step);
    else skip();
  };
  requestAnimationFrame(step);
}

// Coming back to the page from the city (the back button) shows the globe again.
window.addEventListener('pageshow', (e) => {
  if (!e.persisted) return;
  state.diving = false;
  document.querySelector('.dive-veil')?.remove();
  canvas?.classList.remove('is-diving');
  document.documentElement.classList.remove('is-diving');
  lights.forEach((a) => a.classList.remove('is-target'));
  root?.style.removeProperty('--dive');
  resize();
  wake();
});

/* ------------------------------------------------------------- live globe */

async function goLive() {
  if (!root) return;
  const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
  if (saveData) return;
  const c = root.querySelector<HTMLCanvasElement>('canvas.globe__live');
  if (!c) return;
  const { createGlobeGL } = await import('./globe-gl');
  const g = await createGlobeGL(c, root.dataset.land ?? '/globe/land.svg');
  if (!g) return; // WebGL is off or failed: the still image stays.
  gl = g;
  canvas = c;
  resize();
  root.classList.add('is-live');
  root.dataset.live = 'webgl';
  // Every light can now be reached: a far one turns the globe when it takes focus.
  for (const a of lights) {
    a.removeAttribute('tabindex');
    a.removeAttribute('aria-hidden');
  }
  bindPointer(root);
  bindKeys(root);
  new ResizeObserver(resize).observe(root);
  new IntersectionObserver(([e]) => {
    visible = e.isIntersecting;
    wake();
  }).observe(root);
  document.addEventListener('visibilitychange', wake);
  reduced.addEventListener('change', wake);
  root.addEventListener('pointerenter', () => (state.lastTouch = performance.now()));
  root.addEventListener('focusin', () => (state.lastTouch = performance.now()));
  state.lastTouch = performance.now();
  wake();
}

bindLights();
// After first paint, and when the browser has a moment.
const later = (fn: () => void) => (typeof window.requestIdleCallback === 'function' ? window.requestIdleCallback(fn, { timeout: 1200 }) : setTimeout(fn, 200));
if (document.readyState === 'complete') later(() => void goLive());
else window.addEventListener('load', () => later(() => void goLive()), { once: true });

/* ----------------------------------------------------------------- search */

const form = document.querySelector<HTMLFormElement>('[data-find]');
if (form) {
  form.hidden = false;
  const input = form.querySelector('input');
  const say = form.querySelector<HTMLElement>('[data-find-status]');
  const fold = (s: string) =>
    s
      .normalize('NFKD')
      .replace(/\p{M}/gu, '')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim();
  const names = lights.map((a) => ({ a, names: (a.dataset.names ?? '').split('|').map(fold).filter(Boolean) }));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const q = fold(input?.value ?? '');
    if (!q) return;
    const hit =
      names.find((n) => n.names.includes(q)) ?? names.find((n) => n.names.some((x) => x.startsWith(q))) ?? names.find((n) => n.names.some((x) => x.includes(q)));
    if (hit) {
      if (say) say.textContent = '';
      dive(hit.a);
    } else if (say) {
      say.textContent = 'That city does not have a score yet.';
    }
  });
}

/* --------------------------------------------------------- liquid reveal */

const reveal = document.querySelector<HTMLElement>('[data-reveal]');
const under = reveal?.querySelector<HTMLElement>('[data-reveal-under]');
const clip = reveal?.querySelector<SVGClipPathElement>('[data-reveal-clip]');
const toggle = reveal?.querySelector<HTMLButtonElement>('[data-reveal-toggle]');

/** Which city's measurements are under the headline. */
function showUnder(id?: string) {
  if (!under || !id || blobs.length || reveal?.classList.contains('is-open')) return;
  const layers = [...under.querySelectorAll<HTMLElement>('[data-city]')];
  if (!layers.some((l) => l.dataset.city === id)) return;
  for (const l of layers) l.hidden = l.dataset.city !== id;
}

interface Blob {
  x: number;
  y: number;
  born: number;
  size: number;
  el: SVGCircleElement;
}
const blobs: Blob[] = [];
let revealFrame = 0;
const NS = 'http://www.w3.org/2000/svg';
/** How long a wiped patch stays open before the headline flows back, in ms. */
const LIFE = 1900;
const GROW = 260;

function blobRadius(b: Blob, now: number): number {
  const age = now - b.born;
  if (age < GROW) {
    // Swells past its size and settles, like a drop spreading.
    const t = age / GROW;
    return b.size * (1 - (1 - t) ** 3) * (1 + 0.12 * Math.sin(t * Math.PI));
  }
  const close = smooth(LIFE * 0.55, LIFE, age);
  return b.size * (1 - close);
}

function revealTick(now: number) {
  revealFrame = 0;
  for (let i = blobs.length - 1; i >= 0; i--) {
    const b = blobs[i];
    const r = blobRadius(b, now);
    if (now - b.born >= LIFE) {
      b.el.remove();
      blobs.splice(i, 1);
    } else b.el.setAttribute('r', r.toFixed(1));
  }
  if (blobs.length) revealFrame = requestAnimationFrame(revealTick);
}

function addBlob(x: number, y: number, size: number) {
  if (!clip) return;
  const el = document.createElementNS(NS, 'circle');
  el.setAttribute('cx', x.toFixed(1));
  el.setAttribute('cy', y.toFixed(1));
  el.setAttribute('r', '0');
  clip.append(el);
  blobs.push({ x, y, born: performance.now(), size, el });
  // Keep the clip small: the oldest patches go first.
  while (blobs.length > 90) blobs.shift()?.el.remove();
  if (!revealFrame) revealFrame = requestAnimationFrame(revealTick);
}

function bindReveal() {
  if (!reveal || !under || !clip || !toggle) return;
  const liquid = !reduced.matches;
  reveal.classList.toggle('is-liquid', liquid);
  toggle.hidden = !liquid;
  if (!liquid) return;
  let lx = NaN;
  let ly = NaN;
  reveal.addEventListener('pointermove', (e) => {
    if (reveal.classList.contains('is-open') || e.target === toggle) return;
    const box = under.getBoundingClientRect();
    const x = e.clientX - box.left;
    const y = e.clientY - box.top;
    if (x < 0 || y < 0 || x > box.width || y > box.height) {
      lx = ly = NaN;
      return;
    }
    // A drop every few pixels along the path; faster strokes leave wider drops.
    const dist = Number.isNaN(lx) ? Infinity : Math.hypot(x - lx, y - ly);
    if (dist < 9) return;
    const base = clamp(box.width * 0.1, 44, 96);
    const n = Number.isFinite(dist) ? Math.min(6, Math.floor(dist / 9)) : 1;
    for (let i = 1; i <= n; i++) {
      const f = Number.isFinite(dist) ? i / n : 1;
      const px = Number.isNaN(lx) ? x : lx + (x - lx) * f;
      const py = Number.isNaN(ly) ? y : ly + (y - ly) * f;
      addBlob(px, py, base * (0.8 + Math.min(0.6, dist / 160)) * (0.9 + Math.random() * 0.2));
    }
    lx = x;
    ly = y;
  });
  reveal.addEventListener('pointerleave', () => (lx = ly = NaN));
  reveal.addEventListener('pointerdown', (e) => {
    if (e.target === toggle || reveal.classList.contains('is-open')) return;
    const box = under.getBoundingClientRect();
    addBlob(e.clientX - box.left, e.clientY - box.top, clamp(box.width * 0.11, 48, 96));
  });
  toggle.addEventListener('click', () => {
    const open = !reveal.classList.contains('is-open');
    reveal.classList.toggle('is-open', open);
    toggle.setAttribute('aria-pressed', String(open));
    if (open) {
      blobs.splice(0).forEach((b) => b.el.remove());
    }
  });
  reveal.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && reveal.classList.contains('is-open')) toggle.click();
  });
}
bindReveal();
