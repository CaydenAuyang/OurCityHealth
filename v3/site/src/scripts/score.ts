// The score's playhead. One line runs through every stave at the same month, and
// every stave says what its voices read that month.
//
// The values the playhead reads out are not written into the page. They are read
// from the public data files under /data/ (the same files the build reads), and
// each voice says which file to read and how: as stored, as the average of the 12
// months ending at each point, or as the change on a year earlier. The arithmetic
// is the same code the build uses (lib/series.ts).
import { monthIndex, trailingMean, yearOnYear, type Obs } from '../lib/series';
import { BOX } from '../lib/score';
import { periodLabel } from '../lib/format';
import { sound } from './audio';
import { clamp, dataFile, monthLong, monthShort, onFrame, reduced } from './core';

interface Play {
  id: 'official' | 'news' | 'search';
  label: string;
  src: { file: string; component?: number; category?: string };
  mode: 'identity' | 'mean' | 'yoy';
  perYear: number;
  unit: string;
  scale: number;
  decimals: number;
  smoothed: boolean;
  words: string;
  freq: 'M' | 'Q' | 'A';
}
interface Vertex {
  t: number;
  x: number;
  y: number;
  /** True when this vertex starts a new piece of line (a hole in the series before it). */
  brk: boolean;
}
interface Voice {
  play: Play;
  pts: Vertex[];
  tick: HTMLElement;
  values?: Map<number, { v: number; period: string }>;
  last?: { v: number; period: string; t: number };
}
interface Stave {
  el: HTMLElement;
  id: string;
  name: string;
  voices: Voice[];
  now: HTMLElement;
  then: HTMLElement;
}
interface OfficialFile {
  components: { values: { period: string; period_end: string; value: number | null }[] }[];
}
interface AttentionFile {
  months: string[];
  categories: Record<string, { share: (number | null)[] }>;
}

async function loadValues(v: Voice): Promise<void> {
  if (v.values) return;
  const obs: Obs[] = [];
  const p = v.play;
  if (p.src.component !== undefined) {
    const f = await dataFile<OfficialFile>(p.src.file);
    for (const r of f.components[p.src.component]?.values ?? []) {
      if (r.value !== null) obs.push({ t: monthIndex(r.period_end.slice(0, 7)), v: r.value, ptr: '', period: r.period });
    }
  } else {
    const f = await dataFile<AttentionFile>(p.src.file);
    (f.categories[p.src.category ?? '']?.share ?? []).forEach((x, i) => {
      if (x !== null && x !== undefined) obs.push({ t: monthIndex(f.months[i]), v: x, ptr: '', period: f.months[i] });
    });
  }
  const pts = p.mode === 'mean' ? trailingMean(obs, p.perYear) : p.mode === 'yoy' ? yearOnYear(obs) : obs;
  v.values = new Map(pts.map((d) => [d.t, { v: d.v, period: d.period }]));
  const end = pts[pts.length - 1];
  if (end) v.last = { v: end.v, period: end.period, t: end.t };
}

const fmt = (v: number, d: number): string => v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = (s: string): string => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c] as string);

/** Where a voice's line is at a month (between stored periods the line is straight). */
function along(v: Voice, t: number): { y: number; z: number } | undefined {
  const pts = v.pts;
  if (!pts.length || t < pts[0].t || t > pts[pts.length - 1].t) return undefined;
  for (let i = 1; i < pts.length; i++) {
    if (t <= pts[i].t) {
      const a = pts[i - 1];
      const b = pts[i];
      if (b.brk) return t === b.t ? { y: b.y, z: (BOX.mid - b.y) / BOX.unit } : undefined;
      const y = a.y + ((b.y - a.y) * (t - a.t)) / (b.t - a.t || 1);
      return { y, z: (BOX.mid - y) / BOX.unit };
    }
  }
  const last = pts[pts.length - 1];
  return { y: last.y, z: (BOX.mid - last.y) / BOX.unit };
}

