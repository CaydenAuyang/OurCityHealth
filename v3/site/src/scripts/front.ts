// The front door: the globe (momentum, keyboard, the dive), the city search and
// the liquid reveal. Every effect has a reduced-motion version and a keyboard
// path (DESIGN.md section 8). The WebGL part is loaded after first paint, and
// only where it works; until then, and wherever it does not, the still image
// and the plain links do the same job.
import { GLOBE_START, GLOBE_TILT_LIMIT, LIGHT_GLOW, project, wrapLon } from '../lib/globe';
import type { PackedLights } from '../lib/lights';
import type { GlobeGL, GlobeView } from './globe-gl';
import { Liquid } from './liquid';

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const smooth = (a: number, b: number, t: number) => {
  const x = clamp((t - a) / (b - a), 0, 1);
  return x * x * (3 - 2 * x);
};

/* ------------------------------------------------------------------ globe */

const root = document.querySelector<HTMLElement>('[data-globe]');
const box = root?.querySelector<HTMLElement>('[data-globe-box]');
const tag = root?.querySelector<HTMLElement>('[data-globe-tag]');
const status = root?.querySelector<HTMLElement>('[data-globe-status]');
const rShare = Number(root?.dataset.rShare ?? 0.49);

const state = {
  lon0: Number(root?.dataset.lon0 ?? GLOBE_START.lon),
  lat0: Number(root?.dataset.lat0 ?? GLOBE_START.lat),
  /** Degrees per second, from a flick. */
  vLon: 0,
  vLat: 0,
  /** Where an eased turn is heading (arrow keys). */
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

/** Idle spin, in degrees a second. Off with reduced motion, while touched, and for a while after. */
const SPIN = 3.2;
/** How fast a flick dies away: the share of speed kept after one second. */
const KEEP_PER_SECOND = 0.04;

interface Page {
  id: string;
  name: string;
  names: string[];
  lon: number;
  lat: number;
  r: number;
}
let pages: Page[] = [];
const loaded: Promise<PackedLights | null> = root
  ? fetch(root.dataset.lights ?? '/globe/lights.json')
      .then((r) => (r.ok ? (r.json() as Promise<PackedLights>) : null))
      .catch(() => null)
  : Promise.resolve(null);
void loaded.then((p) => {
  if (!p) return;
  pages = p.pages.map((pg) => ({ ...pg, lon: 0, lat: 0, r: 0 }));
  for (const [lon, lat, r, i] of p.lights) if (i >= 0) Object.assign(pages[i], { lon, lat, r });
  root?.classList.add('has-lights');
  place();
});

/** The globe's center and radius on the stage, in CSS pixels. */
function geometry(): { cx: number; cy: number; r: number } {
  if (!root || !box) return { cx: 0, cy: 0, r: 0 };
  const s = root.getBoundingClientRect();
  const b = box.getBoundingClientRect();
  return { cx: b.left - s.left + b.width / 2, cy: b.top - s.top + b.height / 2, r: b.width * rShare };
}
let geo = { cx: 0, cy: 0, r: 0 };

/** A page city on screen, from the current view. */
function screen(p: Page) {
  const q = project(p.lon, p.lat, state.lon0, state.lat0);
  return { x: geo.cx + q.x * geo.r, y: geo.cy - q.y * geo.r, z: q.z };
}

/** The ringed city under a point on the stage, if any. */
function hit(x: number, y: number): Page | undefined {
  let best: Page | undefined;
  let bestD = Infinity;
  for (const p of pages) {
    const s = screen(p);
    if (s.z < 0.1) continue;
    const d = Math.hypot(s.x - x, s.y - y);
    const reach = Math.max(16, p.r * geo.r * LIGHT_GLOW * 0.8);
    if (d < reach && d < bestD) {
      best = p;
      bestD = d;
    }
  }
  return best;
}

/** The ringed city nearest the middle of the globe: what Enter opens. */
function nearest(filter?: (p: Page) => boolean): Page | undefined {
  let best: Page | undefined;
  let bestZ = -Infinity;
  for (const p of pages) {
    if (filter && !filter(p)) continue;
    const z = project(p.lon, p.lat, state.lon0, state.lat0).z;
    if (z > bestZ) {
      best = p;
      bestZ = z;
    }
  }
  return best;
}

let hovered: Page | undefined;
let keyed: Page | undefined;
/** The city whose measurements are under the headline. */
let featured: string | undefined;

/** Puts the name tag beside the city being pointed at, chosen with the keyboard, or shown underneath. */
function place() {
  if (!tag || !box) return;
  const show = hovered ?? keyed ?? pages.find((p) => p.id === featured);
  const s = show && screen(show);
  if (!show || !s || s.z < 0.12) {
    tag.hidden = true;
    return;
  }
  tag.hidden = false;
  if (tag.textContent !== show.name) tag.textContent = show.name;
  tag.style.left = `${(s.x - (geo.cx - box.clientWidth / 2)).toFixed(1)}px`;
  tag.style.top = `${(s.y - (geo.cy - box.clientHeight / 2)).toFixed(1)}px`;
}

function view(day = 0): GlobeView {
  return { lon0: state.lon0, lat0: state.lat0, cx: geo.cx, cy: geo.cy, r: geo.r, day };
}

function tick(now: number) {
  frame = 0;
  if (!gl || state.diving) return;
  const dt = Math.min(0.05, (now - (last || now)) / 1000);
  last = now;
  const still = reduced.matches;
  if (state.aim) {
    // An eased turn: close a share of the distance each frame.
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
    const idle = now - state.lastTouch;
    const spin = still || hovered ? 0 : SPIN * smooth(3000, 4500, idle);
    state.lon0 = wrapLon(state.lon0 + (state.vLon + spin) * dt);
    state.lat0 = clamp(state.lat0 + state.vLat * dt, -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT);
  }
  gl.draw(view());
  onTurn();
  const moving = state.aim || state.dragging || state.vLon || state.vLat || !still;
  if (moving && visible && !document.hidden) frame = requestAnimationFrame(tick);
  else last = 0;
}

/** After the globe turns: the keyboard target, the city underneath, the tag. */
function onTurn() {
  if (root && document.activeElement === root) {
    const k = nearest();
    if (k && k !== keyed) {
      keyed = k;
      if (status) status.textContent = `${k.name}. Press Enter to open it.`;
    }
  }
  const f = nearest((p) => layerIds.has(p.id));
  if (f) showUnder(f.id);
  place();
}

function wake() {
  if (!frame && gl && !state.diving) frame = requestAnimationFrame(tick);
}

function resize() {
  geo = geometry();
  if (gl && root) {
    gl.resize(root.clientWidth, root.clientHeight);
    gl.draw(view());
  }
  place();
}

/* Dragging, with momentum when let go; a tap on a ringed light opens its city. */
function bindPointer(el: HTMLElement) {
  let startX = 0;
  let startY = 0;
  let px = 0;
  let py = 0;
  let pt = 0;
  let id = -1;
  let moved = false;
  const local = (e: PointerEvent) => {
    const s = el.getBoundingClientRect();
    return { x: e.clientX - s.left, y: e.clientY - s.top };
  };
  el.addEventListener('pointerdown', (e) => {
    if (state.diving || e.button !== 0) return;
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
    if (e.pointerId !== id) {
      // Hovering: name the ringed light under the pointer.
      if (e.pointerType === 'mouse' && !state.dragging) {
        const { x, y } = local(e);
        const h = hit(x, y);
        if (h !== hovered) {
          hovered = h;
          el.classList.toggle('is-over-city', !!h);
          if (h) showUnder(h.id);
          place();
        }
      }
      return;
    }
    if (!gl) return; // The still image does not turn.
    if (!moved && Math.hypot(e.clientX - startX, e.clientY - startY) < 6) return;
    if (!moved) {
      moved = true;
      state.dragging = true;
      el.setPointerCapture(id);
      el.classList.add('is-dragging');
      hovered = undefined;
    }
    const deg = 180 / Math.PI / geo.r;
    const dx = e.clientX - px;
    const dy = e.clientY - py;
    const dt = Math.max(1, e.timeStamp - pt) / 1000;
    state.lon0 = wrapLon(state.lon0 - dx * deg);
    state.lat0 = clamp(state.lat0 + dy * deg, -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT);
    // Speed, smoothed over the last few moves, for the flick.
    const a = Math.min(1, dt / 0.05);
    state.vLon = state.vLon * (1 - a) + ((-dx * deg) / dt) * a;
    state.vLat = state.vLat * (1 - a) + ((dy * deg) / dt) * a;
    px = e.clientX;
    py = e.clientY;
    pt = e.timeStamp;
    state.lastTouch = performance.now();
    wake();
  });
  const end = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    id = -1;
    if (!moved) {
      if (e.type === 'pointerup') {
        const { x, y } = local(e);
        const h = hit(x, y);
        if (h) dive(h);
      }
      return;
    }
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
  el.addEventListener('pointerleave', () => {
    if (hovered) {
      hovered = undefined;
      el.classList.remove('is-over-city');
      place();
    }
  });
}

/* Arrow keys turn the globe; Enter opens the ringed city nearest the middle. */
function bindKeys(el: HTMLElement) {
  el.addEventListener('focus', () => {
    keyed = nearest();
    if (keyed && status) status.textContent = `${keyed.name}. Press Enter to open it.`;
    place();
  });
  el.addEventListener('blur', () => {
    keyed = undefined;
    place();
  });
  el.addEventListener('keydown', (e) => {
    if (state.diving || e.target !== el) return;
    if (e.key === 'Enter' || e.key === ' ') {
      const k = keyed ?? nearest();
      if (k) {
        e.preventDefault();
        dive(k);
      }
      return;
    }
    if (!gl) return;
    const step = e.shiftKey ? 45 : 15;
    const d = ({ ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] } as Record<string, number[]>)[e.key];
    if (!d) return;
    e.preventDefault();
    state.lastTouch = performance.now();
    state.aim = { lon: wrapLon(state.lon0 + d[0]), lat: clamp(state.lat0 + d[1], -GLOBE_TILT_LIMIT, GLOBE_TILT_LIMIT) };
    wake();
  });
}

