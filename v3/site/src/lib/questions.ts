// Question pages: one per city and issue whose official figure can answer "is it going up?"
// The answer is worked out from the same comparison the reading under it makes, so the word
// in large type and the sentence can never disagree (DESIGN.md section 6, rule 3).
import { fallbackQuestion, phrases, questions } from '../config/questions';
import { site } from '../config/site';
import type { CityVM, IssueVM, OfficialComponent, OfficialVM } from './data';
import { listedCities } from './data';
import { COUNT_UNIT } from './rankings';
import { decimalsOf, officialReading, type Part, type Reading } from './sentence';
import { monthIndex, type Derived } from './series';

export type Way = 'up' | 'down' | 'same';
export interface Answer {
  way: Way;
  slight: boolean;
  /**
   * A count whose change is inside the range chance alone gives a count (`chanceRange`), so it is
   * not called a rise or a fall (DECISIONS.md, Thread 8).
   */
  within?: 'chance' | 'swing';
}

export interface QuestionVM {
  city: CityVM;
  issue: IssueVM;
  official: OfficialVM;
  /** The question as asked, with the city's name in it. */
  text: string;
  /** Path part after the city: "is-unemployment-going-up". */
  slug: string;
  /** One answer for the whole measure, or undefined where its parts went different ways. */
  answer?: Answer;
  /** One per component with a reading (two for a measure like NO2 and PM10). */
  parts: { k: OfficialComponent; reading: Reading; answer?: Answer; fiveYears?: { now: Derived; then: Derived } }[];
}

/** The hand-written words that follow the figure (config/questions.ts `phrases`), with the stored unit where they name it. */
function phraseFor(o: OfficialVM, k: OfficialComponent): Part[] | undefined {
  const p = phrases[o.title];
  const words = typeof p === 'string' ? p : p && k.name ? p[k.name] : undefined;
  if (!words) return undefined;
  const [before, after] = words.split('{unit}');
  const out: Part[] = [' ', before];
  if (after !== undefined) out.push({ text: o.unitShort, from: [o.unitShortT.ptr] }, after);
  // "%" joins the figure, so the words after it need no extra space: " of the workforce".
  return out.filter((x) => x !== '');
}

const slugify = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

export const questionFor = (o: OfficialVM, city: string): string =>
  (questions[o.title] ?? fallbackQuestion).replace('{city}', city).replace('{title}', o.title);

/** The question without the city, as a path. */
export const questionSlug = (o: OfficialVM): string => slugify((questions[o.title] ?? fallbackQuestion).replace(/\s+in \{city\}/, '').replace(/\s*\{city\}:?\s*/, ' ').replace('{title}', o.title));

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
  const breaks = o.breaks.map((b) => monthIndex(b.start));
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
 * between two counts. Sevilla's 6 to 8 road deaths is a change of 2 against a chance range of 7.5,
 * so it is not called. A rate of rare events whose counts are not published (road deaths per 10,000
 * people) is called only when its change is larger than the series' usual year-on-year change.
 * Other rates, prices and averages keep the plain comparison.
 */
export function chanceRange(o: OfficialVM, k: OfficialComponent, now: number, before: number): { v: number; rule: 'chance' | 'swing' } | undefined {
  if (RARE_RATE.test(o.unit)) return { v: usualSwing(o, k) ?? Infinity, rule: 'swing' };
  if (!COUNT_UNIT.test(o.unit) || !k.raw.every((p) => Number.isInteger(p.v))) return undefined;
  // A 12-month average of a monthly count is a yearly total divided by 12.
  const perYear = o.smoothed ? (o.frequency === 'Q' ? 4 : 12) : 1;
  return { v: (2 * Math.sqrt(Math.max(0, now * perYear) + Math.max(0, before * perYear))) / perYear, rule: 'chance' };
}

