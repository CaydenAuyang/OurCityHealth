// Rankings: only between cities measured by the same indicator from the same source
// (BRIEF.md section 3). A ranking is one measure, one publisher, one unit, one kind of area and
// one period. Nothing is ranked on a stave, there is no overall score, and no rank number is
// printed: the list is in order and every value in it is traced to its data file.
import { partOf } from '../config/places';
import type { CityVM, OfficialVM, Text } from './data';
import { listedCities } from './data';
import { periodEndLabel, periodLabel } from './format';
import { periodPtr, type Derived } from './series';

/**
 * A count grows with the number of people who live in a place, so cities of different sizes
 * cannot be put in order by it. These units are counts: murders a year, offences reported in a
 * month, people in shelters. A rate, a share, an average or an index of change can be ranked.
 */
export const COUNT_UNIT = /^number\b|reported to the police|^offences per month$|^crimes$|^accidents$|^deaths$|^complaints$|^people$|^casualties\b/;
export const isCount = (o: OfficialVM): boolean => COUNT_UNIT.test(o.unit);

/** Fewer cities than this with a figure for the same period make no ranking. */
const MIN_ROWS = 3;
/** The period ranked is the latest one that at least this share of the measure's cities have. */
const COVER = 0.75;

export interface RankRow {
  /** Cities whose figure is this one series (boroughs share their city's metro series). */
  cities: CityVM[];
  area: Text;
  value: Derived;
  /** The stored period of the latest figure in the value, with its pointer. */
  period: Text;
  published: boolean;
}
export interface RankingVM {
  slug: string;
  /** The measure's name and where, as plain text (for the page's title) and in parts (to show it traced). */
  title: string;
  titleT: Text;
  /** For the page's title and description, which the trace test reads: the title, or where it holds a digit ("per 10,000"), the title without the digits ("Road deaths"). */
  metaTitle: string;
  /** One member's indicator: the shared title, unit, publisher, direction and kind. */
  o: OfficialVM;
  issueId: string;
  issueName: string;
  place: string;
  /** The month the ranked values end in. */
  t: number;
  rows: RankRow[];
  /** Cities measured the same way that have no figure for that period, with their newest one. */
  missing: { city: CityVM; latest?: Text }[];
  cityIds: Set<string>;
  /**
   * Cities on the site in the same countries with a figure on this issue that is measured another
   * way, so they are not in this list: with the ranking they are in, if any. In the city list's order.
   */
  otherWay: { city: CityVM; ranking?: RankingVM }[];
}

const slugify = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

/** The line a ranking reads: the same measure the city's reading and chart use. */
export const rankedLine = (o: OfficialVM): Derived[] => (o.smoothed ? o.components[0].trend : o.components[0].display);
const periodText = (d: Derived): Text => ({ text: d.period, ptr: periodPtr(d) });

/** "the year to October 2026" for a 12-month average or a yearly change, "2024" for a yearly figure. */
export function rankPeriodWords(o: OfficialVM, p: string): string {
  return o.smoothed || o.displayKind === 'yoy' ? `the year to ${periodEndLabel(p)}` : periodLabel(p);
}

/** "cities in the United States", "metro areas in the United States", "greater cities in Europe". */
const placeOf = (members: { city: CityVM; o: OfficialVM }[], scope: string): string => {
  const countries = [...new Set(members.map((m) => m.city.country))];
  const noun = scope === 'wider' ? 'greater cities' : scope === 'metro' ? 'metro areas' : 'cities';
  if (countries.length === 1) return `${noun} in ${/^United /.test(countries[0]) ? 'the ' : ''}${countries[0]}`;
  // Several countries come only from Eurostat's city statistics: named by the continent, as a reader would.
  if (/^Eurostat/.test(members[0].o.publisher)) return scope === 'wider' ? 'greater cities in Europe' : 'European cities';
  return `${noun} reported to ${members[0].o.publisher.replace(/\s*\(.*$/, '')}`;
};

let cache: RankingVM[] | undefined;