/* ------------------------------------------------------------------- dive */

/**
 * From the globe into the city, night to day, in 1.2 seconds. Any key, click or
 * tap skips to the city page. With reduced motion, or without the live globe,
 * it is a cut.
 */
function dive(p: Page) {
  const href = `/${p.id}/`;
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

  // The canvas leaves the stage and covers the window, with the globe where it was.
  const s = root.getBoundingClientRect();
  const W = window.innerWidth;
  const H = window.innerHeight;
  const from = { lon: state.lon0, lat: state.lat0, cx: s.left + geo.cx, cy: s.top + geo.cy, r: geo.r };
  const dLon = wrapLon(p.lon - from.lon);
  // Large enough that the window sits well inside the city's patch of the sphere.
  const rEnd = Math.max(W, H) * 9;
  const veil = document.createElement('div');
  veil.className = 'dive-veil';
  document.body.append(veil);
  canvas.classList.add('is-diving');
  document.documentElement.classList.add('is-diving');
  gl.resize(W, H, 1);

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
    const r = from.r * Math.exp(Math.log(rEnd / from.r) * zoom);
    gl?.draw({
      lon0: wrapLon(from.lon + dLon * turn),
      lat0: from.lat + (p.lat - from.lat) * turn,
      cx: from.cx + (W / 2 - from.cx) * easeInOut(t),
      cy: from.cy + (H / 2 - from.cy) * easeInOut(t),
      r,
      day: smooth(0.35, 0.85, t),
      lightScale: (from.r / r) ** 0.6,
    });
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
  resize();
  wake();
});

