// The score on a city page: which stave is being read, how far each has drawn, and the
// playhead. One line runs through every stave at the same month, and every stave says
// what its voices read that month.
//
// The values the playhead reads out are not written into the page. They are read
// from the public data files under /data/ (the same files the build reads), and
// each voice says which file to read and how: as stored, as the average of the 12
// months ending at each point, or as the change on a year earlier. The arithmetic
// is the same code the build uses (lib/series.ts).
import { meanBetweenCuts, monthIndex, yearOnYear, type Obs } from '../lib/series';
import { BOX } from '../lib/score';
import { formatNumber, periodEndLabel, periodLabel } from '../lib/format';
import { sound } from './audio';
import { clamp, dataFile, monthLong, monthShort, reduced } from './core';

interface Play {
  id: 'official' | 'news' | 'search';
  label: string;
  src: { file: string; component?: number; category?: string };
  mode: 'identity' | 'mean' | 'yoy';
  perYear: number;
  cuts?: number[];
  unit: string;
  scale: number;
  decimals: number;
  smoothed: boolean;
  windowed?: boolean;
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
  /** The playhead's mark on the open stave, and on the closed row when this is the row's line. */
  tick: HTMLElement;
  rowTick?: HTMLElement;
  values?: Map<number, { v: number; period: string }>;
  last?: { v: number; period: string; t: number };
}
interface Stave {
  el: HTMLElement;
  /** The closed row: one line. It takes the keyboard. */
  plot: HTMLElement;
  /** The opening under it: the stave drawn large, and its words. */
  read: HTMLElement;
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
  const pts = p.mode === 'mean' ? meanBetweenCuts(obs, p.perYear, p.cuts) : p.mode === 'yoy' ? yearOnYear(obs) : obs;
  v.values = new Map(pts.map((d) => [d.t, { v: d.v, period: d.period }]));
  const end = pts[pts.length - 1];
  if (end) v.last = { v: end.v, period: end.period, t: end.t };
}

