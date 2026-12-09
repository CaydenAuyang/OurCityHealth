// Whether two official figures can be compared, and which way the later one went. One rule for
// every place a figure is set against the one a year earlier: the question page's answer, the
// sentence under it, the open stave on the city page and the issue page (DECISIONS.md, Thread 8).
//
// - A break the data file marks as a change of definition or method between the two figures
//   means they do not count the same thing: they are not compared and no direction is given.
// - A break the publisher flags in the series (Eurostat's flags) is said beside the comparison.
// - A change too small to tell from chance in a count, or from the usual yearly swing of a rare
//   rate, is given with both figures and no direction (`chanceRange`).
import { site } from '../config/site';
import type { BreakVM, OfficialComponent, OfficialVM } from './data';
import { COUNT_UNIT } from '../config/units';
import { roundHalfAway } from './format';

export type Way = 'up' | 'down' | 'same';
export interface Answer {
  way: Way;
  slight: boolean;
  /** Inside the range chance alone gives (`chanceRange`): not called a rise or a fall. */
  /** Why no rise or fall is called: chance in a count, a rare rate's usual swing, or a break the publisher flags between the two figures. */
  within?: 'chance' | 'swing' | 'flag';
  /** A break the publisher flags between the two figures: compared, and said so. */
  marked?: BreakVM;
}

/** Whole numbers for counts, one decimal for rates and small measures. */
export function decimalsOf(o: OfficialVM, k: OfficialComponent): number {
  if (o.displayKind === 'yoy' || o.unitShort === '%') return 1;
  if (k.raw.every((p) => Number.isInteger(p.v))) return 0;
  // A rate below one (0.16 road deaths per 10,000 people) needs two places, or a real change reads as none.
  const size = Math.abs(k.raw[k.raw.length - 1]?.v ?? 0);
  return size >= 100 ? 0 : size < 1 ? 2 : 1;
}

/** Breaks that mean the figures before and after do not count the same thing. */
export const CUTS = new Set(['definition', 'method', 'geography']);
/**
 * Marks that record something that happened, not a change in the measure (people working from
 * home, a new emission zone). Every other kind counts as a break, including one never seen
 * before: a kind nobody listed is safer read as a break than ignored.
 */
const EVENTS = new Set(['behavior', 'event']);
const measured = (b: BreakVM): boolean => !EVENTS.has(b.kind);

/** A break between the two figures compared, and whether it is a cut: a change of definition, method or area at a point inside the months read. */
export type Across = BreakVM & { cut: boolean };

/**
 * The breaks a span of months crosses. A break at a point is crossed when it falls after the
 * first month read and by the last. A break over a range of months (a recording system changing
 * over a year) is crossed when any month read lies inside it. It is a cut only where its kind is
 * one and its first month falls inside the span; a span that reads only the tail of a range is
 * said, with no direction, like a publisher's flag.
 */
export function breaksIn(o: OfficialVM, lo: number, hi: number): Across[] {
  return o.breaks
    .filter((b) => measured(b) && (b.endT === undefined ? b.t > lo && b.t <= hi : b.t <= hi && b.endT >= lo))
    .map((b) => ({ ...b, cut: CUTS.has(b.kind) && b.t > lo && b.t <= hi }));
}

/**
 * The months the comparison reads, earliest and latest. A yearly figure reads its own year and
 * the one before; a 12-month average reads the 24 months behind its latest point; a change on a
 * year earlier reads its month and the same month a year before.
 */
function span(o: OfficialVM, k: OfficialComponent): { lo: number; hi: number } | undefined {
  if (o.displayKind === 'yoy') {
    const d = k.display[k.display.length - 1];
    return d && { lo: d.t - 12, hi: d.t };
  }
  if (o.smoothed) {
    const d = k.trend[k.trend.length - 1];
    return d && { lo: d.t - 23, hi: d.t };
  }
  if (o.windowed) {
    // Each value already covers the twelve months up to it, so the two compared cover 24.
    const d = k.display[k.display.length - 1];
    return d && { lo: d.t - 23, hi: d.t };
  }
  const last = k.display[k.display.length - 1];
  const before = last && k.display.find((p) => p.t === last.t - 12);
  return last && before && { lo: before.t, hi: last.t };
}

/** The break between the two figures compared, if the data file marks one there. A cut first. */
export function breakAcross(o: OfficialVM, k: OfficialComponent): Across | undefined {
  const s = span(o, k);
  if (!s) return undefined;
  const inside = breaksIn(o, s.lo, s.hi);
  return inside.find((b) => b.cut) ?? inside[0];
}

const compare = (now: number, before: number, range?: { v: number; rule: 'chance' | 'swing' }): Answer => {
  if (now === before) return { way: 'same', slight: false };
  const rel = before === 0 ? 1 : (now - before) / Math.abs(before);
  const within = range && Math.abs(now - before) <= range.v ? range.rule : undefined;
  return { way: now > before ? 'up' : 'down', slight: Math.abs(rel) < site.steadyBand, within };
};

/** A rate of rare events per head of population (road deaths per 10,000 people). */
const RARE_RATE = /\b(killed|deaths?|murders?)\b.*\bper\b/;

/**
 * For a rate of rare events, whose counts are not published: the median size of the series' own
 * year-on-year changes over all its stored history, leaving out changes across a break. A change no
 * larger than that is not called. Too short a history (under three changes) calls nothing.
 */
