// Plain sentences built from stored numbers by template (BRIEF.md rule 1).
// A sentence is a list of parts: plain words, a number with the pointers it
// came from, or a stored string (a period) with its pointer.
import { site } from '../config/site';
import type { AttentionVM, Fact, GapVM, OfficialComponent, OfficialVM, Text } from './data';
import { periodEndLabel, periodLabel, roundHalfAway } from './format';
import type { Derived } from './series';
import { answerFor, breakAcross, decimalsOf } from './compare';
import { countUnit } from './words';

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
export interface TextPart {
  text: string;
  from: string[];
}
export type Part = string | NumPart | TextPart;

const num = (f: Fact, extra: Partial<NumPart> = {}): NumPart => ({ v: f.v, from: [f.ptr], derive: 'identity', ...extra });
/** A stored period (2025, 2025-Q3, 2025-10) written out, still pointing at the stored string. */
export const period = (t: Text): TextPart => ({ text: periodLabel(t.text), from: [t.ptr] });

export { decimalsOf };

const direction = (now: number, before: number): 'up' | 'down' | 'same' => {
  if (before === 0) return now === 0 ? 'same' : 'up';
  const rel = (now - before) / Math.abs(before);
  if (Math.abs(rel) < site.steadyBand) return 'same';
  return rel > 0 ? 'up' : 'down';
};

/** True when the stored unit is a bare "number ..." and the short unit says what is counted. */
export const countedUnit = (o: OfficialVM): boolean => /^number\b/.test(o.unit) && /^[a-z ]+$/i.test(o.unitShort);

export interface Reading {
  /** The figure the sentence opens with, set large. */
  figure: Part[];
  /** The rest of the sentence. */
  rest: Part[];
}

/**
 * The official reading for one component. It always uses the same measure as the line
 * on the chart beside it, so the two cannot seem to disagree (Cayden, 2026-12-07):
 * - monthly and quarterly figures: the average of the 12 months ending at the latest
 *   period, against the average of the 12 months before;
 * - annual figures: the latest year against the year before;
 * - price indices: the change on a year earlier, now and a year ago.
 */