/** The stored period a voice reads at a month: that month, or the latest period that covers it. */
function reading(v: Voice, t: number): { v: number; period: string; t: number } | undefined {
  if (!v.values) return undefined;
  const span = v.play.freq === 'A' ? 11 : v.play.freq === 'Q' ? 2 : 0;
  // A quarter or a year is read at any month it covers.
  for (let k = 0; k <= span; k++) {
    const hit = v.values.get(t + k);
    if (hit) return { ...hit, t: t + k };
  }
  // Past a voice's latest period, its latest figure stands, said with its own date.
  if (v.last && t > v.last.t) return v.last;
  return undefined;
}

export class ScoreView {
  readonly el: HTMLElement;
  readonly mode: 'sheet' | 'stage';
  readonly t0: number;
  readonly t1: number;
  readonly staves: Stave[];
  /** The month under the playhead, or undefined when the playhead is away. */
  month: number | undefined;
  active = 0;
  playing = false;
  private playhead: HTMLElement;
  private chip: HTMLElement | null;
  private live: HTMLElement;
  private fieldW = 0;
  private loaded = false;
  private loading?: Promise<void>;
  private listeners = new Set<(t: number | undefined, frac: number) => void>();
  private stopPlay?: () => void;
  private frac = 1;

  constructor(el: HTMLElement) {
    this.el = el;
    this.mode = el.dataset.score === 'stage' ? 'stage' : 'sheet';
    this.t0 = Number(el.dataset.t0);
    this.t1 = Number(el.dataset.t1);
    this.playhead = el.querySelector<HTMLElement>('[data-playhead]')!;
    this.chip = el.querySelector<HTMLElement>('[data-chip]');
    this.live = document.createElement('p');
    this.live.className = 'visually-hidden';
    this.live.setAttribute('aria-live', 'polite');
    el.append(this.live);

    // The stage plays the staves that have an official measure.
    const items = [...el.querySelectorAll<HTMLElement>('[data-stave]')].filter((li) => this.mode === 'sheet' || !li.classList.contains('stave--coda'));
    this.staves = items.map((li) => {
      const plays = JSON.parse(li.dataset.voices ?? '[]') as Play[];
      const paths = [...li.querySelectorAll<SVGPathElement>('path[data-voice]')];
      const holder = li.querySelector<HTMLElement>('.stave__voices')!;
      const voices = plays.map((play, i) => {
        const pts: Vertex[] = [];
        for (const m of (paths[i]?.getAttribute('d') ?? '').matchAll(/([ML])([\d.]+) ([\d.]+)/g)) {
          const x = Number(m[2]);
          pts.push({ t: Math.round(this.t0 + (x / BOX.w) * (this.t1 - this.t0)), x, y: Number(m[3]), brk: m[1] === 'M' });
        }
        const tick = document.createElement('span');
        tick.className = `tick tick--${play.id}`;
        tick.hidden = true;
        holder.append(tick);
        return { play, pts, tick } as Voice;
      });
      return {
        el: li,
        id: li.dataset.stave ?? '',
        name: li.querySelector('.stave__issue')?.textContent ?? '',
        voices,
        now: li.querySelector<HTMLElement>('[data-now]')!,
        then: li.querySelector<HTMLElement>('[data-then]')!,
      };
    });

    this.measure();
    new ResizeObserver(() => this.measure()).observe(el);
    this.bind();
    if (this.mode === 'sheet') this.drawIn();
  }

  onMonth(fn: (t: number | undefined, frac: number) => void): void {
    this.listeners.add(fn);
  }

  /** Fetch every stored series this score reads from. */
  load(): Promise<void> {
    this.loading ??= Promise.all(this.staves.flatMap((s) => s.voices.map((v) => loadValues(v).catch(() => undefined)))).then(() => {
      this.loaded = true;
      if (this.month !== undefined) this.render();
    });
    return this.loading;
  }

  private measure(): void {
    const field = this.staves[0]?.el.querySelector<HTMLElement>('.stave__field');
    this.fieldW = field?.clientWidth ?? 0;
    if (this.month !== undefined) this.place();
  }