function usualSwing(o: OfficialVM, k: OfficialComponent): number | undefined {
  const line: { t: number; v: number }[] = o.smoothed ? k.trend : k.display;
  const byT = new Map(line.map((p) => [p.t, p.v]));
  const breaks = o.breaks.map((b) => b.t);
  const changes = line.flatMap((p) => {
    const b = byT.get(p.t - 12);
    if (b === undefined || breaks.some((x) => x > p.t - 12 && x <= p.t)) return [];
    return [Math.abs(p.v - b)];
  });
  if (changes.length < 3) return undefined;
  changes.sort((a, b) => a - b);
  const m = changes.length >> 1;
  return changes.length % 2 ? changes[m] : (changes[m - 1] + changes[m]) / 2;
}

/**
 * Chance in a count. A count of events (deaths, crimes, accidents) moves by chance alone, by about
 * the square root of the count. A change between two yearly counts is called only when it is larger
 * than twice the square root of the two counts added together, the usual test for a difference
 * between two counts. A rate of rare events whose counts are not published (road deaths per 10,000
 * people) is called only when its change is larger than the series' usual year-on-year change.
 * Other rates, prices and averages keep the plain comparison.
 */
export function chanceRange(o: OfficialVM, k: OfficialComponent, now: number, before: number): { v: number; rule: 'chance' | 'swing' } | undefined {
  if (RARE_RATE.test(o.unit)) return { v: usualSwing(o, k) ?? Infinity, rule: 'swing' };
  if (!COUNT_UNIT.test(o.unit) || !k.raw.every((p) => Number.isInteger(p.v))) return undefined;
  // A 12-month average of a monthly count is a yearly total divided by 12.
  const perYear = o.smoothed || o.windowed ? (o.frequency === 'Q' ? 4 : 12) : 1;
  return { v: (2 * Math.sqrt(Math.max(0, now * perYear) + Math.max(0, before * perYear))) / perYear, rule: 'chance' };
}

/**
 * Which way the figure went, read from the same two figures the sentence gives, rounded as shown.
 * Undefined where there is nothing to compare, or where a marked change of definition or method
 * lies between the two figures.
 */
export function answerFor(o: OfficialVM, k: OfficialComponent): Answer | undefined {
  const brk = breakAcross(o, k);
  if (brk?.cut) return undefined;
  // Across a break the publisher flags, both figures are given and no rise or fall is called: the
  // site is exactly as careful as its source, which says the two may not measure the same thing.
  const marked = brk ? { marked: brk, within: 'flag' as const } : {};
  const decimals = decimalsOf(o, k);
  const r = (v: number) => roundHalfAway(v, decimals);
  if (o.displayKind === 'yoy') {
    const v = k.rate?.v ?? k.display[k.display.length - 1]?.v;
    if (v === undefined) return undefined;
    const shown = r(v);
    return shown === 0 ? { way: 'same', slight: false, ...marked } : { way: shown > 0 ? 'up' : 'down', slight: false, ...marked };
  }
  const floor = (a: number, b: number) => chanceRange(o, k, a, b);
  if (o.smoothed) {
    const d = k.trend[k.trend.length - 1];
    const before = d && k.trend.find((x) => x.t === d.t - 12);
    return d && before ? { ...compare(r(d.v), r(before.v), floor(d.v, before.v)), ...marked } : undefined;
  }
  if (!k.latest || !k.yearAgo) return undefined;
  return { ...compare(r(k.latest.v), r(k.yearAgo.v), floor(k.latest.v, k.yearAgo.v)), ...marked };
}

/**
 * Where a chart marks the breaks the data file records in a series, as a share of the chart's
 * width: between the last figure before the break and the first after it, so the rule stands
 * between the two figures it separates. A change in people's behaviour (working from home) is not
 * a break in the measure and is left to the notes.
 */
/** Where a rule for month t stands: between the last figure before t and the first from t on. */
function ruleAt(o: OfficialVM): (t: number) => number {
  const ts = [...new Set(o.components.flatMap((k) => k.raw.map((p) => p.t)))].sort((a, b) => a - b);
  return (t: number) => {
    const before = ts.filter((x) => x < t).pop();
    const after = ts.find((x) => x >= t);
    return before !== undefined && after !== undefined ? (before + after) / 2 : t - 0.5;
  };
}

/**
 * The stretch between a range's two rules, as a share of the chart's width, so a light tint shows
 * which pair of rules bounds one change (rescore 5: London's four rules read as four breaks).
 */
export function breakSpans(o: OfficialVM | undefined, t0: number, t1: number): { x: number; w: number }[] {
  if (!o) return [];
  const at = ruleAt(o);
  const pct = (t: number) => Math.min(100, Math.max(0, ((t - t0) / (t1 - t0)) * 100));
  return o.breaks
    .filter((b) => measured(b) && b.endT !== undefined && b.endT > b.t && b.t < t1 && b.endT + 1 > t0)
    .map((b) => {
      const x = pct(at(b.t));
      return { x, w: pct(at((b.endT as number) + 1)) - x };
    })
    .filter((s) => s.w > 0);
}

/** The months where a change of definition, method or area starts, where the line and its means stop. */
export const cutMonths = (o: OfficialVM): number[] => o.breaks.filter((b) => CUTS.has(b.kind)).map((b) => b.t);

export function breakMarks(o: OfficialVM | undefined, t0: number, t1: number): { x: number; cut: boolean }[] {
  if (!o) return [];
  const at = ruleAt(o);
  // A change marked over a range of months gets a rule where it starts and another where it ends
  // (rescore 4), so the reader sees the whole stretch the source names, not only its first month.
  return o.breaks
    .filter(measured)
    .flatMap((b) => [b.t, ...(b.endT !== undefined && b.endT > b.t ? [b.endT + 1] : [])].map((t) => ({ t, cut: CUTS.has(b.kind) })))
    .filter((m) => m.t > t0 && m.t < t1)
    .map((m) => ({ x: ((at(m.t) - t0) / (t1 - t0)) * 100, cut: m.cut }));
}
