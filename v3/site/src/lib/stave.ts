// Geometry for the stave: three voices on one five-line staff.
// Each voice is drawn against its own average over the score window, so
// lines with different units can share the staff without a second axis.
import { site } from '../config/site';
import type { IssueVM } from './data';
import { moments, type Derived } from './series';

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
  /** Points for the hover readout: month, value shown, y in px. */
  pts: [number, number, number][];
  unit: string;
  scale: number;
  /** Decimals to show; -1 picks by size. */
  decimals: number;
  /** True when the line is a 12-month average. */
  smoothed: boolean;
}

const yOf = (z: number): number => MID - Math.max(-site.staveClamp, Math.min(site.staveClamp, z)) * STAVE.gap;

function trace(pts: Derived[], t0: number, t1: number, flip: boolean, stepMonths: number) {
  const inWin = pts.filter((p) => p.t >= t0 && p.t <= t1);
  const { mean, sd } = moments(inWin, t0, t1);
  if (inWin.length < 2 || sd === 0) return undefined;
  const xy = inWin.map((p) => {
    const z = ((p.v - mean) / sd) * (flip ? -1 : 1);
    return { t: p.t, v: p.v, x: ((p.t - t0) / (t1 - t0)) * STAVE.width, y: yOf(z) };
  });
  let d = '';
  xy.forEach((p, i) => {
    const broken = i === 0 || p.t - xy[i - 1].t > stepMonths;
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
    for (const k of o.components) {
      const tr = trace(k.trend, t0, t1, o.worseWhen === 'lower', step);
      if (!tr) continue;
      const pct = o.displayKind === 'yoy' || /^percent/.test(o.unit);
      const whole = !pct && k.raw.every((p) => Number.isInteger(p.v)) && !o.smoothed;
      out.push({
        id: 'official',
        label: k.name ? k.name.toUpperCase() : 'Official',
        d: tr.d,
        endX: (tr.end.x / STAVE.width) * 100,
        endY: tr.end.y,
        labelY: tr.end.y,
        pts: tr.xy.map((p) => [p.t, Number(p.v.toPrecision(6)), Math.round(p.y * 10) / 10]),
        unit: pct ? '%' : '',
        scale: 1,
        decimals: pct ? 1 : whole ? 0 : -1,
        smoothed: o.smoothed,
      });
    }
  }
  for (const a of [issue.news, issue.search]) {
    if (!a || !a.published) continue;
    const tr = trace(a.trend, t0, t1, false, 1);
    if (!tr) continue;
    out.push({
      id: a.kind,
      label: a.kind === 'news' ? 'News' : 'Search',
      d: tr.d,
      endX: (tr.end.x / STAVE.width) * 100,
      endY: tr.end.y,
      labelY: tr.end.y,
      pts: tr.xy.map((p) => [p.t, Number(p.v.toPrecision(5)), Math.round(p.y * 10) / 10]),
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
