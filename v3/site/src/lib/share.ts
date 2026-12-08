// Share images: one picture per city, question and ranking, and one for the rest of the site.
// A card carries words and the shapes of a city's lines, never a figure: the trace test cannot
// read a number inside an image, so no image holds one (BRIEF.md rule 1). The pictures are
// taken from /share/card/ by tools/share.mjs after the build.
import { listedCities, type CityVM } from './data';
import { findingFor } from './finding';
import { answerWords, loadQuestions } from './questions';
import { loadRankings } from './rankings';
import { ownWindow, scoreVoices } from './score';

export interface ShareCard {
  /** Under /share/, without the extension. */
  name: string;
  kicker: string;
  title: string;
  /** A question's question, set under its answer word. */
  sub?: string;
  /** The home picture: the Earth at night under the words. */
  earth?: boolean;
  lines: { id: string; d: string }[];
  /** A ranking's rows in the page's order, each as a share of the largest: a shape, never a figure. */
  bars?: number[];
}

const linesOf = (city: CityVM, issueId?: string): ShareCard['lines'] => {
  const issue = issueId ? city.issues.find((i) => i.id === issueId) : findingFor(city)?.issue;
  if (!issue) return [];
  const only = issueId ? { ...issue, news: undefined, search: undefined } : issue;
  const win = only.official?.frequency === 'A' && !only.news && !only.search ? ownWindow(only, city.t0, city.t1) : { t0: city.t0, t1: city.t1 };
  return scoreVoices(only, win.t0, win.t1).map((v) => ({ id: v.id, d: v.d }));
};

const barsOf = (vs: number[]): number[] => {
  const top = Math.max(...vs.map(Math.abs));
  return top > 0 ? vs.map((v) => Math.max(0, v) / top) : [];
};

export const SITE_CARD = 'site';
export const cityCard = (cityId: string) => cityId;
export const questionCard = (cityId: string, slug: string) => `${cityId}--${slug}`;
export const rankingCard = (slug: string) => `rankings--${slug}`;

export function shareCards(): ShareCard[] {
  return [
    // The wordmark is drawn once, in the corner; the kicker says what the site is.
    { name: SITE_CARD, kicker: 'Free and non-commercial', title: 'What a city’s statistics say, what its news covers and what its people search for.', earth: true, lines: [] },
    ...listedCities().map((c) => ({ name: cityCard(c.id), kicker: c.country, title: c.name, lines: linesOf(c) })),
    // The answer word as the page sets it, above its question. A word, never a figure.
    ...loadQuestions().map((q) => ({ name: questionCard(q.city.id, q.slug), kicker: q.city.name, title: `${answerWords(q.answer, q.parts.length)}.`, sub: q.text, lines: linesOf(q.city, q.issue.id) })),
    // The ranking's own title. Where it carries digits ("per 10,000") the picture takes the page's
    // metaTitle, the same words without them, since the trace test cannot read a number in an image.
    ...loadRankings().map((r) => ({ name: rankingCard(r.slug), kicker: 'Rankings', title: /\d/.test(r.title) ? r.metaTitle : r.title, lines: [], bars: barsOf(r.rows.map((x) => x.value.v)) })),
  ];
}
