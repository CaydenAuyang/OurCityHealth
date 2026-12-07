// Geometry for the score: every stave of a city on one shared time axis.
// A voice is drawn against its own average over the score window (the stave rule,
// DESIGN.md section 1), so lines with different units can share one staff.
import { site } from '../config/site';
import type { IssueVM, OfficialVM } from './data';
import { countedUnit } from './sentence';
import { moments, type Derived } from './series';

/** The box every stave is drawn in. Staff lines sit one standard deviation apart. */
export const BOX = { w: 1000, h: 200, mid: 100, unit: 26 } as const;
export const STAFF_LINES = [-2, -1, 0, 1, 2].map((z) => BOX.mid - z * BOX.unit);

export type PlayMode = 'identity' | 'mean' | 'yoy';
const PER_YEAR = { M: 12, Q: 4, A: 1 } as const;

/** A stored series: a file under v3/data, and the official component or the attention category inside it. */
export interface SeriesRef {
  file: string;
  component?: number;
  category?: string;
}

export interface ScoreVoice {
  id: 'official' | 'news' | 'search';
  label: string;
  /** Where the label is stored, when it is a stored name (a component such as NO2). */
  labelPtr?: string;
  /** SVG path in the BOX. Each vertex is one stored period. */
  d: string;
  /** Where the line ends, as a percent of the box width and height. */
  endX: number;
  endY: number;
  /** Where the end label sits after nudging labels apart, as a percent of the height. */
  labelY: number;
  /** What the playhead needs to read this voice's stored series and say its value. */
  play: {
    id: string;
    label: string;
    src: SeriesRef;
    mode: PlayMode;
    perYear: number;
    unit: string;
    scale: number;
    decimals: number;
    smoothed: boolean;
    /** The words that follow the figure ("offences per month"), for the reading at the playhead. */
    words: string;
    freq: 'M' | 'Q' | 'A';
  };
}

const yOf = (z: number): number => BOX.mid - Math.max(-site.staveClamp, Math.min(site.staveClamp, z)) * BOX.unit;

function trace(pts: Derived[], t0: number, t1: number, flip: boolean, stepMonths: number) {
  const inWin = pts.filter((p) => p.t >= t0 && p.t <= t1);
  const { mean, sd } = moments(inWin, t0, t1);
  if (inWin.length < 2 || sd === 0) return undefined;
  const xy = inWin.map((p) => {
    const z = ((p.v - mean) / sd) * (flip ? -1 : 1);
    return { t: p.t, x: ((p.t - t0) / (t1 - t0)) * BOX.w, y: yOf(z) };
  });
  let d = '';
  xy.forEach((p, i) => {
    const broken = i === 0 || p.t - xy[i - 1].t > stepMonths;
    d += `${broken ? 'M' : 'L'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
  });
  return { d, end: xy[xy.length - 1] };
}

/** The words after an official figure, as the sentence template writes them. */
export function unitWords(o: OfficialVM): string {
  if (o.displayKind === 'yoy') return '';
  const pct = o.unitShort === '%';
  const short = !pct && (o.unitShort === 'index' || o.unitShort === 'points');
  if (!pct && !short && countedUnit(o)) return o.unit.replace(/^number/, o.unitShort);
  return pct ? o.unit.replace(/^percent\s*/, '') : short ? o.unitShort : o.unit;
}

export function scoreVoices(issue: IssueVM, t0: number, t1: number): ScoreVoice[] {
  const out: ScoreVoice[] = [];
  const o = issue.official;
  if (o) {
    const step = o.frequency === 'A' ? 12 : o.frequency === 'Q' ? 3 : 1;
    for (const [ci, k] of o.components.entries()) {
      const tr = trace(k.trend, t0, t1, o.worseWhen === 'lower', step);
      if (!tr) continue;
      const pct = o.displayKind === 'yoy' || o.unitShort === '%';
      const whole = !pct && k.raw.every((p) => Number.isInteger(p.v)) && !o.smoothed;
      const size = Math.abs(k.raw[k.raw.length - 1]?.v ?? 0);
      const label = k.name ?? 'Official';
      out.push({
        id: 'official',
        label,
        labelPtr: k.nameT?.ptr,
        d: tr.d,
        endX: (tr.end.x / BOX.w) * 100,
        endY: (tr.end.y / BOX.h) * 100,
        labelY: (tr.end.y / BOX.h) * 100,
        play: {
          id: 'official',
          label,
          src: { file: o.file, component: ci },
          mode: o.smoothed ? 'mean' : o.displayKind === 'yoy' ? 'yoy' : 'identity',
          perYear: PER_YEAR[o.frequency],
          unit: pct ? '%' : '',
          scale: 1,
          // The same places the sentence beside the stave uses (lib/sentence.ts, decimalsOf).
          decimals: pct ? 1 : whole || k.raw.every((p) => Number.isInteger(p.v)) ? 0 : size >= 100 ? 0 : size < 1 ? 2 : 1,
          smoothed: o.smoothed,
          words: unitWords(o),
          freq: o.frequency,
        },
      });
    }
  }
  for (const a of [issue.news, issue.search]) {
    if (!a || !a.drawn) continue;
    const tr = trace(a.trend, t0, t1, false, 1);
    if (!tr) continue;
    const label = a.kind === 'news' ? 'News' : 'Search';
    out.push({
      id: a.kind,
      label,
      d: tr.d,
      endX: (tr.end.x / BOX.w) * 100,
      endY: (tr.end.y / BOX.h) * 100,
      labelY: (tr.end.y / BOX.h) * 100,
      play: {
        id: a.kind,
        label,
        src: { file: a.file, category: issue.id },
        mode: 'mean',
        perYear: 12,
        unit: '%',
        scale: 100,
        decimals: 1,
        smoothed: true,
        words: a.kind === 'news' ? 'of local stories' : 'of tracked searches',
        freq: 'M',
      },
    });
  }
  // Nudge end labels apart so none overlap.
  const sorted = [...out].sort((a, b) => a.endY - b.endY);
  const MIN = 9.5;
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i].labelY - sorted[i - 1].labelY < MIN) sorted[i].labelY = sorted[i - 1].labelY + MIN;
  }
  const overflow = sorted.length ? sorted[sorted.length - 1].labelY - 96 : 0;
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

/** The eight issues with an official measure, and the ones followed through attention only. */
export function splitIssues(issues: IssueVM[]): { staves: IssueVM[]; coda: IssueVM[] } {
  const staves = issues.filter((i) => i.official || i.officialMissing);
  const coda = issues.filter((i) => !i.official && !i.officialMissing);
  return { staves, coda };
}