/* ------------------------------------------------------------- live globe */

async function goLive() {
  if (!root) return;
  const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
  if (saveData) return;
  const c = root.querySelector<HTMLCanvasElement>('canvas.globe__live');
  const packed = await loaded;
  if (!c || !packed) return;
  const { createGlobeGL } = await import('./globe-gl');
  const g = await createGlobeGL(c, root.dataset.land ?? '/globe/land.svg', packed.lights);
  if (!g) return; // WebGL is off or failed: the still image stays.
  gl = g;
  canvas = c;
  resize();
  root.classList.add('is-live');
  root.dataset.live = 'webgl';
  new ResizeObserver(resize).observe(root);
  new IntersectionObserver(([e]) => {
    visible = e.isIntersecting;
    wake();
  }).observe(root);
  document.addEventListener('visibilitychange', wake);
  reduced.addEventListener('change', wake);
  state.lastTouch = performance.now();
  wake();
}

if (root) {
  geo = geometry();
  bindPointer(root);
  bindKeys(root);
  window.addEventListener('resize', () => !gl && resize());
}
// After first paint, and when the browser has a moment.
const later = (fn: () => void) =>
  typeof window.requestIdleCallback === 'function' ? window.requestIdleCallback(fn, { timeout: 1200 }) : setTimeout(fn, 200);
if (document.readyState === 'complete') later(() => void goLive());
else window.addEventListener('load', () => later(() => void goLive()), { once: true });

/* ----------------------------------------------------------------- search */

const form = document.querySelector<HTMLFormElement>('[data-find]');
if (form) {
  const input = form.querySelector('input');
  const say = form.querySelector<HTMLElement>('[data-find-status]');
  const fold = (s: string) =>
    s
      .normalize('NFKD')
      .replace(/\p{M}/gu, '')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim();
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const q = fold(input?.value ?? '');
    if (!q) return;
    await loaded;
    const all = pages.map((p) => ({ p, names: p.names.map(fold) }));
    const found =
      all.find((n) => n.names.includes(q)) ??
      all.find((n) => n.names.some((x) => x.startsWith(q))) ??
      all.find((n) => n.names.some((x) => x.includes(q)));
    if (found) {
      if (say) say.textContent = '';
      dive(found.p);
    } else if (say) {
      say.textContent = 'That city does not have a page yet.';
    }
  });
}

