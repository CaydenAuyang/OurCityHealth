// Share images: one picture per city, question and ranking, and one for the rest of the site.
// A card carries words and the shapes of a city's lines, never a figure: the trace test cannot
// read a number inside an image, so no image holds one (BRIEF.md rule 1). The pictures are
// taken from /share/card/ by tools/share.mjs after the build.
import { listedCities, type CityVM } from './data';
import { findingFor } from './finding';
import { loadQuestions } from './questions';
import { loadRankings } from './rankings';
import { ownWindow, scoreVoices } from './score';

export interface ShareCard {
  /** Under /share/, without the extension. */
  name: string;
  kicker: string;
  title: string;
  lines: { id: string; d: string }[];
}

const linesOf = (city: CityVM, issueId?: string): ShareCard['lines'] => {
  const issue = issueId ? city.issues.find((i) => i.id === issueId) : findingFor(city)?.issue;
  if (!issue) return [];
  const only = issueId ? { ...issue, news: undefined, search: undefined } : issue;
  const win = only.official?.frequency === 'A' && !only.news && !only.search ? ownWindow(only, city.t0, city.t1) : { t0: city.t0, t1: city.t1 };
  return scoreVoices(only, win.t0, win.t1).map((v) => ({ id: v.id, d: v.d }));
};

export const SITE_CARD = 'site';
export const cityCard = (cityId: string) => cityId;
export const questionCard = (cityId: string, slug: string) => `${cityId}--${slug}`;
export const rankingCard = (slug: string) => `rankings--${slug}`;

export function shareCards(): ShareCard[] {
  return [
    { name: SITE_CARD, kicker: 'OurCityHealth', title: 'What a city’s statistics say, what its news covers and what its people search for.', lines: [] },
    ...listedCities().map((c) => ({ name: cityCard(c.id), kicker: c.country, title: c.name, lines: linesOf(c) })),
    ...loadQuestions().map((q) => ({ name: questionCard(q.city.id, q.slug), kicker: q.city.name, title: q.text, lines: linesOf(q.city, q.issue.id) })),
    // A ranking's title can carry digits ("per 10,000"), so its card shows the measure's issue and the place, not the title.
    ...loadRankings().map((r) => ({ name: rankingCard(r.slug), kicker: 'Rankings', title: `${r.issueName}: ${r.place}`, lines: [] })),
  ];
}