/** Why a change was not called, in words, for the page. */
export const withinWords = (a: Answer): string | undefined =>
  a.within === 'chance'
    ? 'In a count this small, a change of this size is within what chance alone gives from year to year, so it is not called a rise or a fall.'
    : a.within === 'swing'
      ? 'This change is no larger than this figure’s usual change from one year to the next, so it is not called a rise or a fall.'
      : undefined;

export function answerFor(o: OfficialVM, k: OfficialComponent, decimals: number): Answer | undefined {
  const r = (v: number) => Number(v.toFixed(decimals));
  if (o.displayKind === 'yoy') {
    const v = k.rate?.v ?? k.display[k.display.length - 1]?.v;
    if (v === undefined) return undefined;
    const shown = r(v);
    return shown === 0 ? { way: 'same', slight: false } : { way: shown > 0 ? 'up' : 'down', slight: false };
  }
  const floor = (a: number, b: number) => chanceRange(o, k, a, b);
  if (o.smoothed) {
    const d = k.trend[k.trend.length - 1];
    const before = d && k.trend.find((x) => x.t === d.t - 12);
    return d && before ? compare(r(d.v), r(before.v), floor(d.v, before.v)) : undefined;
  }
  if (!k.latest || !k.yearAgo) return undefined;
  return compare(r(k.latest.v), r(k.yearAgo.v), floor(k.latest.v, k.yearAgo.v));
}

/** The answer in words. It says which way the figure went, never whether that is good. */
export function answerWords(a: Answer | undefined, parts: number): string {
  if (!a) return parts > 1 ? 'Mixed' : 'Not yet known';
  if (a.way === 'same') return 'No change';
  if (a.within) return 'Not clearly';
  if (a.way === 'up') return a.slight ? 'Slightly' : 'Yes';
  return a.slight ? 'No, slightly down' : 'No, down';
}

/** The same measure five years before the latest point, read off the line the chart draws. */
function fiveYears(o: OfficialVM, k: OfficialComponent): { now: Derived; then: Derived } | undefined {
  const line = o.smoothed ? k.trend : k.display;
  const now = line[line.length - 1];
  const then = now && line.find((p) => p.t === now.t - 60);
  return now && then ? { now, then } : undefined;
}

let cache: QuestionVM[] | undefined;

/**
 * Every question page. A question needs an official figure that can still be read today: a
 * series past its expected update is stale and gets no question, because "is it going up?"
 * answered with a figure from years ago would mislead. It also needs a figure a year earlier to
 * compare with.
 */
export function loadQuestions(): QuestionVM[] {
  if (cache) return cache;
  cache = listedCities().flatMap((city) => {
    const taken = new Set<string>(city.issues.map((i) => i.id));
    return city.issues.flatMap((issue): QuestionVM[] => {
      const o = issue.official;
      if (!o || o.stale) return [];
      const parts = o.components.flatMap((k) => {
        const answer = answerFor(o, k, decimalsOf(o, k));
        const reading = officialReading(o, k, { phrase: phraseFor(o, k), brief: true, neutral: Boolean(answer?.within) });
        if (!reading || reading.figure.length === 0) return [];
        return [{ k, reading, answer, fiveYears: fiveYears(o, k) }];
      });
      // A question the figures cannot answer yet (no comparable figure a year earlier) gets no page.
      if (!parts.length || parts.some((p) => !p.answer)) return [];
      const ways = new Set(parts.map((p) => (p.answer ? (p.answer.within ? 'within' : `${p.answer.way}${p.answer.slight}`) : 'none')));
      let slug = questionSlug(o);
      if (taken.has(slug)) slug = `${slug}-${issue.id.replace(/_/g, '-')}`;
      taken.add(slug);
      return [{ city, issue, official: o, text: questionFor(o, city.name), slug, answer: ways.size === 1 ? parts[0].answer : undefined, parts }];
    });
  });
  return cache;
}

export const questionsOf = (cityId: string): QuestionVM[] => loadQuestions().filter((q) => q.city.id === cityId);