/* --------------------------------------------------------- liquid reveal */

const reveal = document.querySelector<HTMLElement>('[data-reveal]');
const head = reveal?.querySelector<HTMLElement>('.reveal__head');
const under = reveal?.querySelector<HTMLElement>('[data-reveal-under]');
const rim = reveal?.querySelector<SVGSVGElement>('[data-reveal-rim]');
const toggle = reveal?.querySelector<HTMLButtonElement>('[data-reveal-toggle]');
const layers = [...(under?.querySelectorAll<HTMLElement>('[data-city]') ?? [])];
const layerIds = new Set(layers.map((l) => l.dataset.city ?? ''));
featured = layers.find((l) => !l.hidden)?.dataset.city;

const liquid = new Liquid(6);
let liquidFrame = 0;
let liquidLast = 0;
/** While the reader is looking at one city's layer, it does not change under them. */
const revealBusy = () => liquid.busy || !!reveal?.classList.contains('is-open');

/** Which city's measurements are under the headline. */
function showUnder(id: string) {
  if (!layerIds.has(id) || id === featured || revealBusy()) return;
  featured = id;
  for (const l of layers) l.hidden = l.dataset.city !== id;
}

function paintLiquid(now: number) {
  liquidFrame = 0;
  if (!under || !head || !rim) return;
  const dt = Math.min(0.05, (now - (liquidLast || now)) / 1000);
  liquidLast = now;
  liquid.step(dt, now);
  const { fill, edge } = liquid.frame(now);
  const w = under.clientWidth;
  const h = under.clientHeight;
  if (fill) {
    under.style.clipPath = `path("${fill}")`;
    head.style.clipPath = `path(evenodd, "M0 0H${w}V${h}H0Z${fill}")`;
  } else {
    under.style.clipPath = '';
    head.style.clipPath = '';
  }
  for (const p of rim.querySelectorAll('path')) p.setAttribute('d', edge);
  if (liquid.busy) liquidFrame = requestAnimationFrame(paintLiquid);
  else liquidLast = 0;
}
const wakeLiquid = () => {
  if (!liquidFrame) liquidFrame = requestAnimationFrame(paintLiquid);
};

function dry() {
  liquid.clear();
  if (under) under.style.clipPath = '';
  if (head) head.style.clipPath = '';
  if (rim) for (const p of rim.querySelectorAll('path')) p.setAttribute('d', '');
}

function bindReveal() {
  if (!reveal || !under || !head || !toggle) return;
  toggle.addEventListener('click', () => {
    const open = !reveal.classList.contains('is-open');
    toggle.setAttribute('aria-pressed', String(open));
    if (!open || reduced.matches) {
      // With reduced motion the layout is a plain split and the button just swaps.
      dry();
      reveal.classList.toggle('is-open', open);
      return;
    }
    // The liquid floods out from the button, then the layer stays open.
    const b = under.getBoundingClientRect();
    const t = toggle.getBoundingClientRect();
    liquid.floodFrom(t.left + t.width / 2 - b.left, t.top + t.height / 2 - b.top);
    const t0 = performance.now();
    const grow = (now: number) => {
      liquid.flood = Math.max(0.001, smooth(0, 1, (now - t0) / 650));
      wakeLiquid();
      if (liquid.flood < 1) requestAnimationFrame(grow);
      else {
        reveal.classList.add('is-open');
        dry();
      }
    };
    requestAnimationFrame(grow);
  });
  reveal.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && reveal.classList.contains('is-open')) toggle.click();
  });
  if (reduced.matches) return;
  // The layout for the liquid was set by CSS before first paint (html.js and the motion query).
  const fit = () => liquid.resize(under.clientWidth, under.clientHeight);
  fit();
  new ResizeObserver(fit).observe(under);
  const local = (e: PointerEvent) => {
    const b = under.getBoundingClientRect();
    return {
      x: e.clientX - b.left,
      y: e.clientY - b.top,
      inside: e.clientX >= b.left && e.clientX <= b.right && e.clientY >= b.top && e.clientY <= b.bottom,
    };
  };
  reveal.addEventListener('pointermove', (e) => {
    if (reveal.classList.contains('is-open') || toggle.contains(e.target as Node)) return liquid.point(null);
    const { x, y, inside } = local(e);
    liquid.point(inside ? x : null, y);
    if (inside) wakeLiquid();
  });
  reveal.addEventListener('pointerleave', () => liquid.point(null));
  reveal.addEventListener('pointerdown', (e) => {
    if (toggle.contains(e.target as Node) || reveal.classList.contains('is-open')) return;
    const { x, y, inside } = local(e);
    if (!inside) return;
    liquid.splash(x, y, performance.now());
    wakeLiquid();
  });
}
bindReveal();