  /** The month under a horizontal position in the window. */
  monthAt(clientX: number): number {
    const field = this.staves[0]?.el.querySelector<HTMLElement>('.stave__field');
    const r = field?.getBoundingClientRect();
    if (!r || !r.width) return this.t1;
    return Math.round(this.t0 + clamp((clientX - r.left) / r.width, 0, 1) * (this.t1 - this.t0));
  }

  /** Put the playhead at a month. `at` may sit between months while the score plays. */
  set(at: number | undefined, opts: { quiet?: boolean; say?: boolean } = {}): void {
    const before = this.month;
    if (at === undefined) {
      this.month = undefined;
      this.frac = 1;
      this.playhead.hidden = true;
      if (this.chip) this.chip.hidden = true;
      this.el.classList.remove('is-scrubbing');
      this.el.style.removeProperty('--play');
      for (const s of this.staves) {
        s.el.classList.remove('is-then');
        s.then.hidden = true;
        s.el.style.minHeight = '';
        s.voices.forEach((v) => (v.tick.hidden = true));
      }
      this.listeners.forEach((fn) => fn(undefined, 1));
      return;
    }
    const exact = clamp(at, this.t0, this.t1);
    const t = Math.round(exact);
    this.frac = (exact - this.t0) / (this.t1 - this.t0);
    if (before === undefined) {
      // Hold each stave's height, so swapping its words never moves the staves under the pointer.
      if (this.mode === 'sheet') for (const s of this.staves) s.el.style.minHeight = `${s.el.offsetHeight}px`;
      this.el.classList.add('is-scrubbing');
      if (!this.loaded) void this.load();
    }
    this.month = t;
    this.place();
    if (t !== before) {
      this.render();
      if (!opts.quiet) this.sing(t);
      if (opts.say) this.announce(t);
    }
    this.listeners.forEach((fn) => fn(t, this.frac));
  }

  private place(): void {
    this.playhead.hidden = false;
    this.playhead.style.transform = `translate3d(${(this.frac * this.fieldW).toFixed(1)}px,0,0)`;
    this.el.style.setProperty('--play', this.frac.toFixed(4));
    if (this.chip && this.month !== undefined) {
      this.chip.hidden = false;
      this.chip.style.left = `${(this.frac * 100).toFixed(2)}%`;
      this.chip.textContent = monthShort(this.month);
      // Near an edge the chip stays inside the axis.
      this.chip.style.transform = `translate(${this.frac < 0.06 ? '0' : this.frac > 0.94 ? '-100%' : '-50%'}, -50%)`;
    }
    const exact = this.t0 + this.frac * (this.t1 - this.t0);
    for (const s of this.staves) {
      for (const v of s.voices) {
        const p = along(v, exact);
        v.tick.hidden = !p;
        if (p) {
          v.tick.style.left = `${(this.frac * 100).toFixed(3)}%`;
          v.tick.style.top = `${((p.y / BOX.h) * 100).toFixed(2)}%`;
        }
      }
    }
  }

  /** Write what each voice read at the playhead's month. */
  private render(): void {
    const t = this.month;
    if (t === undefined || !this.loaded) return;
    const list = this.mode === 'stage' ? [this.staves[this.active]].filter(Boolean) : this.staves;
    for (const s of list) {
      s.then.innerHTML = this.words(s, t);
      s.then.hidden = false;
      s.el.classList.add('is-then');
    }
    if (this.mode === 'stage') {
      for (const s of this.staves) {
        if (s !== this.staves[this.active]) {
          s.el.classList.remove('is-then');
          s.then.hidden = true;
        }
      }
    }
  }

