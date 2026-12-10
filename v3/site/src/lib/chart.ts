// Scales and paths for the issue chart: real units on a real axis.
export const BOX = 1000;

/** Three to five round tick values that cover [lo, hi]. */
export function niceTicks(lo: number, hi: number, target = 4): number[] {
  if (lo === hi) return [lo];
  const raw = (hi - lo) / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => (hi - lo) / s <= target + 0.5) ?? 10 * mag;
  const out: number[] = [];
  for (let v = Math.floor(lo / step) * step; v <= hi + step * 0.999; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

/** Decimal places that keep neighbouring tick labels apart: none for whole steps, up to three for small ones. */
export function tickDecimals(ticks: number[]): number {
  if (ticks.length < 2) return Number.isInteger(ticks[0] ?? 0) ? 0 : 1;
  const step = Math.abs(ticks[1] - ticks[0]);
  for (let d = 0; d < 3; d++) if (Number.isInteger(Number((step * 10 ** d).toPrecision(10)))) return d;
  return 3;
}

export interface Scale {
  ticks: number[];
  lo: number;
  hi: number;
  /** Value to y in a box `height` tall. */
  y: (v: number, height: number) => number;
}

/** A linear scale. Counts start at zero; rates and indices fit the data. */
export function scaleFor(values: number[], fromZero: boolean): Scale {
  let lo = Math.min(...values);
  let hi = Math.max(...values);
  if (fromZero && lo > 0) lo = 0;
  const ticks = niceTicks(lo, hi);
  lo = Math.min(lo, ticks[0]);
  hi = Math.max(hi, ticks[ticks.length - 1]);
  return { ticks, lo, hi, y: (v, h) => h - ((v - lo) / (hi - lo)) * h };
}

/** An SVG path through the points, broken where periods are missing. */
export function linePath(pts: { t: number; v: number; cut?: boolean }[], t0: number, t1: number, scale: Scale, height: number, maxStep: number): string {
  let d = '';
  let prev: number | undefined;
  for (const p of pts) {
    if (p.t < t0 || p.t > t1) continue;
    const x = ((p.t - t0) / (t1 - t0)) * BOX;
    d += `${prev === undefined || p.t - prev > maxStep || p.cut ? 'M' : 'L'}${x.toFixed(1)} ${scale.y(p.v, height).toFixed(1)}`;
    prev = p.t;
  }
  return d;
}