export function officialReading(o: OfficialVM, k: OfficialComponent, opts: { phrase?: Part[]; brief?: boolean } = {}): Reading | undefined {
  if (!k.latest) return undefined;
  const when = period(k.latest.period);
  // One rule with the answer (lib/compare.ts): no direction across a change of definition or
  // method, none inside the range of chance, and a publisher's flagged break said beside it.
  const brk = breakAcross(o, k);
  const cut = brk?.cut ? brk : undefined;
  const neutral = Boolean(answerFor(o, k)?.within);
  // What changed at a cut, in words: a definition, the way it is counted, or the area it covers.
  const changed = (b: { kind: string }) => (b.kind === 'definition' ? 'its definition' : b.kind === 'geography' ? 'the area it covers' : 'the way it is counted');
  const cutWords: Part[] = cut ? [' It is not set against the year before, because ', changed(cut), ' changed in ', period(cut.startT), '.'] : [];
  // A break that is not a cut: a publisher's flag, a survey reweighting, or the tail of a change
  // marked over a range of months. Both figures are given and no rise or fall is called.
  const flagWhen: Part[] = !brk ? [] : brk.endText && brk.endT !== brk.t ? [' from ', period(brk.startT), ' to ', period(brk.endText)] : [' in ', period(brk.startT)];
  const flagWords: Part[] =
    brk && !cut
      ? brk.kind === 'series'
        ? [' The publisher marks a break in this series', ...flagWhen, ', so no rise or fall is called across it.']
        : [' The source records a change in how this is measured', ...flagWhen, ', inside the months compared, so no rise or fall is called across it.']
      : [];
  if (o.displayKind === 'yoy' && cut) {
    return { figure: [], rest: ['The change on a year earlier is not given for ', when, ': ', changed(cut), ' changed in ', period(cut.startT), '.'] };
  }
  if (o.displayKind === 'yoy') {
    if (!k.rate) {
      // The stored rate is missing when the same month a year before has no figure.
      // Fall back to the latest month that can be compared, worked out from the two stored values.
      const d = k.display[k.display.length - 1];
      if (!d) return { figure: [], rest: ['The change on a year earlier cannot be worked out for ', when, '.'] };
      const dNum = (x: typeof d): NumPart => ({ v: x.v, from: x.from, derive: x.derive, abs: true, decimals: 1, suffix: '%' });
      const dWhen: TextPart = { text: periodLabel(d.period), from: [d.from[0].replace(/\/value$/, '/period')] };
      const before = k.display.find((x) => x.t === d.t - 12);
      const rest: Part[] = [' in the year to ', dWhen];
      if (before) rest.push(`, after ${before.v >= 0 ? 'a rise' : 'a fall'} of `, dNum(before), ' the year before');
      rest.push('.');
      if (!opts.brief) rest.push(' ', when, ' cannot be compared: the same month a year before has no figure.');
      return { figure: [`${d.v >= 0 ? 'Up' : 'Down'} `, dNum(d)], rest };
    }
    const figure: Part[] = [`${k.rate.v >= 0 ? 'Up' : 'Down'} `, num(k.rate, { abs: true, decimals: 1, suffix: '%' })];
    const rest: Part[] = [' in the year to ', when];
    if (k.rateYearAgo) rest.push(`, after ${k.rateYearAgo.v >= 0 ? 'a rise' : 'a fall'} of `, num(k.rateYearAgo, { abs: true, decimals: 1, suffix: '%' }), ' the year before');
    rest.push('.', ...flagWords);
    return { figure, rest };
  }
  const pct = o.unitShort === '%';
  const dec = decimalsOf(o, k);
  const suffix = pct ? '%' : '';
  // "%" joins the number; any other unit follows it. A percent of something keeps the something.
  const short = !pct && (o.unitShort === 'index' || o.unitShort === 'points');
  // A unit stored as "number a year" names nothing; its short form does ("deaths"), so it reads "deaths a year".
  const counted = !pct && !short && countedUnit(o);
  const unitWords = pct ? o.unit.replace(/^percent\s*/, '') : short ? o.unitShort : o.unit;
  // A stored unit can carry digits ("aged 16 to 64"), so the words keep their pointer.
  // A count of 1 takes the singular unit ("1 death a year").
  const unitPart = (v: number): Part[] =>
    counted
      ? [{ text: countUnit(o.unitShort, v, dec), from: [o.unitShortT.ptr] }, o.unit.replace(/^number/, '')]
      : [{ text: unitWords, from: [(short ? o.unitShortT : o.unitT).ptr] }];
  // A twelve-month average made with a month the publisher left out says so (lib/series.ts).
  const WORDS = ['', 'one', 'two'];
  const unpublished = (x: { missing?: number }): string =>
    x.missing ? ` (${WORDS[x.missing] ?? 'some'} of its ${o.frequency === 'Q' ? 'quarters' : 'months'} ${x.missing === 1 ? 'has' : 'have'} no figure)` : '';
  if (o.smoothed) {
    const d = k.trend[k.trend.length - 1];
    if (!d) return { figure: [], rest: ['Too few recent figures for a 12-month average.'] };
    const avg = (x: typeof d): NumPart => ({ v: x.v, from: x.from, derive: x.derive, decimals: dec, suffix });
    const dWhen: TextPart = { text: periodEndLabel(d.period), from: [d.from[d.from.length - 1].replace(/\/value$/, '/period')] };
    const rest: Part[] = [];
    if (opts.phrase) rest.push(...opts.phrase, ' on average over the year to ', dWhen);
    else {
    if (k.nameT) rest.push(' ', { text: k.nameT.text, from: [k.nameT.ptr] });
    if (unitWords) rest.push(k.nameT ? ', ' : ' ', ...unitPart(d.v));
    // "The monthly average" reads correctly for a count in a month, a number of people and a rate alike.
    // A bare rate reads "6.9% on average over the year to ...". With a unit after the figure it reads "..., the monthly average over the year to ...".
    rest.push(rest.length ? `, the ${o.frequency === 'Q' ? 'quarterly' : 'monthly'} average over the year to ` : ' on average over the year to ', dWhen);
    }
    rest.push(unpublished(d));
    const before = cut ? undefined : k.trend.find((x) => x.t === d.t - 12);
    if (before) {
      if (roundHalfAway(d.v, dec) === roundHalfAway(before.v, dec) && !neutral) rest.push(', the same as the year before', unpublished(before));
      else {
        // Read off the figures as the page rounds them, as the question page's answer is (number audit F10).
        const slight = direction(roundHalfAway(d.v, dec), roundHalfAway(before.v, dec)) === 'same' ? ' slightly' : '';
        // Where no rise or fall is called, the two figures stand side by side with no direction word.
        if (neutral) rest.push(', against ', avg(before), ' the year before', unpublished(before));
        else rest.push(`, ${d.v > before.v ? 'up' : 'down'}${slight} from `, avg(before), ' the year before', unpublished(before));
      }
    }
    rest.push('.', ...cutWords, ...flagWords);
    return { figure: [avg(d)], rest };
  }
  const figure: Part[] = [num(k.latest, { decimals: dec, suffix })];
  // A component's name is a stored string and can carry digits (NO2, PM10), so it keeps its pointer.
  const rest: Part[] = [];
  if (opts.phrase) rest.push(...opts.phrase);
  else {
    if (k.nameT) rest.push(' ', { text: k.nameT.text, from: [k.nameT.ptr] });
    if (unitWords) rest.push(k.nameT ? ', ' : ' ', ...unitPart(k.latest.v));
  }
  // A value that already covers twelve months reads as the twelve months to its last month.
  if (o.windowed) rest.push(' over the twelve months to ', { text: periodEndLabel(k.latest.period.text), from: [k.latest.period.ptr] });
  else rest.push(' in ', when);
  const earlier = o.windowed ? ' the twelve months before' : ' a year earlier';
  if (k.yearAgo && !cut) {
    if (roundHalfAway(k.latest.v, dec) === roundHalfAway(k.yearAgo.v, dec) && !neutral) rest.push(`, the same as${earlier}`);
    else {
      // Read off the figures as the page rounds them, as the question page's answer is (number audit F10).
      const slight = direction(roundHalfAway(k.latest.v, dec), roundHalfAway(k.yearAgo.v, dec)) === 'same' ? ' slightly' : '';
      if (neutral) rest.push(', against ', num(k.yearAgo, { decimals: dec, suffix }), earlier);
      else rest.push(`, ${k.latest.v > k.yearAgo.v ? 'up' : 'down'}${slight} from `, num(k.yearAgo, { decimals: dec, suffix }), earlier);
    }
  }
  rest.push('.', ...cutWords, ...flagWords);
  return { figure, rest };
}

