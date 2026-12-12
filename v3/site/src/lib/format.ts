// Number and date formatting. One place, so every page writes figures the same way.

import { roundHalfAway } from './series';

export { roundHalfAway };

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const MONTHS_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** Decimals by size, so 94,747 and 3.9 both read naturally. */
export function decimalsFor(v: number, hint?: number): number {
  if (hint !== undefined) return hint;
  const a = Math.abs(v);
  if (a >= 100) return 0;
  return 1;
}

export function formatNumber(v: number, decimals?: number): string {
  const d = decimalsFor(v, decimals);
  return new Intl.NumberFormat('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d }).format(roundHalfAway(v, d));
}

/** 2025 -> "2025", 2025-10 -> "October 2025", 2025-Q3 -> "July to September 2025". */
export function periodLabel(period: string, short = false): string {
  const names = short ? MONTHS_SHORT : MONTHS;
  const q = period.match(/^(\d{4})-Q([1-4])$/);
  if (q) {
    const start = (Number(q[2]) - 1) * 3;
    return `${names[start]} to ${names[start + 2]} ${q[1]}`;
  }
  const m = period.match(/^(\d{4})-(\d{2})$/);
  if (m) return `${names[Number(m[2]) - 1]} ${m[1]}`;
  // A twelve-month span as some publishers store it: "Jul 2025-Jun 2026".
  const r = spanOf(period);
  if (r) return `${names[r.m0]} ${r.y0} to ${names[r.m1]} ${r.y1}`;
  return period;
}

const SHORT3 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function spanOf(period: string): { m0: number; y0: string; m1: number; y1: string } | undefined {
  const r = period.match(/^([A-Z][a-z]{2}) (\d{4})-([A-Z][a-z]{2}) (\d{4})$/);
  if (!r || !SHORT3.includes(r[1]) || !SHORT3.includes(r[3])) return undefined;
  return { m0: SHORT3.indexOf(r[1]), y0: r[2], m1: SHORT3.indexOf(r[3]), y1: r[4] };
}

/** The month a period ends in: 2025-Q3 -> "September 2025", 2025-10 -> "October 2025". */
export function periodEndLabel(period: string): string {
  const q = period.match(/^(\d{4})-Q([1-4])$/);
  if (q) return `${MONTHS[Number(q[2]) * 3 - 1]} ${q[1]}`;
  const r = spanOf(period);
  return r ? `${MONTHS[r.m1]} ${r.y1}` : periodLabel(period);
}

export function monthLabel(t: number, short = false): string {
  const y = 2000 + Math.floor(t / 12);
  const m = ((t % 12) + 12) % 12;
  return `${(short ? MONTHS_SHORT : MONTHS)[m]} ${y}`;
}

export const lowerFirst = (s: string): string => (/^[A-Z][a-z]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);

/**
 * How many decimal places a figure needs so that rounding does not move it across the mark it is
 * shown beside, or up to one: 0.7987 beside 0.8 is shown as 0.799, never 0.80, and 0.9984 as
 * 0.998, never 1.00. Two places otherwise.
 */
export function placesBeside(v: number, mark?: number): number {
  for (let places = 2; places < 6; places++) {
    const shown = roundHalfAway(v, places);
    const crosses = mark !== undefined && v < mark !== shown < mark;
    const reachesOne = Math.abs(v) < 1 && Math.abs(shown) >= 1;
    if (!crosses && !reachesOne) return places;
  }
  return 6;
}