export function loadRankings(): RankingVM[] {
  if (cache) return cache;
  const groups = new Map<string, { city: CityVM; o: OfficialVM; issueId: string; issueName: string }[]>();
  for (const city of listedCities()) {
    if (partOf[city.id]) continue;
    for (const issue of city.issues) {
      const o = issue.official;
      if (!o || o.stale || o.components.length !== 1 || isCount(o)) continue;
      const key = [o.publisher, o.title, o.unit, o.frequency, o.displayKind, o.scope].join('|');
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key)!.push({ city, o, issueId: issue.id, issueName: issue.name });
    }
  }
  const out: RankingVM[] = [];
  for (const members of groups.values()) {
    // Cities that share one series (New York's boroughs share the metro's prices) are one row.
    const byArea = new Map<string, typeof members>();
    for (const m of members) {
      const k = `${m.o.area}|${m.o.indicatorId}`;
      if (!byArea.has(k)) byArea.set(k, []);
      byArea.get(k)!.push(m);
    }
    const areas = [...byArea.values()];
    if (areas.length < MIN_ROWS) continue;
    // The period: the latest month that at least three in four of the areas have a figure for.
    const counts = new Map<number, number>();
    for (const a of areas) for (const p of rankedLine(a[0].o)) counts.set(p.t, (counts.get(p.t) ?? 0) + 1);
    const need = Math.max(MIN_ROWS, Math.ceil(areas.length * COVER));
    const ts = [...counts.entries()].sort((a, b) => b[0] - a[0]);
    const pick = ts.find(([, n]) => n >= need) ?? [...ts].sort((a, b) => b[1] - a[1] || b[0] - a[0])[0];
    if (!pick || pick[1] < MIN_ROWS) continue;
    const t = pick[0];
    const rows: RankRow[] = [];
    const missing: RankingVM['missing'] = [];
    for (const a of areas) {
      const line = rankedLine(a[0].o);
      const d = line.find((p) => p.t === t);
      if (d) rows.push({ cities: a.map((m) => m.city), area: a[0].o.areaT, value: d, period: periodText(d), published: a.every((m) => m.o.published) });
      else for (const m of a) missing.push({ city: m.city, latest: line.length ? periodText(line[line.length - 1]) : undefined });
    }
    // Worse first, so the list reads the same way as the staves: up means worse.
    const worseHigh = members[0].o.worseWhen !== 'lower';
    rows.sort((x, y) => (worseHigh ? y.value.v - x.value.v : x.value.v - y.value.v) || x.cities[0].name.localeCompare(y.cities[0].name));
    const o = members[0].o;
    const place = placeOf(members, o.scope);
    out.push({
      slug: '',
      title: `${o.title} across ${place}`,
      titleT: o.titleT,
      metaTitle: /\d/.test(o.title) ? `${o.title.replace(/\s*\bper [\d,]+.*$/, '').replace(/\d/g, '')} across ${place}`.trim() : `${o.title} across ${place}`,
      o,
      issueId: members[0].issueId,
      issueName: members[0].issueName,
      place,
      t,
      rows,
      missing: missing.sort((x, y) => x.city.name.localeCompare(y.city.name)),
      cityIds: new Set(members.map((m) => m.city.id)),
      otherWay: [],
    });
  }
  // Slugs: the measure, then the place where two rankings share a measure.
  for (const r of out) {
    const same = out.filter((x) => x.o.title === r.o.title);
    const country = [...new Set([...r.cityIds].map((id) => listedCities().find((c) => c.id === id)!.country))];
    const where = country.length === 1 ? country[0] : 'europe';
    r.slug = slugify(same.length > 1 ? `${r.o.title} ${where}${r.o.scope === 'wider' ? ' wider' : ''}` : r.o.title);
  }
  out.sort((a, b) => a.issueId.localeCompare(b.issueId) || a.title.localeCompare(b.title));
  // What is left out, and where it is instead.
  for (const r of out) {
    const countries = new Set([...r.cityIds].map((id) => listedCities().find((c) => c.id === id)!.country));
    r.otherWay = listedCities()
      .filter((c) => !partOf[c.id] && countries.has(c.country) && !r.cityIds.has(c.id) && c.issues.find((i) => i.id === r.issueId)?.official)
      .map((city) => ({ city, ranking: out.find((x) => x !== r && x.issueId === r.issueId && x.cityIds.has(city.id)) }));
  }
  return (cache = out);
}

/** The ranking a city's measure is part of, if any. */
export const rankingFor = (cityId: string, issueId: string): RankingVM | undefined =>
  loadRankings().find((r) => r.issueId === issueId && r.cityIds.has(cityId));