/** One attention voice: its share over the latest 12 months against the 12 months before. */
export function attentionSentence(a: AttentionVM): Part[] {
  if (!a.drawn && a.wideArea) return ['Not shown. The search figures available here cover ', { text: a.wideArea.text, from: [a.wideArea.ptr] }, ', which is wider than the city.'];
  if (!a.drawn) return [a.reason ?? 'Not shown.'];
  if (!a.latest12) return ['No recent figure.'];
  const of = a.kind === 'news' ? 'of local stories' : 'of tracked searches';
  const parts: Part[] = [num(a.latest12, { scale: 100, decimals: 1, suffix: '%' }), ` ${of} in the year to `, period(a.latest12.month)];
  if (a.prior12) {
    const dir = direction(a.latest12.v, a.prior12.v);
    if (dir === 'same') parts.push(', about the same as the year before');
    else parts.push(`, ${dir} from `, num(a.prior12, { scale: 100, decimals: 1, suffix: '%' }));
  }
  parts.push('.');
  return parts;
}

/**
 * An attention voice as a stave's or a page's own reading, where it is the only voice there (a
 * city shown for its news alone). The same measure as the line beside it: the share over the
 * latest 12 months, against the 12 months before.
 */
export function attentionReading(a: AttentionVM, about: string): Reading | undefined {
  if (!a.drawn || !a.latest12) return undefined;
  const pct = (f: Fact): NumPart => num(f, { scale: 100, decimals: 1, suffix: '%' });
  const rest: Part[] = [` of ${a.kind === 'news' ? 'local stories' : 'tracked searches'} were about ${about} in the year to `, period(a.latest12.month)];
  if (a.prior12) {
    const dir = direction(a.latest12.v, a.prior12.v);
    if (dir === 'same') rest.push(', about the same as the year before');
    else rest.push(`, ${dir} from `, pct(a.prior12), ' the year before');
  }
  rest.push('.');
  return { figure: [pct(a.latest12)], rest };
}

/** A gap in its parts, for a page that sets them in columns: when it ran, what the official figure did, which voice, and which way it went. */
export function gapParts(g: GapVM): { when: Part[]; official: 'getting worse' | 'getting better'; who: 'news coverage' | 'search interest'; attention: 'rising' | 'falling' } {
  return {
    when: [period(g.startText), ' to ', period(g.endText)],
    official: g.officialDirection === 'worsening' ? 'getting worse' : 'getting better',
    who: g.voice === 'news' ? 'news coverage' : 'search interest',
    attention: g.attentionDirection === 'rising' ? 'rising' : 'falling',
  };
}

/** A gap in words. It says what moved and never why. */
export function gapSentence(g: GapVM): Part[] {
  const { when, official, who, attention } = gapParts(g);
  return [...when, `: the official figure was ${official} while ${who} was ${attention}.`];
}
