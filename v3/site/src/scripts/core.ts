// Small shared tools for the page scripts: one frame loop, easing, springs.
export const reduced = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const finePointer = (): boolean => matchMedia('(hover: hover) and (pointer: fine)').matches;
export const clamp = (v: number, a: number, b: number): number => Math.max(a, Math.min(b, v));
export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
export const ease = {
  io: (t: number): number => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  out: (t: number): number => 1 - Math.pow(1 - t, 3),
  swift: (t: number): number => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  in: (t: number): number => t * t * t,
};

/** Where the site is served from. A preview may sit under a path, so every fetch goes through this. */
export const base = (): string => document.documentElement.dataset.base ?? '/';
export const dataUrl = (file: string): string => `${base()}data/${file}`;

type Tick = (dt: number, now: number) => void;
const ticks = new Set<Tick>();
let running = false;
let last = 0;
function frame(now: number): void {
  const dt = Math.min(64, now - last) / 1000;
  last = now;
  for (const fn of [...ticks]) fn(dt, now);
  if (ticks.size) requestAnimationFrame(frame);
  else running = false;
}
/** Run `fn` every frame until the returned function is called. */
export function onFrame(fn: Tick): () => void {
  ticks.add(fn);
  if (!running) {
    running = true;
    last = performance.now();
    requestAnimationFrame(frame);
  }
  return () => ticks.delete(fn);
}

export interface Tween {
  stop(): void;
  done: Promise<void>;
}
/** Run `on(v)` from 0 to 1 over `ms`. Resolves when it ends or is stopped. */
export function tween(ms: number, on: (v: number) => void, easing: (t: number) => number = ease.io): Tween {
  let stop = (): void => {};
  const done = new Promise<void>((resolve) => {
    if (ms <= 0 || reduced()) {
      on(1);
      resolve();
      return;
    }
    const t0 = performance.now();
    const off = onFrame((_, now) => {
      const t = clamp((now - t0) / ms, 0, 1);
      on(easing(t));
      if (t === 1) {
        off();
        resolve();
      }
    });
    stop = () => {
      off();
      resolve();
    };
  });
  return { stop: () => stop(), done };
}

/** A value that follows its target with a spring. Call `step(dt)` every frame. */
export class Spring {
  v = 0;
  constructor(
    public x: number,
    public target: number = x,
    private stiffness = 170,
    private damping = 22,
  ) {}
  step(dt: number): number {
    // Taken in short steps, so the spring moves the same at any frame rate and a long frame
    // cannot throw it off (one step of a stiff spring over a slow frame grows without end).
    const n = Math.max(1, Math.ceil(dt / 0.004));
    const h = dt / n;
    for (let i = 0; i < n; i++) {
      const a = (this.target - this.x) * this.stiffness - this.v * this.damping;
      this.v += a * h;
      this.x += this.v * h;
    }
    // Close enough is there: a spring at rest holds still, to the last digit.
    if (Math.abs(this.v) < 1e-3 && Math.abs(this.target - this.x) < 1e-3) {
      this.x = this.target;
      this.v = 0;
    }
    return this.x;
  }
  get resting(): boolean {
    return Math.abs(this.v) < 0.01 && Math.abs(this.target - this.x) < 0.01;
  }
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const monthLong = (t: number): string => `${MONTHS[((t % 12) + 12) % 12]} ${2000 + Math.floor(t / 12)}`;
export const monthShort = (t: number): string => `${MONTHS[((t % 12) + 12) % 12].slice(0, 3)} ${2000 + Math.floor(t / 12)}`;

/** Tell the rest of the page something happened (the loader finished, a door is ready). */
export const emit = (name: string, detail?: unknown): void => void document.dispatchEvent(new CustomEvent(name, { detail }));
export const once = (name: string): Promise<void> => new Promise((r) => document.addEventListener(name, () => r(), { once: true }));

/** Resolves when the loader has gone (at once if there is none, or it already has). */
export const ready = (): Promise<void> => ((window as unknown as { ochReady?: boolean }).ochReady ? Promise.resolve() : once('och:ready'));

/** Where a page of the site is. A preview served as plain files needs the file named. */
export const pageUrl = (path: string): string => `${base()}${path}${document.documentElement.dataset.index ?? ''}`;

const files = new Map<string, Promise<unknown>>();
const get = (url: string): Promise<unknown> => {
  let hit = files.get(url);
  if (!hit) {
    hit = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${url}: ${r.status}`);
      return r.json();
    });
    files.set(url, hit);
  }
  return hit;
};
/**
 * One of the public data files under /data/, fetched once. A preview may ship each
 * city's files as one pack (data/pack/{city}.json, a map from file name to content).
 */
export function dataFile<T>(file: string): Promise<T> {
  if (document.documentElement.dataset.pack !== undefined) {
    const city = (file.split('/')[1] ?? '').replace(/\.json$/, '');
    return get(dataUrl(`pack/${city}.json`)).then((pack) => {
      const hit = (pack as Record<string, T>)[file];
      if (hit === undefined) throw new Error(`${file}: not in the pack`);
      return hit;
    });
  }
  return get(dataUrl(file)) as Promise<T>;
}

/**
 * Resolves once the page has been painted for the first time. Anything heavy that the first
 * view does not need (a WebGL context above all) starts after this, so it cannot hold the
 * first paint back.
 */
export const afterPaint = (): Promise<void> =>
  new Promise((done) => {
    let over = false;
    const end = (): void => {
      if (over) return;
      over = true;
      done();
    };
    try {
      const seen = new PerformanceObserver((list) => {
        if (list.getEntries().length === 0) return;
        seen.disconnect();
        end();
      });
      seen.observe({ type: 'paint', buffered: true });
      // A tab opened in the background paints nothing until it is shown; do not wait for ever.
      setTimeout(end, 2500);
    } catch {
      // No paint timing: the second frame comes after the first one was shown.
      requestAnimationFrame(() => requestAnimationFrame(end));
    }
  });