const fmt = (v: number, d: number): string => formatNumber(v, d);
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
  readonly t0: number;
  readonly t1: number;
  readonly staves: Stave[];
  /** The month under the playhead, or undefined when the playhead is away. */
  month: number | undefined;
  active = 0;
  private chip: HTMLElement | null;
  private years: { el: HTMLElement; x: number; w: number }[] = [];
  private live: HTMLElement;
  private loaded = false;
  private loading?: Promise<void>;
  private frac = 1;
  /** Where each row holds at the top and at the foot of the window, in pixels. */
  private holds: { top: number; bottom: number }[] = [];

  constructor(el: HTMLElement) {
    this.el = el;
    this.t0 = Number(el.dataset.t0);
    this.t1 = Number(el.dataset.t1);
    this.chip = el.querySelector<HTMLElement>('[data-chip]');
    this.live = document.createElement('p');
    this.live.className = 'visually-hidden';
    this.live.setAttribute('aria-live', 'polite');
    el.append(this.live);

    this.staves = [...el.querySelectorAll<HTMLElement>('[data-stave]')].map((li) => {
      const plays = JSON.parse(li.dataset.voices ?? '[]') as Play[];
      const paths = [...li.querySelectorAll<SVGPathElement>('[data-open] path[data-voice]')];
      const open = li.querySelector<HTMLElement>('[data-open-voices]')!;
      const row = li.querySelector<HTMLElement>('[data-row-voices]')!;
      const mark = (id: string, into: HTMLElement): HTMLElement => {
        const tick = document.createElement('span');
        tick.className = `tick tick--${id}`;
        tick.hidden = true;
        into.append(tick);
        return tick;
      };
      // The closed row draws one line: the first official voice, or the first voice there is.
      const lead = Math.max(0, plays.findIndex((p) => p.id === 'official'));
      const voices = plays.map((play, i) => {
        const pts: Vertex[] = [];
        for (const m of (paths[i]?.getAttribute('d') ?? '').matchAll(/([ML])([\d.]+) ([\d.]+)/g)) {
          const x = Number(m[2]);
          pts.push({ t: Math.round(this.t0 + (x / BOX.w) * (this.t1 - this.t0)), x, y: Number(m[3]), brk: m[1] === 'M' });
        }
        return { play, pts, tick: mark(play.id, open), rowTick: i === lead ? mark(play.id, row) : undefined } as Voice;
      });
      return {
        el: li,
        plot: li.querySelector<HTMLElement>('.stave__plot')!,
        read: li.querySelector<HTMLElement>('.stave__reading')!,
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
    this.draw();
    this.follow();
  }

  /** Fetch every stored series this score reads from. */
  load(): Promise<void> {
    this.loading ??= Promise.all(this.staves.flatMap((s) => s.voices.map((v) => loadValues(v).catch(() => undefined)))).then(() => {
      this.loaded = true;
      if (this.month !== undefined) this.render();
    });
    return this.loading;
  }

  private field(): HTMLElement | null {
    return this.staves[0]?.plot.querySelector<HTMLElement>('.stave__field') ?? null;
  }

  private measure(): void {
    this.holds = this.staves.map((s) => {
      const cs = getComputedStyle(s.plot);
      return cs.position === 'sticky' ? { top: parseFloat(cs.top), bottom: parseFloat(cs.bottom) } : { top: NaN, bottom: NaN };
    });
    // Where each year sits on the axis, so the playhead's month can clear the ones it stands on.
    const axis = this.chip?.parentElement;
    const box = axis?.getBoundingClientRect();
    this.years = box
      ? [...axis!.querySelectorAll<HTMLElement>('span')].map((el) => {
          const r = el.getBoundingClientRect();
          return { el, x: r.left - box.left, w: r.width };
        })
      : [];
    if (this.month !== undefined) this.place();
  }

  /** The month under a horizontal position in the window, read on the lines the pointer is on: on a
   *  phone the open stave is wider than the rows. */
  monthAt(clientX: number, on?: EventTarget | null): number {
    const lines = (on as Element | null)?.closest?.('.stave__open, .stave__plot');
    const r = (lines?.querySelector<HTMLElement>('.stave__field') ?? this.field())?.getBoundingClientRect();
    if (!r || !r.width) return this.t1;
    return Math.round(this.t0 + clamp((clientX - r.left) / r.width, 0, 1) * (this.t1 - this.t0));
  }

  /** Put the playhead at a month, or take it away. */
  set(at: number | undefined, opts: { say?: boolean | number } = {}): void {
    const before = this.month;
    if (at === undefined) {
      this.month = undefined;
      this.frac = 1;
      if (this.chip) this.chip.hidden = true;
      this.years.forEach((y) => y.el.classList.remove('is-under'));
      this.el.classList.remove('is-scrubbing');
      this.el.style.removeProperty('--play');
      for (const s of this.staves) {
        s.el.classList.remove('is-then');
        s.then.hidden = true;
        s.read.style.minHeight = '';
        s.voices.forEach((v) => {
          v.tick.hidden = true;
          if (v.rowTick) v.rowTick.hidden = true;
        });
      }
      return;
    }
    const t = Math.round(clamp(at, this.t0, this.t1));
    this.frac = (t - this.t0) / (this.t1 - this.t0);
    if (before === undefined) {
      // Hold each opening's height, so swapping its words never moves the staves under the pointer.
      const tall = this.staves.map((s) => s.read.offsetHeight);
      this.staves.forEach((s, i) => (s.read.style.minHeight = `${tall[i]}px`));
      this.el.classList.add('is-scrubbing');
      if (!this.loaded) void this.load();
    }
    this.month = t;
    this.place();
    if (t !== before) {
      this.render();
      this.sing(t);
      if (opts.say !== undefined && opts.say !== false) this.announce(t, opts.say === true ? this.active : opts.say);
    }
  }

  private place(): void {
    this.el.style.setProperty('--play', this.frac.toFixed(4));
    if (this.chip && this.month !== undefined) {
      const axisW = this.chip.parentElement?.clientWidth ?? 0;
      this.chip.hidden = false;
      this.chip.style.left = `${(this.frac * 100).toFixed(2)}%`;
      this.chip.textContent = monthShort(this.month);
      // Near an edge the chip stays inside the axis.
      const edge = this.frac < 0.06 ? 0 : this.frac > 0.94 ? 1 : 0.5;
      this.chip.style.transform = `translate(${-edge * 100}%, -50%)`;
      const cw = this.chip.offsetWidth;
      const left = this.frac * axisW - edge * cw;
      for (const y of this.years) y.el.classList.toggle('is-under', y.x + y.w > left - 10 && y.x < left + cw + 10);
    }
    const t = this.month ?? this.t1;
    for (const s of this.staves) {
      for (const v of s.voices) {
        const p = along(v, t);
        for (const tick of [v.tick, v.rowTick]) {
          if (!tick) continue;
          tick.hidden = !p;
          if (p) {
            tick.style.left = `${(this.frac * 100).toFixed(3)}%`;
            tick.style.top = `${((p.y / BOX.h) * 100).toFixed(2)}%`;
          }
        }
      }
    }
  }

  /** Write what each voice read at the playhead's month. */
  private render(): void {
    const t = this.month;
    if (t === undefined || !this.loaded) return;
    for (const s of this.staves) {
      s.then.innerHTML = this.words(s, t);
      s.then.hidden = false;
      s.el.classList.add('is-then');
    }
  }

  private words(s: Stave, t: number): string {
    let html = '<div class="stave__says">';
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
            : p.windowed
              ? `${name}${esc(p.words)}${p.words ? ', ' : ''}the 12 months to ${periodEndLabel(r.period)}`
            : `${name}${esc(p.words)}${p.words ? ', ' : ''}${when}`;
      html += `<p class="reading"><span class="reading__fig">${sign}${fmt(r.v * p.scale, p.decimals)}${p.unit}</span> <span class="reading__rest">${rest}</span></p>`;
    }
    if (!official.length) html += `<p class="reading reading--none"><span class="reading__rest">${monthLong(t)}</span></p>`;
    html += '</div>';
    const atts = s.voices.filter((v) => v.play.id !== 'official');
    if (atts.length) {
      html += '<div class="stave__side"><ul class="atts">';
      for (const v of atts) {
        const r = reading(v, t);
        const p = v.play;
        html += `<li class="att att--${p.id}"><i class="mark mark--${p.id}" aria-hidden="true"></i><span><b class="att__who">${p.label}</b> ${
          r ? `${fmt(r.v * p.scale, p.decimals)}${p.unit} ${esc(p.words)}, average of the 12 months to ${monthLong(r.t)}` : `no figure for ${monthLong(t)}`
        }</span></li>`;
      }
      html += '</ul></div>';
    }
    return html;
  }

  /** Say one stave's values for a month: the row whose keys were pressed. */
  private announce(t: number, i = this.active): void {
    const s = this.staves[i];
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

  setActive(i: number): void {
    const n = clamp(i, 0, this.staves.length - 1);
    const changed = n !== this.active;
    this.active = n;
    this.staves.forEach((s, k) => s.el.classList.toggle('is-active', k === n));
    this.el.classList.add('has-active');
    if (changed) sound.ui('take');
  }

  private bind(): void {
    const system = this.el.querySelector<HTMLElement>('[data-system]')!;
    let pressed: { x: number; y: number } | undefined;
    const staveOf = (e: Event): number => this.staves.findIndex((s) => s.el.contains(e.target as Node));
    // The playhead answers on a closed row and on the open stave alike.
    const onLines = (e: Event): boolean => Boolean((e.target as Element).closest?.('.stave__plot, .stave__open')) && staveOf(e) >= 0;
    const onRow = (e: Event): boolean => Boolean((e.target as Element).closest?.('.stave__plot')) && staveOf(e) >= 0;

    // A finger on the lines is most often a scroll on its way past. It picks a month only once it
    // moves sideways (the lines leave vertical pans to the browser, which then cancels the pointer),
    // or with a tap on the open stave. A cancelled press puts back the month that was there before.
    let finger: { id: number; x: number; y: number; before: number | undefined; scrub: boolean } | undefined;
    const touch = (e: PointerEvent): boolean => e.pointerType === 'touch';
    system.addEventListener('pointermove', (e) => {
      if (touch(e)) {
        if (!finger || finger.id !== e.pointerId) return;
        const dx = Math.abs(e.clientX - finger.x);
        if (!finger.scrub && dx > 8 && dx > Math.abs(e.clientY - finger.y)) finger.scrub = true;
        if (finger.scrub) this.set(this.monthAt(e.clientX, e.target));
        return;
      }
      if (!onLines(e)) {
        if (e.pointerType === 'mouse') this.set(undefined);
        return;
      }
      this.set(this.monthAt(e.clientX, e.target));
    });
    system.addEventListener('pointerdown', (e) => {
      if (!onLines(e)) return;
      pressed = { x: e.clientX, y: e.clientY };
      if (touch(e)) {
        finger = { id: e.pointerId, x: e.clientX, y: e.clientY, before: this.month, scrub: false };
        return;
      }
      this.set(this.monthAt(e.clientX, e.target));
    });
    system.addEventListener('pointerup', (e) => {
      if (!finger || finger.id !== e.pointerId) return;
      const tap = !finger.scrub && Math.hypot(e.clientX - finger.x, e.clientY - finger.y) < 8;
      finger = undefined;
      if (tap && (e.target as Element).closest?.('.stave__open')) this.set(this.monthAt(e.clientX, e.target));
    });
    system.addEventListener('pointercancel', (e) => {
      if (!finger || finger.id !== e.pointerId) return;
      const { before } = finger;
      finger = undefined;
      pressed = undefined;
      if (this.month !== before) this.set(before);
    });
    system.addEventListener('pointerleave', (e) => {
      if (e.pointerType === 'mouse') this.set(undefined);
    });
    // On a touch screen the playhead stays where it was left; a tap on the words puts it away.
    system.addEventListener('click', (e) => {
      if (!onLines(e) && this.month !== undefined && !(e.target as Element).closest('a')) this.set(undefined);
      // A press on a row, without a drag along it, opens the score at that stave: the row under the
      // middle of the press. A row is thinner than a finger, and Chromium moves a touch's target to
      // the row below (touch adjustment), so a tap on one row opened the next.
      if (onRow(e) && pressed && Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y) < 8) {
        const under = document.elementFromPoint(pressed.x, pressed.y);
        const k = under?.closest('.stave__plot') ? this.staves.findIndex((s) => s.el.contains(under)) : -1;
        this.goTo(k >= 0 ? k : staveOf(e));
      }
    });

    this.staves.forEach((s, i) => {
      s.plot.addEventListener('focus', () => {
        // Reaching a row by keyboard opens the score there, so its words and its link are in view next.
        if (s.plot.matches(':focus-visible')) this.goTo(i);
      });
      s.plot.addEventListener('keydown', (e) => {
        const step = e.shiftKey ? 12 : 1;
        const cur = this.month ?? this.t1;
        let to: number | undefined;
        if (e.key === 'ArrowLeft') to = cur - step;
        else if (e.key === 'ArrowRight') to = this.month === undefined ? this.t1 : cur + step;
        else if (e.key === 'Home') to = this.t0;
        else if (e.key === 'End') to = this.t1;
        else if (e.key === 'Escape') return this.set(undefined);
        else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          this.staves[clamp(i + (e.key === 'ArrowDown' ? 1 : -1), 0, this.staves.length - 1)].plot.focus({ preventScroll: true });
          return;
        } else if (e.key === ' ' || e.key === 'Enter') {
          e.preventDefault();
          this.goTo(i);
          return;
        } else return;
        e.preventDefault();
        this.setActive(i);
        void this.load().then(() => this.announce(this.month ?? this.t1, i));
        this.set(to, { say: this.loaded ? i : false });
      });
      s.plot.addEventListener('blur', () => {
        if (!this.el.matches(':hover')) this.set(undefined);
      });
    });
  }

  /** Open the score at a stave: bring its opening up under its row. */
  goTo(i: number): void {
    const s = this.staves[i];
    if (!s) return;
    s.read.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' });
  }

  /**
   * Which stave is being read, and how far each open stave has drawn. The stave being read is
   * the one whose opening fills most of the room between the rows. An open stave draws from the
   * left as its opening rises into that room: it only ever grows, and once whole it stays whole.
   */
  private follow(): void {
    const still = reduced();
    const far = this.staves.map(() => 0);
    if (still) this.staves.forEach((s) => s.el.classList.add('is-read'));
    let queued = false;
    const look = (): void => {
      queued = false;
      const vh = window.innerHeight;
      let on = -1;
      this.staves.forEach((s, i) => {
        const h = this.holds[i];
        const row = s.plot.offsetHeight;
        const top = s.read.getBoundingClientRect().top;
        const held = h && !Number.isNaN(h.top);
        // The room this stave's opening has: from under its own row, held at the top, to the next row, held at the foot.
        const roomTop = held ? h.top + row : 0;
        const roomBottom = held ? vh - h.bottom : vh;
        if (top <= (roomTop + roomBottom) / 2) on = i;
        if (!still && far[i] < 1) {
          const p = clamp((roomBottom - top) / Math.max(1, (roomBottom - roomTop) * 0.62), 0, 1);
          if (p > far[i]) {
            far[i] = p;
            s.el.style.setProperty('--od', p.toFixed(4));
            if (p >= 1) s.el.classList.add('is-read');
          }
        }
      });
      // Past the last words, nothing is being read.
      const last = this.staves[this.staves.length - 1];
      if (last && last.read.getBoundingClientRect().bottom < vh * 0.3) on = -1;
      if (on === this.active && this.el.classList.contains('has-active') === on >= 0) return;
      if (on < 0) {
        this.active = 0;
        this.el.classList.remove('has-active');
        this.staves.forEach((s) => s.el.classList.remove('is-active'));
        return;
      }
      this.setActive(on);
    };
    const ask = (): void => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(look);
    };
    window.addEventListener('scroll', ask, { passive: true });
    window.addEventListener('resize', ask);
    ask();
  }

  /**
   * The rows draw as far as the reader has scrolled. `--draw` runs from 0, when the axis meets
   * the foot of the window, to 1, when it has risen 60% of the way up. It only ever grows, and
   * once it reaches 1 the rows are plain again.
   */
  private draw(): void {
    // Every row of the system, the staves at rest too.
    const rows = [...this.el.querySelectorAll<HTMLElement>('.stave')];
    const axis = this.el.querySelector<HTMLElement>('[data-axis]');
    if (reduced() || !axis) {
      rows.forEach((el) => el.classList.add('is-in'));
      return;
    }
    let far = 0;
    let asked = false;
    const read = (): void => {
      asked = false;
      const vh = window.innerHeight || 1;
      const p = clamp((vh - axis.getBoundingClientRect().top) / (vh * 0.6), 0, 1);
      if (p <= far) return;
      far = p;
      this.el.style.setProperty('--draw', far.toFixed(4));
      if (far >= 1) {
        window.removeEventListener('scroll', ask);
        window.removeEventListener('resize', ask);
        rows.forEach((el) => el.classList.add('is-in'));
      }
    };
    const ask = (): void => {
      if (asked) return;
      asked = true;
      requestAnimationFrame(read);
    };
    window.addEventListener('scroll', ask, { passive: true });
    window.addEventListener('resize', ask);
    read();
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
