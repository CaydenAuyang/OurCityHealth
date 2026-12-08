// Question pages: one per city and issue whose official figure can answer "is it going up?"
// The answer is worked out from the same comparison the reading under it makes, so the word
// in large type and the sentence can never disagree (DESIGN.md section 6, rule 3).
import { fallbackQuestion, questions } from '../config/questions';
import { site } from '../config/site';
import type { CityVM, IssueVM, OfficialComponent, OfficialVM } from './data';
import { listedCities } from './data';
import { decimalsOf, officialReading, type Reading } from './sentence';
import type { Derived } from './series';

export type Way = 'up' | 'down' | 'same';
export interface Answer {
  way: Way;
  slight: boolean;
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

const compare = (now: number, before: number): Answer => {
  if (now === before) return { way: 'same', slight: false };
  const rel = before === 0 ? 1 : (now - before) / Math.abs(before);
  return { way: now > before ? 'up' : 'down', slight: Math.abs(rel) < site.steadyBand };
};

/**
 * The answer, from exactly the figures the reading compares (sentence.ts `officialReading`):
 * - price indices: whether prices rose over the year (the sign of the yearly change);
 * - monthly and quarterly figures: this 12-month average against the 12 months before;
 * - yearly figures: the latest year against the year before.
 * Figures are compared as shown, rounded, so "the same as the year before" answers "No change".
 */
export function answerFor(o: OfficialVM, k: OfficialComponent, decimals: number): Answer | undefined {
  const r = (v: number) => Number(v.toFixed(decimals));
  if (o.displayKind === 'yoy') {
    const v = k.rate?.v ?? k.display[k.display.length - 1]?.v;
    if (v === undefined) return undefined;
    const shown = r(v);
    return shown === 0 ? { way: 'same', slight: false } : { way: shown > 0 ? 'up' : 'down', slight: false };
  }
  if (o.smoothed) {
    const d = k.trend[k.trend.length - 1];
    const before = d && k.trend.find((x) => x.t === d.t - 12);
    return d && before ? compare(r(d.v), r(before.v)) : undefined;
  }
  if (!k.latest || !k.yearAgo) return undefined;
  return compare(r(k.latest.v), r(k.yearAgo.v));
}

/** The answer in words. It says which way the figure went, never whether that is good. */
export function answerWords(a: Answer | undefined, parts: number): string {
  if (!a) return parts > 1 ? 'Mixed' : 'Not yet known';
  if (a.way === 'same') return 'No change';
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
        const reading = officialReading(o, k);
        if (!reading || reading.figure.length === 0) return [];
        return [{ k, reading, answer: answerFor(o, k, decimalsOf(o, k)), fiveYears: fiveYears(o, k) }];
      });
      // A question the figures cannot answer yet (no comparable figure a year earlier) gets no page.
      if (!parts.length || parts.some((p) => !p.answer)) return [];
      const ways = new Set(parts.map((p) => (p.answer ? `${p.answer.way}${p.answer.slight}` : 'none')));
      let slug = questionSlug(o);
      if (taken.has(slug)) slug = `${slug}-${issue.id.replace(/_/g, '-')}`;
      taken.add(slug);
      return [{ city, issue, official: o, text: questionFor(o, city.name), slug, answer: ways.size === 1 ? parts[0].answer : undefined, parts }];
    });
  });
  return cache;
}

export const questionsOf = (cityId: string): QuestionVM[] => loadQuestions().filter((q) => q.city.id === cityId);
