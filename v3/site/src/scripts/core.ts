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
    const a = (this.target - this.x) * this.stiffness - this.v * this.damping;
    this.v += a * dt;
    this.x += this.v * dt;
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