  private words(s: Stave, t: number): string {
    let html = '';
    const official = s.voices.filter((v) => v.play.id === 'official');
    for (const v of official) {
      const r = reading(v, t);
      const p = v.play;
      const name = official.length > 1 ? `${esc(p.label)}: ` : '';
      if (!r) {
        html += `<p class="reading reading--none"><span class="reading__rest">${name}No official figure for ${monthLong(t)}.</span></p>`;
        continue;
      }
      const sign = p.mode === 'yoy' && r.v > 0 ? '+' : '';
      const when = p.freq === 'M' ? monthLong(r.t) : periodLabel(r.period);
      const rest =
        p.mode === 'yoy'
          ? `${name}change on a year earlier, ${when}`
          : p.smoothed
            ? `${name}${p.words ? `${esc(p.words)}, average of` : 'on average over'} the 12 months to ${when}`
            : `${name}${esc(p.words)}${p.words ? ', ' : ''}${when}`;
      html += `<p class="reading"><span class="reading__fig display">${sign}${fmt(r.v * p.scale, p.decimals)}${p.unit}</span><span class="reading__rest">${rest}</span></p>`;
    }
    if (!official.length) html += `<p class="reading reading--none"><span class="reading__rest">${monthLong(t)}</span></p>`;
    const atts = s.voices.filter((v) => v.play.id !== 'official');
    if (atts.length) {
      html += '<ul class="atts">';
      for (const v of atts) {
        const r = reading(v, t);
        const p = v.play;
        html += `<li class="att att--${p.id}"><i class="mark mark--${p.id}" aria-hidden="true"></i><span><b class="att__who">${p.label}</b> ${
          r ? `${fmt(r.v * p.scale, p.decimals)}${p.unit} ${esc(p.words)}, average of the 12 months to ${monthLong(r.t)}` : `no figure for ${monthLong(t)}`
        }</span></li>`;
      }
      html += '</ul>';
    }
    return html;
  }

  private announce(t: number): void {
    const s = this.staves[this.active];
    if (!s) return;
    const bits = s.voices.map((v) => {
      const r = reading(v, t);
      return `${v.play.label} ${r ? `${fmt(r.v * v.play.scale, v.play.decimals)}${v.play.unit}` : 'no figure'}`;
    });
    this.live.textContent = `${s.name}, ${monthLong(t)}. ${bits.join('. ')}.`;
  }

  /** One month of the active stave, as sound: each voice at its height on the staff. */
  private sing(t: number): void {
    if (!sound.on) return;
    const s = this.staves[this.active];
    if (!s) return;
    const z: Partial<Record<'official' | 'news' | 'search', number>> = {};
    for (const v of s.voices) {
      const p = along(v, t);
      if (p && z[v.play.id] === undefined) z[v.play.id] = p.z;
    }
    sound.month(z);
  }

  setActive(i: number, opts: { focus?: boolean } = {}): void {
    const n = clamp(i, 0, this.staves.length - 1);
    const changed = n !== this.active;
    this.active = n;
    this.staves.forEach((s, k) => s.el.classList.toggle('is-active', k === n));
    this.el.classList.add('has-active');
    if (opts.focus) this.staves[n].el.focus({ preventScroll: this.mode === 'stage' });
    if (changed) {
      sound.ui('take');
      this.render();
      this.listeners.forEach((fn) => fn(this.month, this.frac));
    }
  }

  /** Play from the first month to the last. Resolves when it ends or is stopped. */
  play(seconds = 16): Promise<void> {
    this.pause();
    if (reduced()) {
      this.set(this.t1, { quiet: true });
      return Promise.resolve();
    }
    this.playing = true;
    this.el.classList.add('is-playing');
    const span = this.t1 - this.t0;
    let at = this.month !== undefined && this.month < this.t1 ? this.month : this.t0;
    return new Promise((resolve) => {
      const off = onFrame((dt) => {
        at += (dt / seconds) * span;
        if (at >= this.t1) {
          this.set(this.t1);
          this.pause();
          return;
        }
        this.set(at);
      });
      this.stopPlay = () => {
        off();
        resolve();
      };
    });
  }

  pause(): void {
    this.playing = false;
    this.el.classList.remove('is-playing');
    this.stopPlay?.();
    this.stopPlay = undefined;
  }

