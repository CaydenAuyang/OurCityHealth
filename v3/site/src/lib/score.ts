// Geometry for the score: every stave of a city on one shared time axis.
// A voice is drawn against its own average over the score window (the stave rule,
// DESIGN.md section 1), so lines with different units can share one staff.
import type { IssueVM, OfficialVM, Text } from './data';
import { countedUnit } from './sentence';
import { moments, type Derived } from './series';
import { cutMonths } from './compare';

/** The box every stave is drawn in. Staff lines sit one standard deviation apart. */
export const BOX = { w: 1000, h: 200, mid: 100, unit: 26 } as const;
/**
 * How far a line may travel from the middle, in standard deviations. The open stave's box shows
 * 100/128 of the drawing (score.css: its field reaches 14% past the box above and below), which is
 * 3.0 deviations each way; this keeps the tip of a peak inside it, clear of the soft edge under
 * the measure's name.
 */
export const REACH = 2.7;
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
  /** For yearly figures: each figure's place, as a percent of the width and height. A year's figure is a point, so it is drawn as one. */
  notes?: { x: number; y: number }[];
  /** The first and last stored periods the line draws, each pointing at where it is stored. */
  from: Text;
  to: Text;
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
    /** Each value already covers twelve months (lib/data.ts OfficialVM.windowed). */
    windowed?: boolean;
    /** The words that follow the figure ("offences per month"), for the reading at the playhead. */
    words: string;
    freq: 'M' | 'Q' | 'A';
    /** Months where a change of definition, method or area starts: no mean spans one. */
    cuts?: number[];
  };
}

const periodOf = (p: Derived): Text => ({ text: p.period, ptr: p.from[p.from.length - 1].replace(/\/value$/, '/period') });

function trace(pts: Derived[], t0: number, t1: number, flip: boolean, stepMonths: number) {
  const inWin = pts.filter((p) => p.t >= t0 && p.t <= t1);
  const { mean, sd } = moments(inWin, t0, t1);
  if (inWin.length < 2 || sd === 0) return undefined;
  const zs = inWin.map((p) => ((p.v - mean) / sd) * (flip ? -1 : 1));
  // A line that would leave the open stave's box is drawn smaller as a whole. Cutting it off at the
  // edge gave a peak a flat top it never had, and past the box it ran under the measure's name.
  const peak = Math.max(...zs.map(Math.abs));
  const fit = peak > REACH ? REACH / peak : 1;
  const xy = inWin.map((p, i) => ({ cut: p.cut, t: p.t, x: ((p.t - t0) / (t1 - t0)) * BOX.w, y: BOX.mid - zs[i] * fit * BOX.unit }));
  let d = '';
  xy.forEach((p, i) => {
    const broken = i === 0 || p.t - xy[i - 1].t > stepMonths || p.cut;
    d += `${broken ? 'M' : 'L'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
  });
  return { d, xy, end: xy[xy.length - 1], from: periodOf(inWin[0]), to: periodOf(inWin[inWin.length - 1]) };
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
        notes: o.frequency === 'A' ? tr.xy.map((q) => ({ x: (q.x / BOX.w) * 100, y: (q.y / BOX.h) * 100 })) : undefined,
        from: tr.from,
        to: tr.to,
        play: {
          id: 'official',
          label,
          src: { file: o.file, component: ci },
          mode: o.smoothed ? 'mean' : o.displayKind === 'yoy' ? 'yoy' : 'identity',
          perYear: PER_YEAR[o.frequency],
          cuts: cutMonths(o),
          unit: pct ? '%' : '',
          scale: 1,
          // The same places the sentence beside the stave uses (lib/sentence.ts, decimalsOf).
          decimals: pct ? 1 : whole || k.raw.every((p) => Number.isInteger(p.v)) ? 0 : size >= 100 ? 0 : size < 1 ? 2 : 1,
          smoothed: o.smoothed,
          windowed: o.windowed,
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
      from: tr.from,
      to: tr.to,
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

/** How many stored figures an issue's official line draws inside the window. None when no line can be drawn. */
export function officialFigures(issue: IssueVM, t0: number, t1: number): number {
  const o = issue.official;
  if (!o || !scoreVoices({ ...issue, news: undefined, search: undefined }, t0, t1).length) return 0;
  return Math.max(0, ...o.components.map((k) => k.trend.filter((p) => p.t >= t0 && p.t <= t1).length));
}

/**
 * The window a yearly line is drawn in when it stands alone (behind a city's name): its own
 * first to last year, with half a year of room at each end, so a few figures sit across the
 * staff like notes in their bars and are not left at one end of a long empty axis.
 */
export function ownWindow(issue: IssueVM, t0: number, t1: number): { t0: number; t1: number } {
  const ts = (issue.official?.components ?? []).flatMap((k) => k.trend.filter((p) => p.t >= t0 && p.t <= t1).map((p) => p.t));
  if (ts.length < 2) return { t0, t1 };
  return { t0: Math.min(...ts) - 6, t1: Math.max(...ts) + 6 };
}
