// Number and date formatting. One place, so every page writes figures the same way.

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
  return new Intl.NumberFormat('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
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
  return period;
}

/** The month a period ends in: 2025-Q3 -> "September 2025", 2025-10 -> "October 2025". */
export function periodEndLabel(period: string): string {
  const q = period.match(/^(\d{4})-Q([1-4])$/);
  return q ? `${MONTHS[Number(q[2]) * 3 - 1]} ${q[1]}` : periodLabel(period);
}

export function monthLabel(t: number, short = false): string {
  const y = 2000 + Math.floor(t / 12);
  const m = ((t % 12) + 12) % 12;
  return `${(short ? MONTHS_SHORT : MONTHS)[m]} ${y}`;
}

export const lowerFirst = (s: string): string => (/^[A-Z][a-z]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);
