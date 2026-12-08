// Question pages: one per city and issue whose official figure can answer "is it going up?"
// The answer is worked out from the same comparison the reading under it makes, so the word
// in large type and the sentence can never disagree (DESIGN.md section 6, rule 3).
import { fallbackQuestion, phrases, questions } from '../config/questions';
import type { CityVM, IssueVM, OfficialComponent, OfficialVM } from './data';
import { listedCities } from './data';
import { answerFor, breaksIn, chanceRange, CUTS, type Answer } from './compare';
import { officialReading, type Part, type Reading } from './sentence';
import { type Derived } from './series';

export { answerFor, chanceRange };

export type { Answer, Way } from './compare';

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

/** Why a change was not called, in words, for the page. */
export const withinWords = (a: Answer): string | undefined =>
  a.within === 'chance'
    ? 'A change of this size is within what chance alone gives a count like this from year to year, so it is not called a rise or a fall.'
    : a.within === 'swing'
      ? 'This change is no larger than this figure’s usual change from one year to the next, so it is not called a rise or a fall.'
      : undefined;

/** The answer in words. It says which way the figure went, never whether that is good. */
export function answerWords(a: Answer | undefined, parts: number): string {
  if (!a) return parts > 1 ? 'Mixed' : 'Not yet known';
  if (a.within === 'flag') return 'Not clearly';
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
  // Not across a change of definition, method or area: the two would not count the same thing.
  if (now && then && breaksIn(o, then.t - (o.smoothed || o.windowed ? 11 : 0), now.t).some((b) => CUTS.has(b.kind))) return undefined;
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
        const answer = answerFor(o, k);
        const reading = officialReading(o, k, { phrase: phraseFor(o, k), brief: true });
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
