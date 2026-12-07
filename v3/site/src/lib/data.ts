// Reads v3/data and turns it into what the pages draw. This file is the only
// place that knows the shape of the data files (v3/docs/DATA_CONTRACT.md).
import fs from 'node:fs';
import path from 'node:path';
import { issues, site, type IssueId } from '../config/site';
import { identity, monthIndex, trailingMean, yearOnYear, type Derived, type Obs } from './series';

const DATA_DIR = path.resolve(process.env.OCH_DATA_DIR ?? path.join(process.cwd(), '..', 'data'));

const readJson = <T>(rel: string): T | undefined => {
  const p = path.join(DATA_DIR, rel);
  if (!fs.existsSync(p)) return undefined;
  return JSON.parse(fs.readFileSync(p, 'utf8')) as T;
};

export type Frequency = 'M' | 'Q' | 'A';
export type WorseWhen = 'higher' | 'lower' | 'faster';

export interface OfficialComponent {
  name: string | null;
  raw: Obs[];
  /** What the page reads out: the level, or the change on a year earlier for price indices. */
  display: Derived[];
  /** What the stave draws: the display series as a 12-month average where it is monthly or quarterly. */
  trend: Derived[];
}

export interface OfficialVM {
  file: string;
  title: string;
  fullName: string;
  unit: string;
  frequency: Frequency;
  worseWhen: WorseWhen;
  displayKind: 'level' | 'yoy';
  smoothed: boolean;
  components: OfficialComponent[];
  sources: string[];
  caveats: string;
  construction: string;
  breaks: { start: string; end: string; note: string }[];
  backupTitle?: string;
}

export interface AttentionVM {
  kind: 'news' | 'search';
  file: string;
  published: boolean;
  /** Why the voice is not published, in plain words. */
  reason?: string;
  raw: Obs[];
  trend: Derived[];
  terms?: string[];
}

export interface IssueVM {
  id: IssueId;
  name: string;
  about: string;
  official?: OfficialVM;
  news?: AttentionVM;
  search?: AttentionVM;
}

export interface CityVM {
  id: string;
  name: string;
  country: string;
  areas: { official: string; news: string; search: string };
  issues: IssueVM[];
  /** The months the score covers. */
  t0: number;
  t1: number;
  outlets: { name: string; domain: string }[];
}

interface RawCity {
  id: string;
  name: string;
  country: string;
  areas: { official: string; news: string; search: string };
  published: Record<string, { official: boolean; news: boolean; search: boolean }>;
}
interface RawOfficial {
  indicator_name: string;
  short_title: string;
  unit: string;
  frequency: Frequency;
  worse_when: WorseWhen;
  components: string[];
  values: { period: string; period_end: string; value: number; component: string }[];
  source_urls: string[];
  breaks: { start: string; end: string; note: string }[];
  caveats: string;
  construction: string;
  backup?: { short_title: string };
}
interface RawMonthly {
  months: string[];
  outlets?: { name: string; domain: string }[];
  categories: Record<string, { share: (number | null)[]; passes_validation?: boolean; sparse?: boolean; terms?: string[] }>;
}

const PER_YEAR: Record<Frequency, number> = { M: 12, Q: 4, A: 1 };

function official(city: string, issue: string): OfficialVM | undefined {
  const file = `official/${city}/${issue}.json`;
  const raw = readJson<RawOfficial>(file);
  if (!raw) return undefined;
  const names = raw.components.length ? raw.components : [''];
  const displayKind = raw.worse_when === 'faster' ? 'yoy' : 'level';
  const smoothed = displayKind === 'level' && raw.frequency !== 'A';
  const components = names.map((name): OfficialComponent => {
    const obs: Obs[] = [];
    raw.values.forEach((v, i) => {
      if (v.component !== name) return;
      obs.push({ t: monthIndex(v.period_end.slice(0, 7)), v: v.value, ptr: `${file}#/values/${i}/value`, period: v.period });
    });
    const display = displayKind === 'yoy' ? yearOnYear(obs) : identity(obs);
    const trend = smoothed ? trailingMean(obs, PER_YEAR[raw.frequency]) : display;
    return { name: name || null, raw: obs, display, trend };
  });
  return {
    file,
    title: raw.short_title,
    fullName: raw.indicator_name,
    unit: raw.unit,
    frequency: raw.frequency,
    worseWhen: raw.worse_when,
    displayKind,
    smoothed,
    components,
    sources: raw.source_urls,
    caveats: raw.caveats,
    construction: raw.construction,
    breaks: raw.breaks,
    backupTitle: raw.backup?.short_title,
  };
}

function attention(kind: 'news' | 'search', city: string, issue: string, published: boolean): AttentionVM | undefined {
  const file = `${kind}/${city}.json`;
  const raw = readJson<RawMonthly>(file);
  const cat = raw?.categories[issue];
  if (!raw || !cat) return undefined;
  const obs: Obs[] = [];
  raw.months.forEach((m, i) => {
    const v = cat.share[i];
    if (v === null || v === undefined) return;
    obs.push({ t: monthIndex(m), v, ptr: `${file}#/categories/${issue}/share/${i}`, period: m });
  });
  const reason = published
    ? undefined
    : kind === 'news'
      ? 'Not shown. The labels for this issue did not pass our agreement check here.'
      : 'Not shown. Too few searches for these terms in this area.';
  return { kind, file, published, reason, raw: obs, trend: trailingMean(obs, 12), terms: cat.terms };
}

let cache: CityVM[] | undefined;

export function loadCities(): CityVM[] {
  if (cache) return cache;
  const raw = readJson<{ cities: RawCity[] }>('cities.json');
  if (!raw) return (cache = []);
  cache = raw.cities.map((c): CityVM => {
    const vms = issues.map((iss): IssueVM => {
      const pub = c.published[iss.id] ?? { official: false, news: false, search: false };
      return {
        id: iss.id,
        name: iss.name,
        about: iss.about,
        official: pub.official ? official(c.id, iss.id) : undefined,
        news: attention('news', c.id, iss.id, pub.news),
        search: attention('search', c.id, iss.id, pub.search),
      };
    });
    const ends = vms.flatMap((i) => [
      ...(i.official?.components.flatMap((k) => k.trend.slice(-1).map((p) => p.t)) ?? []),
      ...(i.news?.trend.slice(-1).map((p) => p.t) ?? []),
      ...(i.search?.trend.slice(-1).map((p) => p.t) ?? []),
    ]);
    const news = readJson<RawMonthly>(`news/${c.id}.json`);
    return {
      id: c.id,
      name: c.name,
      country: c.country,
      areas: c.areas,
      issues: vms,
      t0: monthIndex(site.scoreWindowStart),
      t1: Math.max(...ends),
      outlets: news?.outlets ?? [],
    };
  });
  return cache;
}
