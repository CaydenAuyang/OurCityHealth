// Plain sentences built from stored numbers by template (BRIEF.md rule 1).
// A sentence is a list of parts: text, or a number with the pointers it came from.
import { site } from '../config/site';
import type { AttentionVM, OfficialComponent, OfficialVM } from './data';
import { monthLabel, periodLabel } from './format';
import { at, type Derived } from './series';

export interface NumPart {
  v: number;
  from: string[];
  derive: Derived['derive'];
  /** Shown value = v x scale. */
  scale?: number;
  /** Show the size without its sign; the words carry the direction. */
  abs?: boolean;
  decimals?: number;
  suffix?: string;
}
export type Part = string | NumPart;

const num = (d: Derived, extra: Partial<NumPart> = {}): NumPart => ({ v: d.v, from: d.from, derive: d.derive, ...extra });

/** "%" joins the number; any other unit follows after a space. */
export function unitParts(unit: string): { suffix: string; after: string } {
  if (/^percent\b/.test(unit)) return { suffix: '%', after: unit.replace(/^percent\s*/, '') };
  if (/^index\b/.test(unit)) return { suffix: '', after: '' };
  return { suffix: '', after: unit };
}

/** Whole numbers for counts, one decimal for rates and small measures. */
export function decimalsOf(o: OfficialVM, k: OfficialComponent): number {
  if (o.displayKind === 'yoy' || /^percent\b/.test(o.unit)) return 1;
  if (k.raw.every((p) => Number.isInteger(p.v))) return 0;
  return Math.abs(k.raw[k.raw.length - 1]?.v ?? 0) >= 100 ? 0 : 1;
}

const direction = (now: number, before: number): 'up' | 'down' | 'same' => {
  if (before === 0) return now === 0 ? 'same' : 'up';
  const rel = (now - before) / Math.abs(before);
  if (Math.abs(rel) < site.steadyBand) return 'same';
  return rel > 0 ? 'up' : 'down';
};

export interface Reading {
  /** The figure the sentence opens with, set large. */
  figure: Part[];
  /** The rest of the sentence. */
  rest: Part[];
}

/** The official reading for one component: the latest value and the same period a year earlier. */
export function officialReading(o: OfficialVM, k: OfficialComponent): Reading | undefined {
  const latest = k.display[k.display.length - 1];
  if (!latest) return undefined;
  const prev = at(k.display, latest.t - 12);
  const when = periodLabel(latest.period);
  const name = k.name ? `${k.name.toUpperCase()} ` : '';
  if (o.displayKind === 'yoy') {
    const figure: Part[] = [`${latest.v >= 0 ? 'Up' : 'Down'} `, num(latest, { abs: true, decimals: 1, suffix: '%' })];
    const rest: Part[] = [` in the year to ${when}`];
    if (prev) rest.push(`, after ${prev.v >= 0 ? 'a rise' : 'a fall'} of `, num(prev, { abs: true, decimals: 1, suffix: '%' }), ' the year before');
    rest.push('.');
    return { figure, rest };
  }
  const u = unitParts(o.unit);
  const dec = decimalsOf(o, k);
  const figure: Part[] = [num(latest, { decimals: dec, suffix: u.suffix })];
  const rest: Part[] = [u.after ? ` ${name}${u.after}` : name ? ` ${name.trim()}` : '', ` in ${when}`];
  if (prev) {
    if (latest.v.toFixed(dec) === prev.v.toFixed(dec)) rest.push(', the same as a year earlier');
    else {
      const slight = direction(latest.v, prev.v) === 'same' ? ' slightly' : '';
      rest.push(`, ${latest.v > prev.v ? 'up' : 'down'}${slight} from `, num(prev, { decimals: dec, suffix: u.suffix }), ' a year earlier');
    }
  }
  rest.push('.');
  return { figure, rest };
}

/** One attention voice: its share over the past 12 months against the 12 months before. */
export function attentionSentence(a: AttentionVM): Part[] {
  if (!a.published) return [a.reason ?? 'Not shown.'];
  const latest = a.trend[a.trend.length - 1];
  if (!latest) return ['No recent figure.'];
  const prev = at(a.trend, latest.t - 12);
  const of = a.kind === 'news' ? 'of local stories' : 'of tracked searches';
  const parts: Part[] = [num(latest, { scale: 100, decimals: 1, suffix: '%' }), ` ${of} in the year to ${monthLabel(latest.t)}`];
  if (prev) {
    const dir = direction(latest.v, prev.v);
    if (dir === 'same') parts.push(', about the same as the year before');
    else parts.push(`, ${dir} from `, num(prev, { scale: 100, decimals: 1, suffix: '%' }));
  }
  parts.push('.');
  return parts;
}
