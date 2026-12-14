import { roundHalfAway } from './format';
// Small counts written as words, worked out from the data and never typed by hand.
const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
export const countWord = (n: number): string => WORDS[n] ?? String(n);
export const capital = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);
// A count shown as exactly 1 takes the singular unit: "1 death", never "1 deaths" (design review,
// 2026-12-13). The stored short units are plural nouns; one with no singular here is left as stored.
const SINGULAR: Record<string, string> = {
  accidents: 'accident',
  casualties: 'casualty',
  complaints: 'complaint',
  crimes: 'crime',
  days: 'day',
  deaths: 'death',
  households: 'household',
  incidents: 'incident',
  notifications: 'notification',
  offences: 'offence',
  offenses: 'offense',
  people: 'person',
  weeks: 'week',
  years: 'year',
};
export const countUnit = (unit: string, v: number, decimals: number): string =>
  decimals === 0 && roundHalfAway(v, 0) === 1 ? (SINGULAR[unit] ?? unit) : unit;
/**
 * How the other cities' stave counts stand beside this city's, said only as far as the counts go
 * (the front door's story). `all` holds every city's count, this city's own included.
 */
export const stavesElsewhere = (mine: number, all: number[]): string =>
  all.filter((n) => n < mine).length * 2 > all.length ? 'Most cities have fewer' : all.some((n) => n > mine) ? 'Other cities have more or fewer' : 'Other cities have as many or fewer';
/** "a, b and c", or with another joining word: "a or b". */
export const listOf = (items: string[], join = 'and'): string => (items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} ${join} ${items[items.length - 1]}`);

/**
 * A language's English name from its code as the data stores it ("fra" is French). The names
 * come from the platform's own list, so a language the site has not met needs no entry here.
 * A code it does not know comes back undefined, and the page then gives the code itself.
 */
export function languageName(code: string): string | undefined {
  try {
    const name = new Intl.DisplayNames(['en'], { type: 'language' }).of(code);
    return name && name.toLowerCase() !== code.toLowerCase() ? name : undefined;
  } catch {
    return undefined;
  }
}

/**
 * Why a city's news is not shown, where it failed a counted check on a measured result. The words
 * follow the Methods page's ("local outlets present every month", "a median of ... stories a
 * month"), and give no figure: the marks are on that page. A failed check this does not know by
 * name is said plainly, so the city page never says "no figures yet" of news a check has hidden.
 */
export function thinNewsWords(city: string, failed: { outlets: boolean; stories: boolean }): string {
  if (failed.outlets && failed.stories) return 'Too few local outlets were present in some months, and too few stories were collected in a typical month.';
  if (failed.outlets) return 'Too few local outlets were present in some months.';
  if (failed.stories) return 'Too few stories were collected in a typical month.';
  return `${city}’s news coverage did not pass one of our checks.`;
}
