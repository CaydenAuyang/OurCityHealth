import { readFileSync } from 'node:fs';
import { site } from '../src/config/site';

// Which state the data was built in, read from the data so a test holds both ways: with the
// publishing checks open (preview: every voice with sound data is drawn, marked as awaiting its
// checks) and frozen (launch: a voice that failed a check is hidden, and a city with nothing
// published has no page). The voice flags in cities.json are the same in both states; only
// `gates_frozen` changes. CI runs the suite on whatever the commit holds, so the launch commit
// that freezes the gates runs it frozen.

interface Voice {
  published: boolean;
  issues_published: string[] | null;
  issues_with_data: string[] | null;
}
export interface StateCity {
  id: string;
  voices: Record<'official' | 'news' | 'search', Voice>;
}

const data = (name: string) => JSON.parse(readFileSync(new URL(`../../data/${name}`, import.meta.url), 'utf8'));
const cities = data('cities.json');

/** True once the publishing checks are frozen (cities.json `gates_frozen`). */
export const FROZEN: boolean = !!cities.gates_frozen;

/** A city has a page while the checks are open, and once they are frozen only if a voice is published. */
export const listed = (c: StateCity): boolean => !FROZEN || (['official', 'news', 'search'] as const).some((v) => c.voices[v].published);

/** The issues whose official figure is on the city's pages: all with data in preview, the published ones once frozen. */
export const officialShown = (c: StateCity): string[] => (FROZEN ? c.voices.official.issues_published : c.voices.official.issues_with_data) ?? [];

/** The issues with a line on a city's page once the checks are frozen: every issue one of its voices publishes. */
export const withALine = (id: string): string[] => {
  const c = (cities.cities as StateCity[]).find((x) => x.id === id);
  return c ? [...new Set((['official', 'news', 'search'] as const).flatMap((v) => c.voices[v].issues_published ?? []))] : [];
};

/** One official file, as stored. */
export const official = (city: string, issue: string): { published: boolean; area: { scope?: string }; indicator: { frequency: string; short_title?: string }; release_lag_months?: number | null; components: { values: { period: string }[] }[] } | undefined => {
  try {
    return data(`official/${city}/${issue}.json`);
  } catch {
    return undefined;
  }
};

/** The newest stored period of an official file, by its year. */
const newestYear = (city: string, issue: string): number => Math.max(...(official(city, issue)?.components.flatMap((k) => k.values.map((v) => Number(v.period.slice(0, 4)))) ?? [0]));

/** An official series shown on the pages whose newest figure is older than the score: nothing to draw. */
export const tooOld = (c: StateCity, issue: string): boolean => officialShown(c).includes(issue) && newestYear(c.id, issue) < Number(site.scoreWindowStart.slice(0, 4));
