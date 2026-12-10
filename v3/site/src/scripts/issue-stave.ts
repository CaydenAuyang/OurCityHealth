// The issue page's playhead (the city page's is scripts/score.ts): point at any stave (or focus it and use the arrow keys) and one
// line runs through every stave at the same month, like a cursor in a score.
// Also draws each chart as far as the page has been scrolled, and turns the readings over.
import { meanBetweenCuts, monthIndex, roundHalfAway, yearOnYear, type Obs } from '../lib/series';
import { dataFile } from './core';
import { scrollReveal } from './reveal';
import './turn';

// The values the playhead reads out are not written into the page. They are read
// from the public data files under /data/ (the same files the build reads), fetched
// the first time a stave is pointed at. Each stave says which file to read and how:
// as stored, as the average of the 12 months ending at each point, or as the change
// on a year earlier. The arithmetic is the same code the build uses.
interface SeriesRef {
  file: string;
  component?: number;
  category?: string;
}
interface VoiceData {
  id: string;
  label: string;
  unit: string;
  scale: number;
  decimals: number;
  smoothed: boolean;
  src: SeriesRef;
  mode: 'identity' | 'mean' | 'yoy';
  perYear: number;
  cuts?: number[];
}
interface StaveData {
  t0: number;
  t1: number;
  voices: VoiceData[];
}
type Pt = { t: number; v: number };
interface OfficialFile {
  components: { values: { period: string; period_end: string; value: number | null }[] }[];
}
interface AttentionFile {
  months: string[];
  categories: Record<string, { share: (number | null)[] }>;
}