  private bind(): void {
    const stage = this.mode === 'stage';
    const system = this.el.querySelector<HTMLElement>('[data-system]')!;
    let dragging = false;

    const staveOf = (e: Event): number => this.staves.findIndex((s) => s.el.contains(e.target as Node));
    const inPlot = (e: Event): boolean => Boolean((e.target as Element).closest?.('.stave__plot'));

    system.addEventListener('pointermove', (e) => {
      const i = staveOf(e);
      if (!inPlot(e) && !dragging) {
        if (!stage && e.pointerType === 'mouse') this.set(undefined);
        return;
      }
      if (i >= 0 && (!stage || !dragging)) this.setActive(i);
      // On the stage the score keeps playing under a passing pointer; pressing takes the playhead.
      if (stage && !dragging) return;
      this.set(this.monthAt(e.clientX));
    });
    system.addEventListener('pointerdown', (e) => {
      if (!inPlot(e)) return;
      const i = staveOf(e);
      if (i >= 0) this.setActive(i);
      if (stage) {
        this.pause();
        dragging = true;
        system.setPointerCapture(e.pointerId);
        this.el.classList.add('is-dragging');
      }
      this.set(this.monthAt(e.clientX));
    });
    const up = (e: PointerEvent): void => {
      if (!dragging) return;
      dragging = false;
      this.el.classList.remove('is-dragging');
      if (system.hasPointerCapture(e.pointerId)) system.releasePointerCapture(e.pointerId);
    };
    system.addEventListener('pointerup', up);
    system.addEventListener('pointercancel', up);
    if (!stage) {
      system.addEventListener('pointerleave', (e) => {
        if (e.pointerType === 'mouse') this.set(undefined);
      });
      // On a touch screen the playhead stays where it was left; a tap on the words puts it away.
      system.addEventListener('click', (e) => {
        if (!inPlot(e) && this.month !== undefined && !(e.target as Element).closest('a')) this.set(undefined);
      });
    }

    this.staves.forEach((s, i) => {
      s.el.addEventListener('focus', () => {
        this.setActive(i);
      });
      s.el.addEventListener('keydown', (e) => {
        const step = e.shiftKey ? 12 : 1;
        const cur = this.month ?? this.t1;
        let to: number | undefined;
        if (e.key === 'ArrowLeft') to = cur - step;
        else if (e.key === 'ArrowRight') to = this.month === undefined ? this.t1 : cur + step;
        else if (e.key === 'Home') to = this.t0;
        else if (e.key === 'End') to = this.t1;
        else if (e.key === 'Escape') {
          if (stage) this.pause();
          else this.set(undefined);
          return;
        } else if (stage && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
          e.preventDefault();
          this.setActive(i + (e.key === 'ArrowDown' ? 1 : -1), { focus: true });
          return;
        } else if (stage && (e.key === ' ' || e.key === 'Enter')) {
          e.preventDefault();
          if (this.playing) this.pause();
          else void this.play();
          return;
        } else return;
        e.preventDefault();
        if (stage) this.pause();
        void this.load().then(() => this.announce(this.month ?? this.t1));
        this.set(to, { say: this.loaded });
      });
      if (!stage) {
        s.el.addEventListener('blur', () => {
          if (!this.el.matches(':hover')) this.set(undefined);
        });
      }
    });
  }

  /** Each stave draws itself the first time it scrolls into view. */
  private drawIn(): void {
    const done = (el: HTMLElement): void => {
      el.classList.add('is-in', 'is-done');
    };
    if (reduced() || !('IntersectionObserver' in window)) {
      this.staves.forEach((s) => done(s.el));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          const el = e.target as HTMLElement;
          io.unobserve(el);
          el.classList.add('is-in');
          window.setTimeout(() => el.classList.add('is-done'), 2200);
        }
      },
      { rootMargin: '0px 0px -18% 0px', threshold: 0.12 },
    );
    this.staves.forEach((s) => io.observe(s.el));
  }
}

const views = new Map<HTMLElement, ScoreView>();
/** The view for a score on the page, made the first time it is asked for. */
export function scoreView(el: HTMLElement): ScoreView {
  let v = views.get(el);
  if (!v) {
    v = new ScoreView(el);
    views.set(el, v);
  }
  return v;
}
