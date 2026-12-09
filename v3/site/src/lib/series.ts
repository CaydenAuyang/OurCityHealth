// Series maths used to draw charts and build sentences. Every function is
// plain arithmetic on stored values: no number here comes from a model.

/** One stored value with the place it came from in v3/data. */
export interface Obs {
  /** Months since January 2000, at the period's end. */
  t: number;
  /** The stored value. */
  v: number;
  /** JSON pointer into the data file, for the trace test. */
  ptr: string;
  /** The period label as stored: 2025, 2025-Q3 or 2025-10. */
  period: string;
}

/** A value computed from stored values. `from` lists every input. */
export interface Derived {
  t: number;
  v: number;
  from: string[];
  derive: 'mean' | 'pct_change' | 'identity';
  period: string;
  /** The first point after a change of definition, method or area: a line is not drawn into it. */
  cut?: boolean;
  /** For a twelve-month mean: how many of its periods the publisher did not publish. */
  missing?: number;
}

export const monthIndex = (ym: string): number => {
  const [y, m] = ym.split('-').map(Number);
  return (y - 2000) * 12 + ((m ?? 12) - 1);
};

export const indexToYm = (t: number): { y: number; m: number } => ({
  y: 2000 + Math.floor(t / 12),
  m: (((t % 12) + 12) % 12) + 1,
});

const asDerived = (o: Obs): Derived => ({ t: o.t, v: o.v, from: [o.ptr], derive: 'identity', period: o.period });

/** Percent change on the value for the same period one year earlier. */
export function yearOnYear(obs: Obs[]): Derived[] {
  const byT = new Map(obs.map((o) => [o.t, o]));
  const out: Derived[] = [];
  for (const b of obs) {
    const a = byT.get(b.t - 12);
    if (!a || a.v === 0) continue;
    out.push({ t: b.t, v: (b.v / a.v - 1) * 100, from: [b.ptr, a.ptr], derive: 'pct_change', period: b.period });
  }
  return out;
}

/**
 * Mean of the periods in the 12 months ending at each point. At least five in
 * six of the periods must be present, so one missing month does not break the line.
 */
export function trailingMean(obs: Obs[], perYear: number): Derived[] {
  // A mean is made at every period from the first to the last figure, including a period the
  // publisher left out, as long as at least five in six of its twelve months are there. A mean
  // made only where a figure exists lost the year-earlier comparison whenever that one month
  // was missing (BLS has no October 2025: 32 US cities had no comparison, rescore 4).
  const need = Math.ceil((perYear * 5) / 6);
  const step = 12 / perYear;
  const out: Derived[] = [];
  if (!obs.length) return out;
  let lo = 0;
  let hi = 0;
  for (let t = obs[0].t; t <= obs[obs.length - 1].t; t += step) {
    while (hi < obs.length && obs[hi].t <= t) hi++;
    while (obs[lo].t <= t - 12) lo++;
    const win = obs.slice(lo, hi);
    if (win.length < need) continue;
    const v = win.reduce((s, o) => s + o.v, 0) / win.length;
    const own = obs[hi - 1]?.t === t ? obs[hi - 1] : undefined;
    out.push({ t, v, from: win.map((o) => o.ptr), derive: 'mean', period: own ? own.period : periodAt(t, perYear), missing: perYear - win.length });
  }
  return out;
}

/**
 * Twelve-month means made within the stretch between cuts only (a change of definition, method or
 * area). After a cut the first mean is the one whose twelve months all sit after it, so no mean
 * mixes both sides. The page and the playhead both use this, so a readout never shows a mean the
 * line does not draw.
 */
export function meanBetweenCuts(obs: Obs[], perYear: number, cuts: number[] = []): Derived[] {
  const edges = [-Infinity, ...[...cuts].sort((a, b) => a - b), Infinity];
  const lead = 12 - 12 / perYear;
  return edges.slice(1).flatMap((hi, i) =>
    trailingMean(obs.filter((o) => o.t >= edges[i] && o.t < hi), perYear).filter((d) => i === 0 || d.t - lead >= edges[i]),
  );
}

/** The stored form of the period ending at month `t`: "2025-10" for a month, "2025-Q4" for a quarter. */
function periodAt(t: number, perYear: number): string {
  const { y, m } = indexToYm(t);
  return perYear === 4 ? `${y}-Q${Math.ceil(m / 3)}` : `${y}-${String(m).padStart(2, '0')}`;
}

export const identity = (obs: Obs[]): Derived[] => obs.map(asDerived);

/** Mean and standard deviation of the values inside [t0, t1]. */
export function moments(pts: { t: number; v: number }[], t0: number, t1: number): { mean: number; sd: number; n: number } {
  const vs = pts.filter((p) => p.t >= t0 && p.t <= t1).map((p) => p.v);
  const n = vs.length;
  if (n < 2) return { mean: vs[0] ?? 0, sd: 0, n };
  const mean = vs.reduce((s, v) => s + v, 0) / n;
  const sd = Math.sqrt(vs.reduce((s, v) => s + (v - mean) ** 2, 0) / (n - 1));
  return { mean, sd, n };
}

/** Find the derived point exactly `months` before `t`, if it exists. */
export const at = <T extends { t: number }>(pts: T[], t: number): T | undefined => pts.find((p) => p.t === t);

/** The pointer to the stored period of the latest figure a derived value reads: the last month of a
    12-month average, the later of the two months in a change on a year earlier. */
export const latestPtr = (d: Derived): string => (d.derive === 'pct_change' ? d.from[0] : d.from[d.from.length - 1]);
export const periodPtr = (d: Derived): string => latestPtr(d).replace(/\/value$/, '/period');

/**
 * A figure rounded to d decimals as a person would round its decimal digits: half away from zero,
 * from the value's own decimal form. A mean computed in binary can land a hair under a half (twelve
 * rates summing to 64.2 give 5.349999…), and rounding that as stored would print 5.3 for 5.35.
 * Twelve significant digits drop the binary dust and keep every digit a source publishes.
 */
export function roundHalfAway(v: number, d: number): number {
  if (!Number.isFinite(v)) return v;
  const clean = Math.abs(Number(v.toPrecision(12)));
  const [m, e = '0'] = clean.toExponential().split('e');
  const up = Math.round(Number(`${m}e${Number(e) + d}`));
  const r = Number(`${up}e${-d}`);
  return v < 0 ? -r : r;
}
