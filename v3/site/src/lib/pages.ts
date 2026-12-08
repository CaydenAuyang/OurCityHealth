// Every page the site builds, in one list: the site search, the sitemap and the link check's
// expectations read it. A page type added elsewhere must be added here too (a test compares
// this list with the built site).
import { cityWords, everydayWords } from '../config/search';
import { listedCities } from './data';
import { loadQuestions } from './questions';
import { loadRankings } from './rankings';

export type PageKind = 'home' | 'city' | 'issue' | 'question' | 'ranking' | 'about';
export interface PageEntry {
  /** Path from the site's root, with a trailing slash. */
  path: string;
  title: string;
  kind: PageKind;
  /** The city a page belongs to, for grouping and search. */
  city?: string;
  country?: string;
  /** Everyday words the search also matches (config/search.ts). */
  also?: string;
}

/** The pages about the site, in the order the footer and the search list them. */
export const aboutPages: { path: string; title: string; also?: string }[] = [
  { path: 'methods/', title: 'How it works' },
  { path: 'methods/technical/', title: 'Methods, in full' },
  { path: 'rankings/', title: 'Rankings' },
  { path: 'alignment/', title: 'Do the voices move together?', also: 'alignment correlation agree gaps' },
  { path: 'limits/', title: 'What it cannot tell you' },
  { path: 'data/', title: 'Data and downloads' },
  { path: 'status/', title: 'Status' },
  { path: 'about/', title: 'About' },
  { path: 'changelog/', title: 'Changelog' },
  { path: 'report/', title: 'Report a problem' },
  { path: 'add-your-city/', title: 'Add your city' },
  { path: 'find/', title: 'Find a city or a question' },
];

let cache: PageEntry[] | undefined;
export function allPages(): PageEntry[] {
  if (cache) return cache;
  const out: PageEntry[] = [{ path: '', title: 'OurCityHealth', kind: 'home' }];
  // A city also answers to its local name and its short names ("nyc", "Köln").
  const named = (c: { id: string; nameLocal?: { text: string } }): string => [c.nameLocal?.text, cityWords[c.id]].filter(Boolean).join(' ');
  const join = (...xs: (string | undefined)[]): string | undefined => xs.filter(Boolean).join(' ') || undefined;
  for (const c of listedCities()) {
    out.push({ path: `${c.id}/`, title: c.name, kind: 'city', city: c.name, country: c.country, also: join(named(c)) });
    for (const i of c.issues) out.push({ path: `${c.id}/${i.id}/`, title: `${i.name} in ${c.name}`, kind: 'issue', city: c.name, country: c.country, also: join(everydayWords[i.id], named(c)) });
  }
  for (const q of loadQuestions()) out.push({ path: `${q.city.id}/${q.slug}/`, title: q.text, kind: 'question', city: q.city.name, country: q.city.country, also: join(everydayWords[q.issue.id], named(q.city)) });
  for (const r of loadRankings()) out.push({ path: `rankings/${r.slug}/`, title: r.title, kind: 'ranking', also: everydayWords[r.issueId] });
  for (const p of aboutPages) out.push({ ...p, kind: 'about' });
  return (cache = out);
}