const series = new Map<string, Pt[]>();
const seriesKey = (v: VoiceData) => `${v.src.file}|${v.src.component ?? v.src.category}|${v.mode}`;
/** Work out the points a voice reads out, once, from its stored series. */
async function loadPoints(v: VoiceData): Promise<void> {
  const key = seriesKey(v);
  if (series.has(key)) return;
  const obs: Obs[] = [];
  if (v.src.component !== undefined) {
    const f = await dataFile<OfficialFile>(v.src.file);
    for (const r of f.components[v.src.component]?.values ?? []) {
      if (r.value !== null) obs.push({ t: monthIndex(r.period_end.slice(0, 7)), v: r.value, ptr: '', period: r.period });
    }
  } else {
    const f = await dataFile<AttentionFile>(v.src.file);
    (f.categories[v.src.category ?? '']?.share ?? []).forEach((x, i) => {
      if (x !== null && x !== undefined) obs.push({ t: monthIndex(f.months[i]), v: x, ptr: '', period: f.months[i] });
    });
  }
  series.set(key, v.mode === 'mean' ? meanBetweenCuts(obs, v.perYear, v.cuts) : v.mode === 'yoy' ? yearOnYear(obs) : obs);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monthLabel = (t: number) => `${MONTHS[((t % 12) + 12) % 12]} ${2000 + Math.floor(t / 12)}`;
const fmt = (v: number, d: number) => {
  const dec = d >= 0 ? d : Math.abs(v) >= 100 ? 0 : 1;
  return roundHalfAway(v, dec).toLocaleString('en-GB', { minimumFractionDigits: dec, maximumFractionDigits: dec });
};

const score = document.querySelector<HTMLElement>('[data-score]');
if (score) {
  const staves = [...score.querySelectorAll<HTMLElement>('[data-stave]')].map((el) => ({
    el,
    data: { t0: Number(el.dataset.t0), t1: Number(el.dataset.t1), voices: JSON.parse(el.dataset.voices ?? '[]') } as StaveData,
    cursor: el.querySelector<HTMLElement>('.stave__cursor')!,
    readout: el.querySelector<HTMLElement>('.stave__readout')!,
  }));
  const chip = score.querySelector<HTMLElement>('[data-playhead-chip]');
  let t: number | undefined;

  const nearest = (v: VoiceData, at: number, t0: number) => {
    let best: Pt | undefined;
    for (const p of series.get(seriesKey(v)) ?? []) if (p.t >= t0 && (!best || Math.abs(p.t - at) < Math.abs(best.t - at))) best = p;
    return best && Math.abs(best.t - at) <= 6 ? best : undefined;
  };

  const show = (at: number, active?: HTMLElement) => {
    t = at;
    // Fetch the active stave's data the first time it is needed, then draw again.
    const act = staves.find((s) => s.el === active);
    const missing = act?.data.voices.filter((v) => !series.has(seriesKey(v))) ?? [];
    if (act && missing.length && !act.el.dataset.loading) {
      act.el.dataset.loading = '';
      Promise.all(missing.map(loadPoints))
        .then(() => {
          delete act.el.dataset.loading;
          act.el.dataset.loaded = '';
          if (t !== undefined && !act.readout.hidden) show(t, act.el);
        })
        .catch(() => {
          act.el.dataset.failed = '';
        });
    }
    for (const s of staves) {
      const x = ((at - s.data.t0) / (s.data.t1 - s.data.t0)) * 100;
      s.cursor.style.left = `${x}%`;
      s.cursor.hidden = false;
      if (s.el !== active) {
        s.readout.hidden = true;
        continue;
      }
      s.readout.replaceChildren();
      const head = document.createElement('strong');
      head.textContent = monthLabel(at);
      s.readout.append(head);
      for (const v of s.data.voices) {
        const p = nearest(v, at, s.data.t0);
        const row = document.createElement('span');
        row.className = `r r--${v.id}`;
        const val = document.createElement('b');
        const ready = series.has(seriesKey(v));
        val.textContent = p ? `${fmt(p.v * v.scale, v.decimals)}${v.unit}` : ready ? 'no figure' : s.el.dataset.failed !== undefined ? 'not loaded' : '…';
        row.append(val, ` ${v.label}`);
        s.readout.append(row);
      }
      if (s.data.voices.some((v) => v.smoothed)) {
        const note = document.createElement('small');
        note.textContent = s.data.voices.every((v) => v.smoothed) ? 'Averages of the 12 months to this month' : 'News and search: averages of the 12 months to this month';
        s.readout.append(note);
      }
      s.readout.style.left = `${Math.max(12, Math.min(88, x))}%`;
      s.readout.hidden = false;
    }
    if (chip) {
      const s0 = staves[0].data;
      chip.textContent = monthLabel(at);
      chip.style.left = `${((at - s0.t0) / (s0.t1 - s0.t0)) * 100}%`;
      chip.hidden = false;
    }
  };

  const hide = () => {
    t = undefined;
    for (const s of staves) {
      s.cursor.hidden = true;
      s.readout.hidden = true;
    }
    if (chip) chip.hidden = true;
  };

  for (const s of staves) {
    const { t0, t1 } = s.data;
    s.el.addEventListener('pointermove', (e) => {
      const r = s.el.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      show(Math.round(t0 + f * (t1 - t0)), s.el);
    });
    s.el.addEventListener('pointerleave', () => {
      if (document.activeElement !== s.el) hide();
    });
    s.el.addEventListener('focus', () => show(t ?? t1, s.el));
    s.el.addEventListener('blur', hide);
    s.el.addEventListener('keydown', (e) => {
      const step = e.shiftKey ? 12 : 1;
      let next = t ?? t1;
      if (e.key === 'ArrowLeft') next -= step;
      else if (e.key === 'ArrowRight') next += step;
      else if (e.key === 'Home') next = t0;
      else if (e.key === 'End') next = t1;
      else if (e.key === 'Escape') return hide();
      else return;
      e.preventDefault();
      show(Math.max(t0, Math.min(t1, next)), s.el);
    });
  }
}

// Lines and section rules draw as far as the reader has scrolled. Without script, or with
// reduced motion, everything is simply there.
scrollReveal([...document.querySelectorAll<HTMLElement>('[data-reveal]')]);

// The head's line stays exactly where it is while the reading under it is turned to a longer
// side: its drawing is held at the size it had, and the row it sits in gives up the empty band
// under it, so the head keeps its height and the page does not move.
const head = document.querySelector<HTMLElement>('[data-ihead]');
const headLine = head?.querySelector<HTMLElement>('[data-ihead-line]');
let release = 0;
head?.addEventListener('och:turn', (e) => {
  if (!headLine) return;
  clearTimeout(release);
  if ((e as CustomEvent<{ turned: boolean }>).detail.turned) {
    if (!head.classList.contains('is-held')) head.style.setProperty('--hold', `${headLine.offsetHeight}px`);
    head.classList.add('is-held');
  } else
    release = window.setTimeout(() => {
      head.classList.remove('is-held');
      head.style.removeProperty('--hold');
    }, 520);
});
