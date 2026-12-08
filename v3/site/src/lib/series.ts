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
  const need = Math.ceil((perYear * 5) / 6);
  const out: Derived[] = [];
  let lo = 0;
  for (let i = 0; i < obs.length; i++) {
    while (obs[lo].t <= obs[i].t - 12) lo++;
    const win = obs.slice(lo, i + 1);
    if (win.length < need) continue;
    const v = win.reduce((s, o) => s + o.v, 0) / win.length;
    out.push({ t: obs[i].t, v, from: win.map((o) => o.ptr), derive: 'mean', period: obs[i].period });
  }
  return out;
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
