// Geometry for the stave: three voices on one five-line staff.
// Each voice is drawn against its own average over the score window, so
// lines with different units can share the staff without a second axis.
import { site } from '../config/site';
import type { IssueVM } from './data';
import { moments, type Derived } from './series';
import { cutMonths } from './compare';

export const STAVE = { height: 152, top: 36, gap: 20, width: 1000 } as const;
const MID = STAVE.top + 2 * STAVE.gap;

export interface StaveVoice {
  id: 'official' | 'news' | 'search';
  label: string;
  /** SVG path in the 1000 x 112 box. */
  d: string;
  /** Where the line ends, as a percent of the width and a pixel height. */
  endX: number;
  endY: number;
  /** Where the end label sits after nudging labels apart. */
  labelY: number;
  /** Where the label is stored, when it is a stored name (a component such as NO2). */
  labelPtr?: string;
  /** Where the playhead finds this voice's stored series: the data file, and the component or category in it. */
  src: SeriesRef;
  /** How the playhead turns the stored series into the value it reads out. */
  mode: PlayMode;
  perYear: number;
  cuts?: number[];
  unit: string;
  scale: number;
  /** Decimals to show; -1 picks by size. */
  decimals: number;
  /** True when the line is a 12-month average. */
  smoothed: boolean;
}

export type PlayMode = 'identity' | 'mean' | 'yoy';
const PER_YEAR = { M: 12, Q: 4, A: 1 } as const;
/** A stored series: a file under v3/data, and the official component or the attention category inside it. */
export interface SeriesRef {
  file: string;
  component?: number;
  category?: string;
}

function trace(pts: Derived[], t0: number, t1: number, flip: boolean, stepMonths: number) {
  const inWin = pts.filter((p) => p.t >= t0 && p.t <= t1);
  const { mean, sd } = moments(inWin, t0, t1);
  if (inWin.length < 2 || sd === 0) return undefined;
  const zs = inWin.map((p) => ((p.v - mean) / sd) * (flip ? -1 : 1));
  // A line that would leave the staff is drawn smaller as a whole, never cut off flat at its edge (as in lib/score.ts).
  const peak = Math.max(...zs.map(Math.abs));
  const fit = peak > site.staveClamp ? site.staveClamp / peak : 1;
  const xy = inWin.map((p, i) => ({ cut: p.cut, t: p.t, v: p.v, x: ((p.t - t0) / (t1 - t0)) * STAVE.width, y: MID - zs[i] * fit * STAVE.gap }));
  let d = '';
  xy.forEach((p, i) => {
    const broken = i === 0 || p.t - xy[i - 1].t > stepMonths || p.cut;
    d += `${broken ? 'M' : 'L'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
  });
  const end = xy[xy.length - 1];
  return { d, end, xy };
}

export function staveVoices(issue: IssueVM, t0: number, t1: number): StaveVoice[] {
  const out: StaveVoice[] = [];
  const o = issue.official;
  if (o) {
    const step = o.frequency === 'A' ? 12 : o.frequency === 'Q' ? 3 : 1;
    for (const [ci, k] of o.components.entries()) {
      const tr = trace(k.trend, t0, t1, o.worseWhen === 'lower', step);
      if (!tr) continue;
      const pct = o.displayKind === 'yoy' || o.unitShort === '%';
      const whole = !pct && k.raw.every((p) => Number.isInteger(p.v)) && !o.smoothed;
      out.push({
        id: 'official',
        label: k.name ?? 'Official',
        d: tr.d,
        endX: (tr.end.x / STAVE.width) * 100,
        endY: tr.end.y,
        labelY: tr.end.y,
        labelPtr: k.nameT?.ptr,
        src: { file: o.file, component: ci },
        mode: o.smoothed ? 'mean' : o.displayKind === 'yoy' ? 'yoy' : 'identity',
        perYear: PER_YEAR[o.frequency],
        cuts: cutMonths(o),
        unit: pct ? '%' : '',
        scale: 1,
        decimals: pct ? 1 : whole ? 0 : -1,
        smoothed: o.smoothed,
      });
    }
  }
  for (const a of [issue.news, issue.search]) {
    if (!a || !a.drawn) continue;
    const tr = trace(a.trend, t0, t1, false, 1);
    if (!tr) continue;
    out.push({
      id: a.kind,
      label: a.kind === 'news' ? 'News' : 'Search',
      d: tr.d,
      endX: (tr.end.x / STAVE.width) * 100,
      endY: tr.end.y,
      labelY: tr.end.y,
      src: { file: a.file, category: issue.id },
      mode: 'mean',
      perYear: 12,
      unit: '%',
      scale: 100,
      decimals: 1,
      smoothed: true,
    });
  }
  // Nudge end labels apart so none overlap; a leader joins a moved label to its line.
  const sorted = [...out].sort((a, b) => a.endY - b.endY);
  const MIN = 16;
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i].labelY - sorted[i - 1].labelY < MIN) sorted[i].labelY = sorted[i - 1].labelY + MIN;
  }
  const overflow = sorted.length ? sorted[sorted.length - 1].labelY - (STAVE.height - 8) : 0;
  if (overflow > 0) {
    sorted[sorted.length - 1].labelY -= overflow;
    for (let i = sorted.length - 2; i >= 0; i--) {
      if (sorted[i + 1].labelY - sorted[i].labelY < MIN) sorted[i].labelY = sorted[i + 1].labelY - MIN;
    }
  }
  return out;
}

/** January of each year inside the window, as a percent of the width. */
export function yearTicks(t0: number, t1: number): { year: number; x: number }[] {
  const out: { year: number; x: number }[] = [];
  for (let t = Math.ceil(t0 / 12) * 12; t <= t1; t += 12) out.push({ year: 2000 + t / 12, x: ((t - t0) / (t1 - t0)) * 100 });
  return out;
}
