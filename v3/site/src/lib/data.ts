// Reads v3/data and turns it into what the pages draw. This file is the only
// place that knows the shape of the data files (v3/data/schemas, contract 1.0).
import fs from 'node:fs';
import path from 'node:path';
import { issueAbout, site } from '../config/site';
import { CUTS } from './compare';
import { periodLabel } from './format';
import { identity, meanBetweenCuts, monthIndex, trailingMean, yearOnYear, type Derived, type Obs } from './series';

const DATA_DIR = path.resolve(process.env.OCH_DATA_DIR ?? path.join(process.cwd(), '..', 'data'));

const readJson = <T>(rel: string): T | undefined => {
  const p = path.join(DATA_DIR, rel);
  if (!fs.existsSync(p)) return undefined;
  return JSON.parse(fs.readFileSync(p, 'utf8')) as T;
};

export type Frequency = 'M' | 'Q' | 'A';
export type WorseWhen = 'higher' | 'lower' | 'faster';

/** A stored value together with its pointer, ready to be shown and traced. */
export interface Fact {
  v: number;
  ptr: string;
}
/** A stored string (a period, an area, a rule) with its pointer. */
export interface Text {
  text: string;
  ptr: string;
}

export interface OfficialComponent {
  id: string;
  name: string | null;
  raw: Obs[];
  /** What the page reads out: the level, or the change on a year earlier for price indices. */
  display: Derived[];
  /** What the stave draws: where figures are monthly or quarterly, the average of the 12 months ending at each point. */
  trend: Derived[];
  /** The component's name with its pointer, for names that carry digits (NO2, PM10). */
  nameT?: Text;
  latest?: Fact & { period: Text };
  yearAgo?: Fact;
  /** For price indices: the change on a year earlier, now and a year ago. */
  rate?: Fact;
  rateYearAgo?: Fact;
}

/** A publishing check that did not pass, in the pipeline's own words. */
export type FailedCheck = Text;

export interface OfficialVM {
  file: string;
  title: string;
  fullName: string;
  unit: string;
  unitShort: string;
  /** The same strings with their pointers. Indicator names can carry digits (PM2.5), so they are traced. */
  titleT: Text;
  fullNameT: Text;
  unitT: Text;
  unitShortT: Text;
  constructionT: Text;
  caveatsT: Text;
  publisherT: Text;
  areaT: Text;
  frequency: Frequency;
  worseWhen: WorseWhen;
  /** The pipeline's id for the indicator, and the kind of area it covers (city, metro, wider, narrower). */
  indicatorId: string;
  scope: string;
  /** Months from the end of a period to when its figure comes out, as the data file records it. */
  lag?: Fact;
  displayKind: 'level' | 'yoy';
  smoothed: boolean;
  /**
   * Each stored value already covers twelve months (a rolling year published each quarter, such
   * as the UK's local unemployment rates). Used as published: never averaged again, compared
   * with the value twelve months earlier.
   */
  windowed: boolean;
  components: OfficialComponent[];
  published: boolean;
  failed: FailedCheck[];
  stale: boolean;
  area: string;
  publisher: string;
  links: string[];
  license: string | null;
  /** The license's name where the data file records one as an object, with the page that states it. */
  licenseT?: Text;
  licenseUrl?: string;
  /** The credit line the source asks for. Where it asks for none, the publisher's name. */
  creditT: Text;
  /** True where the source sets the wording of the credit line. */
  creditSet: boolean;
  construction: string;
  caveats: string;
  /**
   * Breaks the data file marks in the series. `kind`: definition, method or geography (the figures before and
   * after do not count the same thing), series (the publisher flags a break), behavior (people's
   * behaviour changed, the measure did not). `t` is the first month after the break.
   */
  breaks: BreakVM[];
  backupTitle?: Text;
}

export interface BreakVM {
  start: string;
  end: string | null;
  note: string;
  kind: 'definition' | 'method' | 'series' | 'behavior' | string;
  t: number;
  /** The last month of a break marked over a range of months; undefined for a break at a point. */
  endT?: number;
  endText?: Text;
  startT: Text;
  noteT: Text;
}

export interface AttentionVM {
  kind: 'news' | 'search';
  file: string;
  published: boolean;
  /** Drawn on the page. False when its data did not pass its quality check, or the checks are frozen and it is not published. */
  drawn: boolean;
  /** Why the voice is not drawn, in plain words: "Not shown." and the cause. */
  reason?: string;
  /** The cause alone, for a sentence that has already said the voice is not shown. */
  why?: string;
  /** Which check the cause is, for a page that names it in its own words (the city page lists its missing issues by cause). */
  whyKind?: 'about_city' | 'area' | 'steady' | 'labels' | 'sparse' | 'checks';
  /**
   * News only, where the steady-outlets check is what hides the line: what that check measured
   * here. `close` is its first half (the two lines move together closely enough), `sameWay` its
   * second (they call the change over the latest year the same way). One of the two is false.
   */
  steady?: { corr?: Fact; minCorr?: Fact; months?: Fact; close: boolean; sameWay: boolean };
  /** Not drawn because of a check that is already decided, the same for every issue in the city. */
  cityWide?: boolean;
  /** For a search voice left out because its area is too wide: the area it does cover. */
  wideArea?: Text;
  /** News only: the checks on news are final (methods.json gates.news.frozen), so a line that is not published is hidden, never "still open". */
  decided?: boolean;
  /** News only: at least one story here could be matched to a section of its publisher, so the labels were also checked against publishers' own sections. */
  sections?: boolean;
  /**
   * News only: the sample the three models checked for this city, and how many of its stories
   * are in each language group (validation file, consistency.by_language). The largest group
   * comes first and the group of other languages last. `decides` is false for a group with too
   * few stories in the city's news to be scored on its own: it is reported and decides nothing.
   */
  sample?: { total: Fact; groups: { lang: string; n: Fact; decides: boolean }[] };
  failed: FailedCheck[];
  raw: Obs[];
  trend: Derived[];
  latest12?: Fact & { month: Text };
  prior12?: Fact;
  kappa?: Fact;
  terms?: string[];
  /** News only: how many of the panel's outlets published in the first month and in the latest. */
  outlets?: { first: Fact & { month: Text }; latest: Fact & { month: Text } };
}

export interface GapVM {
  voice: 'news' | 'search';
  start: number;
  end: number;
  startText: Text;
  endText: Text;
  months: Fact;
  officialDirection: string;
  attentionDirection: string;
}

/**
 * A stretch in which the drawn lines of the official figure and one attention voice moved in
 * opposite directions (gaps file, `observations`). A description of the lines, not a test: only
 * `confirmed` ones were found by the gap test. The page always says a split like this can happen by chance.
 */
export interface ObservationVM {
  voice: 'news' | 'search';
  start: number;
  end: number;
  startText: Text;
  endText: Text;
  officialDirection: 'worsening' | 'improving';
  attentionDirection: 'rising' | 'falling';
  confirmed: boolean;
}

export interface IssueVM {
  id: string;
  name: string;
  about: string;
  official?: OfficialVM;
  /** The official indicator exists in the plan but has no values. */
  officialMissing?: { title: Text; why: Text };
  /**
   * The city has an official series for this issue that is not shown: past its expected update
   * (`late`), or failing another check once the gates are frozen (`failed`) (number audit F5).
   */
  officialHidden?: 'late' | 'failed';
  /** The issue has an official measure in the plan (every issue but governance), here or in other cities. */
  measured: boolean;
  news?: AttentionVM;
  search?: AttentionVM;
  gaps: GapVM[];
  /** Where the drawn lines parted, newest first. Only where the official figure and that voice are both drawn. */
  observations: ObservationVM[];
  /** How closely the voices move together (alignment.json), in the order news, search, news against search. */
  pairs: PairVM[];
}

export type Pairing = 'news' | 'search' | 'news_search';
export type Band = 'high' | 'middle' | 'low' | 'opposite' | 'unclear';

/** One pairing of voices for one city and issue, from alignment.json. Shown only where published. */
export interface PairVM {
  pairing: Pairing;
  published: boolean;
  /** Why nothing was computed, where the pair failed its gate. */
  excluded?: Text;
  band?: Band;
  bandReason?: Text;
  r?: Fact;
  lo?: Fact;
  hi?: Fact;
  /** Matched periods, in the official figure's frequency. */
  n?: Fact;
  first?: Text;
  last?: Text;
  frequency: Frequency;
  reliability?: Fact;
  reliabilityClass?: string;
  singleForm: boolean;
  /** Filled only where the intervals separate. */
  rank?: { position: Fact; of: Fact };
  /** Whether a gap was looked for and found. Runs that did not pass are not gaps and are not listed. */
  gapTest?: { tested: boolean; flagged: boolean; runsFound?: Fact; whyNot?: Text };
}

/** A city's own figure for a voice: the mean correlation across its published pairs. */
export interface CityLevelVM {
  voice: 'news' | 'search';
  nPairs: Fact;
  r: Fact;
  lo: Fact;
  hi: Fact;
  band: Band;
}

export interface CityVM {
  id: string;
  name: string;
  /** The city's name in its own language, where the data holds one that differs. */
  nameLocal?: Text;
  country: string;
  lat: Fact;
  lon: Fact;
  /** The area each voice covers. Missing where the city has no figures for that voice. */
  areas: { official?: Text; news?: Text; search?: Text };
  /** The month Google's data for the city's area starts and its search series begins (search file, method.start.month), with its month index. */
  searchStart?: Text & { t: number };
  issues: IssueVM[];
  t0: number;
  t1: number;
  outlets: { name: string; domain: string }[];
  panelNote?: string;
  /** False while the publishing checks are still being calibrated. */
  gatesFrozen: boolean;
  /**
   * The city gets pages. While the checks are being calibrated every city does. Once they are
   * frozen, only a city with at least one voice published on at least one issue does, so a city
   * whose every voice failed a gate is left out of every page, list, ranking and the sitemap.
   */
  listed: boolean;
  gapsProvisional: boolean;
  gapsSummary?: string;
  /** The gap rule in words, where the gaps file is final. */
  gapRule?: Text;
  cityLevel: CityLevelVM[];
  asOf: string;
  /**
   * The city has no official figures at all, collected or planned: its pages are voiced by
   * local news (or search) alone, and its score begins where those figures begin.
   */
  attentionOnly: boolean;
  /**
   * News was collected for the city and a checked sample found too few stories about the city
   * itself (cities.json voices.news.gate, the about_city check, with a measured share). Nothing
   * is drawn from it; the page says so once and links to the limits page.
   */
  newsNotAboutCity: boolean;
  /**
   * News was collected for the city and a check other than the about-the-city one failed on a
   * measured result: fewer outlets than the gate asks for in some month (`outlets`), or fewer
   * labeled stories in a typical month (`stories`, the gate's `items` check). Nothing is drawn from
   * it. The status page marks it hidden by a failed check, and the city's own pages say which.
   */
  newsThin?: { outlets: boolean; stories: boolean };
  /**
   * News was collected and no check has failed on a measured result: the checks it has not passed
   * have not been run yet (cities.json voices.news.gate, failed checks with nothing measured).
   * The status page calls this, and only this, a check still open for news.
   */
  newsCheckOpen: boolean;
}

interface RawGate {
  passes: boolean;
  checks: { id: string; passes: boolean; rule: string }[];
}
interface RawValue {
  period: string;
  period_end: string;
  value: number | null;
}
interface RawOfficial {
  published: boolean;
  gate: RawGate;
  indicator: {
    id: string;
    name: string;
    short_title: string;
    unit: string;
    unit_short: string;
    worse_when: WorseWhen;
    frequency: Frequency;
    window_months?: number | null;
    status: string;
    construction: string;
    caveats: string;
  };
  area: { name: string; scope?: string };
  // Contract 1.2 stores the license as an object and adds the credit line. 1.1 stored a plain string.
  source: { publisher: string; links: string[]; license: string | { name: string; url?: string | null } | null; attribution?: string | null };
  breaks: { start: string; end: string | null; note: string; kind?: string }[] | null;
  freshness?: { stale: boolean };
  release_lag_months?: number | null;
  components: {
    id: string;
    name: string | null;
    values: RawValue[];
    facts?: {
      latest?: { period: string; value: number };
      year_ago?: { period: string; value: number } | null;
      rate_12m?: number | null;
      rate_12m_year_ago?: number | null;
    };
  }[];
  backup?: { indicator: { short_title: string } } | null;
}
interface RawFacts {
  latest?: { month: string; value: number };
  mean_latest_12m?: number | null;
  mean_prior_12m?: number | null;
}
interface RawNews {
  gate: RawGate;
  panel: { outlets: { id?: string; name: string; domain: string }[]; note?: string };
  months: string[];
  n_outlets?: number[];
  categories: Record<string, { published: boolean; validation: { passes: boolean; kappa: number | null; kappa_retest?: number | null }; share: (number | null)[]; facts?: RawFacts }>;
}
interface RawSearch {
  area?: { name: string };
  /** Where the area's series begins: the first month Google has any reading for it (contract 1.7). */
  method?: { start?: { month: string | null } };
  gate: RawGate;
  months: string[];
  categories: Record<string, { published: boolean; gate: RawGate; terms: string[]; sparse: boolean; share: (number | null)[]; facts?: RawFacts }>;
}
interface RawPair {
  published: boolean;
  excluded: string | null;
  frequency?: Frequency;
  n?: number;
  first?: string;
  last?: string;
  r?: number | null;
  r_ci_low?: number | null;
  r_ci_high?: number | null;
  band?: Band | null;
  band_reason?: string | null;
  single_form?: boolean;
  reliability?: number | null;
  reliability_class?: string | null;
  rank?: { position: number | null; of: number } | null;
  gap_test?: { tested: boolean; why_not: string | null; flagged: boolean; runs_found: number | null } | null;
}
interface RawAlignment {
  cities: Record<string, Record<string, Partial<Record<Pairing, RawPair>>>>;
  city_level: Record<string, Partial<Record<'news' | 'search', { published: boolean; n_pairs: number; r_mean: number | null; r_ci_low: number | null; r_ci_high: number | null; band: Band | null }>>>;
}
const PAIRINGS: Pairing[] = ['news', 'search', 'news_search'];

function pairsOf(al: RawAlignment | undefined, cityId: string, issueId: string): PairVM[] {
  const byPair = al?.cities[cityId]?.[issueId];
  if (!byPair) return [];
  return PAIRINGS.flatMap((pairing): PairVM[] => {
    const p = byPair[pairing];
    if (!p) return [];
    const base = `alignment.json#/cities/${cityId}/${issueId}/${pairing}`;
    const fact = (key: keyof RawPair, v: unknown): Fact | undefined => (typeof v === 'number' ? { v, ptr: `${base}/${String(key)}` } : undefined);
    const text = (key: string, v: unknown): Text | undefined => (typeof v === 'string' && v ? { text: v, ptr: `${base}/${key}` } : undefined);
    const g = p.gap_test;
    return [
      {
        pairing,
        published: p.published,
        excluded: text('excluded', p.excluded),
        band: p.band ?? undefined,
        bandReason: text('band_reason', p.band_reason),
        r: fact('r', p.r),
        lo: fact('r_ci_low', p.r_ci_low),
        hi: fact('r_ci_high', p.r_ci_high),
        n: fact('n', p.n),
        first: text('first', p.first),
        last: text('last', p.last),
        frequency: p.frequency ?? 'M',
        reliability: fact('reliability', p.reliability),
        reliabilityClass: p.reliability_class ?? undefined,
        singleForm: !!p.single_form,
        rank:
          p.rank && typeof p.rank.position === 'number'
            ? { position: { v: p.rank.position, ptr: `${base}/rank/position` }, of: { v: p.rank.of, ptr: `${base}/rank/of` } }
            : undefined,
        gapTest: g
          ? {
              tested: g.tested,
              flagged: g.flagged,
              runsFound: typeof g.runs_found === 'number' ? { v: g.runs_found, ptr: `${base}/gap_test/runs_found` } : undefined,
              whyNot: text('gap_test/why_not', g.why_not),
            }
          : undefined,
      },
    ];
  });
}

function cityLevelOf(al: RawAlignment | undefined, cityId: string): CityLevelVM[] {
  const lv = al?.city_level[cityId];
  if (!lv) return [];
  return (['news', 'search'] as const).flatMap((voice): CityLevelVM[] => {
    const x = lv[voice];
    if (!x?.published || x.r_mean == null || x.r_ci_low == null || x.r_ci_high == null || !x.band) return [];
    const base = `alignment.json#/city_level/${cityId}/${voice}`;
    return [{ voice, nPairs: { v: x.n_pairs, ptr: `${base}/n_pairs` }, r: { v: x.r_mean, ptr: `${base}/r_mean` }, lo: { v: x.r_ci_low, ptr: `${base}/r_ci_low` }, hi: { v: x.r_ci_high, ptr: `${base}/r_ci_high` }, band: x.band }];
  });
}

interface RawGaps {
  status: string;
  method: { summary: string };
  gaps: { issue: string; voice: 'news' | 'search'; start: string; end: string; months: number; official_direction: string; attention_direction: string }[];
  observations?: { issue: string; voice: 'news' | 'search'; start: string; end: string; official_direction: 'worsening' | 'improving'; attention_direction: 'rising' | 'falling'; confirmed: boolean }[];
}
interface RawCities {
  gates_frozen: boolean;
  cities: { id: string; name: string; name_local?: string | null; country: { name: string }; coordinates: { lat: number; lon: number }; voices: Record<'official' | 'news' | 'search', { area: string | null; gate?: { passes: boolean; checks: { id: string; passes: boolean; rule: string; measured?: unknown }[] } }> }[];
}
interface RawMethods {
  issues: { id: string; name: string; voices?: string[] }[];
  gates?: { news?: { frozen?: boolean } };
}
/** validation/<city>.json, as far as the pages read it: whether each issue's line holds up on the outlets present in nearly every month, and whether any story could be matched to a section of its publisher. */
interface RawValidation {
  sample?: { n_items?: number; by_outlet?: Record<string, number> | null } | null;
  consistency?: {
    by_language?: Record<string, { n_items?: number; decides?: boolean }> | null;
    stable_panel?: { issues?: Record<string, { agrees?: boolean; rolling_corr?: number | null; same_direction?: boolean | null }> } | null;
  };
  reference_sections?: { n_with_section?: number } | null;
}

const PER_YEAR: Record<Frequency, number> = { M: 12, Q: 4, A: 1 };
const failedChecks = (gate: RawGate | undefined, base: string): FailedCheck[] =>
  (gate?.checks ?? []).flatMap((c, i) => (c.passes ? [] : [{ text: c.rule, ptr: `${base}/checks/${i}/rule` }]));

function official(city: string, issue: string): { vm?: OfficialVM; missing?: IssueVM['officialMissing'] } {
  const file = `official/${city}/${issue}.json`;
  const raw = readJson<RawOfficial>(file);
  if (!raw) return {};
  const ind = raw.indicator;
  const lic = raw.source.license;
  if (!raw.components.some((k) => k.values.length)) {
    return { missing: { title: { text: ind.short_title, ptr: `${file}#/indicator/short_title` }, why: { text: ind.caveats, ptr: `${file}#/indicator/caveats` } } };
  }
  const displayKind = ind.worse_when === 'faster' ? 'yoy' : 'level';
  // A value that already covers twelve months is used as published; averaging four overlapping
  // rolling years would describe about 21 months and call it a year (rescore 3).
  const windowed = ind.frequency !== 'A' && (ind.window_months ?? 0) >= 12;
  const smoothed = displayKind === 'level' && ind.frequency !== 'A' && !windowed;
  // A line is not drawn across a change of definition, method or area at a point: the first
  // figure after it starts the line again (rescore 3: Munich's line ran from 45 down to 10).
  // A change marked over a range of months starts the line again at its first month (rescore 4:
  // New York's air joined across one).
  const cutAt = (raw.breaks ?? []).filter((b) => CUTS.has(b.kind ?? 'series')).map((b) => breakMonth(b.start)).sort((a, b) => a - b);
  // A twelve-month average is made within the stretch between cuts only, so after a cut the bold
  // line starts again once enough months sit on the new side, never averaging both sides.
  const markCuts = (pts: Derived[]): Derived[] => {
    for (const c of cutAt) {
      const first = pts.find((p) => p.t >= c);
      if (first && pts[0] !== first) first.cut = true;
    }
    return pts;
  };
  const components = raw.components.map((k, ci): OfficialComponent => {
    const base = `${file}#/components/${ci}`;
    const obs: Obs[] = [];
    k.values.forEach((v, i) => {
      if (v.value === null) return;
      obs.push({ t: monthIndex(v.period_end.slice(0, 7)), v: v.value, ptr: `${base}/values/${i}/value`, period: v.period });
    });
    const display = displayKind === 'yoy' ? yearOnYear(obs) : identity(obs);
    const f = k.facts;
    return {
      id: k.id,
      name: k.name,
      nameT: k.name ? { text: k.name, ptr: `${base}/name` } : undefined,
      raw: obs,
      display: markCuts(display),
      trend: smoothed ? markCuts(meanBetweenCuts(obs, PER_YEAR[ind.frequency], cutAt)) : display,
      latest: f?.latest && { v: f.latest.value, ptr: `${base}/facts/latest/value`, period: { text: f.latest.period, ptr: `${base}/facts/latest/period` } },
      yearAgo: f?.year_ago ? { v: f.year_ago.value, ptr: `${base}/facts/year_ago/value` } : undefined,
      rate: typeof f?.rate_12m === 'number' ? { v: f.rate_12m, ptr: `${base}/facts/rate_12m` } : undefined,
      rateYearAgo: typeof f?.rate_12m_year_ago === 'number' ? { v: f.rate_12m_year_ago, ptr: `${base}/facts/rate_12m_year_ago` } : undefined,
    };
  });
  return {
    vm: {
      file,
      title: ind.short_title,
      fullName: ind.name,
      unit: ind.unit,
      unitShort: ind.unit_short,
      titleT: { text: ind.short_title, ptr: `${file}#/indicator/short_title` },
      fullNameT: { text: ind.name, ptr: `${file}#/indicator/name` },
      unitT: { text: ind.unit, ptr: `${file}#/indicator/unit` },
      unitShortT: { text: ind.unit_short, ptr: `${file}#/indicator/unit_short` },
      constructionT: { text: ind.construction, ptr: `${file}#/indicator/construction` },
      caveatsT: { text: ind.caveats, ptr: `${file}#/indicator/caveats` },
      publisherT: { text: raw.source.publisher, ptr: `${file}#/source/publisher` },
      areaT: { text: raw.area.name, ptr: `${file}#/area/name` },
      frequency: ind.frequency,
      worseWhen: ind.worse_when,
      indicatorId: ind.id,
      scope: raw.area.scope ?? 'city',
      lag: typeof raw.release_lag_months === 'number' ? { v: raw.release_lag_months, ptr: `${file}#/release_lag_months` } : undefined,
      displayKind,
      smoothed,
      windowed,
      components,
      published: raw.published,
      failed: failedChecks(raw.gate, `${file}#/gate`),
      stale: raw.freshness?.stale ?? false,
      area: raw.area.name,
      publisher: raw.source.publisher,
      links: raw.source.links,
      license: lic && typeof lic === 'object' ? lic.name : lic,
      licenseT: lic && typeof lic === 'object' ? { text: lic.name, ptr: `${file}#/source/license/name` } : undefined,
      licenseUrl: (lic && typeof lic === 'object' && lic.url) || undefined,
      creditT: raw.source.attribution
        ? { text: raw.source.attribution, ptr: `${file}#/source/attribution` }
        : { text: raw.source.publisher, ptr: `${file}#/source/publisher` },
      creditSet: !!raw.source.attribution,
      construction: ind.construction,
      caveats: ind.caveats,
      breaks: (raw.breaks ?? []).map((b, i) => ({
        ...b,
        kind: b.kind ?? 'series',
        t: breakMonth(b.start),
        endT: b.end ? breakEnd(b.end) : undefined,
        endText: b.end ? { text: b.end, ptr: `${file}#/breaks/${i}/end` } : undefined,
        startT: { text: b.start, ptr: `${file}#/breaks/${i}/start` },
        noteT: { text: b.note, ptr: `${file}#/breaks/${i}/note` },
      })),
      backupTitle: raw.backup ? { text: raw.backup.indicator.short_title, ptr: `${file}#/backup/indicator/short_title` } : undefined,
    },
  };
}

/** The first month a break applies to: "2024" is January 2024, "2024-Q2" is April, "2019-05" is May. */
/** The last month a break's end names: "2024" is December 2024, "2024-Q2" is June, "2024-05" is May. */
export function breakEnd(end: string): number {
  const [y, rest] = end.split('-');
  if (!rest) return monthIndex(`${y}-12`);
  const q = /^Q([1-4])$/.exec(rest);
  return q ? monthIndex(`${y}-${String(Number(q[1]) * 3).padStart(2, '0')}`) : monthIndex(`${y}-${rest}`);
}

export function breakMonth(start: string): number {
  const [y, rest] = start.split('-');
  if (!rest) return monthIndex(`${y}-01`);
  const q = /^Q([1-4])$/.exec(rest);
  return q ? monthIndex(`${y}-${String((Number(q[1]) - 1) * 3 + 1).padStart(2, '0')}`) : monthIndex(`${y}-${rest}`);
}

/**
 * `frozen`: this voice's checks are final. True for every voice once the gates are frozen; true for
 * news already where methods.json says the news checks are (gates.news.frozen).
 */
function attention(kind: 'news' | 'search', city: string, issue: string, frozen: boolean): AttentionVM | undefined {
  const file = `${kind}/${city}.json`;
  const raw = readJson<RawNews & RawSearch>(file);
  const cat = raw?.categories[issue];
  if (!raw || !cat) return undefined;
  const base = `${file}#/categories/${issue}`;
  const obs: Obs[] = [];
  raw.months.forEach((m, i) => {
    const v = cat.share[i];
    if (v === null || v === undefined) return;
    obs.push({ t: monthIndex(m), v, ptr: `${base}/share/${i}`, period: m });
  });
  const sound = kind === 'news' ? cat.validation.passes : !cat.sparse;
  // A check that is already decided, failed for the whole city (site.decidedChecks).
  const decided = raw.gate.checks.find((c) => !c.passes && site.decidedChecks.includes(c.id))?.id;
  // Until the publishing checks are frozen, a voice with sound data is drawn and marked as awaiting checks,
  // unless it fails a check that is already decided.
  const drawn = sound && (cat.published || (!frozen && !decided));
  const wideArea: Text | undefined = decided === 'area' && raw.area ? { text: raw.area.name, ptr: `${file}#/area/name` } : undefined;
  // The stable-panel check (gates.yml news.stable_panel): the line from every outlet and the line
  // from the outlets present in nearly every month have to agree, or the issue's line is hidden.
  const checked = kind === 'news' ? readJson<RawValidation>(`validation/${city}.json`) : undefined;
  const panel = checked?.consistency?.stable_panel?.issues?.[issue];
  const unsteady = kind === 'news' && sound && !cat.published && panel?.agrees === false;
  const whyKind: AttentionVM['whyKind'] = drawn
    ? undefined
    : decided === 'about_city' || decided === 'area'
      ? decided
      : unsteady
        ? 'steady'
        : sound
          ? 'checks'
          : kind === 'news'
            ? 'labels'
            : 'sparse';
  // The steady-outlets sentence says what the check found and no more: the two lines can be
  // nearly the same line and still fail on the latest year alone. It follows the Methods page's words.
  const WHY: Record<NonNullable<AttentionVM['whyKind']>, string> = {
    about_city: 'Too few of the stories collected here are about the city itself.',
    area: 'The search figures available here cover a wider area than the city.',
    steady: 'The line does not read the same when only the outlets present in nearly every month are counted.',
    checks: 'This voice has not passed the publishing checks for this city.',
    labels: 'The labels for this issue did not pass our agreement check here.',
    sparse: 'These terms read zero in more than one month in ten, counted from the month Google’s data for this area starts, so no line is drawn.',
  };
  const why = whyKind && WHY[whyKind];
  const gates = 'methods.json';
  const minCorr = factAt(gates, '/gates/news/stable_panel/min_rolling_corr');
  const corr = typeof panel?.rolling_corr === 'number' ? { v: panel.rolling_corr, ptr: `validation/${city}.json#/consistency/stable_panel/issues/${issue}/rolling_corr` } : undefined;
  const steady: AttentionVM['steady'] =
    whyKind === 'steady'
      ? {
          corr,
          minCorr,
          months: factAt(gates, '/gates/news/stable_panel/min_months_share'),
          close: !!corr && !!minCorr && corr.v >= minCorr.v,
          sameWay: panel?.same_direction === true,
        }
      : undefined;
  // The sample behind the agreement figures, by language group. It is given only where the
  // groups add up to the sample, so the page never states a total its parts do not make.
  const groups = Object.entries(checked?.consistency?.by_language ?? {})
    .flatMap(([lang, g]) => (typeof g.n_items === 'number' ? [{ lang, n: { v: g.n_items, ptr: `validation/${city}.json#/consistency/by_language/${lang}/n_items` }, decides: g.decides !== false }] : []))
    .sort((a, b) => Number(a.lang === 'other') - Number(b.lang === 'other') || b.n.v - a.n.v || a.lang.localeCompare(b.lang));
  const sampled = checked?.sample?.n_items;
  const sample: AttentionVM['sample'] =
    kind === 'news' && typeof sampled === 'number' && groups.length > 0 && groups.reduce((sum, g) => sum + g.n.v, 0) === sampled
      ? { total: { v: sampled, ptr: `validation/${city}.json#/sample/n_items` }, groups }
      : undefined;
  const reason = why && `Not shown. ${why}`;
  const f = cat.facts;
  const nOut = kind === 'news' ? raw.n_outlets : undefined;
  const outletsAt = (i: number) => ({ v: nOut![i], ptr: `${file}#/n_outlets/${i}`, month: { text: raw.months[i], ptr: `${file}#/months/${i}` } });
  return {
    kind,
    file,
    outlets: nOut && nOut.length === raw.months.length && nOut.length > 1 ? { first: outletsAt(0), latest: outletsAt(nOut.length - 1) } : undefined,
    published: cat.published,
    drawn,
    reason,
    why,
    whyKind,
    steady,
    cityWide: !drawn && !!decided,
    wideArea,
    decided: kind === 'news' && frozen,
    sections: kind === 'news' ? (checked?.reference_sections?.n_with_section ?? 0) > 0 : undefined,
    sample,
    failed: [...failedChecks(raw.gate, `${file}#/gate`), ...(kind === 'search' ? failedChecks(cat.gate, `${base}/gate`) : [])],
    raw: obs,
    trend: trailingMean(obs, 12),
    latest12:
      typeof f?.mean_latest_12m === 'number' && f.latest
        ? { v: f.mean_latest_12m, ptr: `${base}/facts/mean_latest_12m`, month: { text: f.latest.month, ptr: `${base}/facts/latest/month` } }
        : undefined,
    prior12: typeof f?.mean_prior_12m === 'number' ? { v: f.mean_prior_12m, ptr: `${base}/facts/mean_prior_12m` } : undefined,
    // Where a category was retested after the one allowed wording revision, the retest decides.
    kappa:
      kind !== 'news'
        ? undefined
        : typeof cat.validation.kappa_retest === 'number'
          ? { v: cat.validation.kappa_retest, ptr: `${base}/validation/kappa_retest` }
          : typeof cat.validation.kappa === 'number'
            ? { v: cat.validation.kappa, ptr: `${base}/validation/kappa` }
            : undefined,
    terms: kind === 'search' ? cat.terms : undefined,
  };
}

let cache: CityVM[] | undefined;

export function loadCities(): CityVM[] {
  if (cache) return cache;
  const raw = readJson<RawCities>('cities.json');
  const methods = readJson<RawMethods>('methods.json');
  const status = readJson<{ as_of: string }>('status.json');
  if (!raw || !methods) return (cache = []);
  const t0 = monthIndex(site.scoreWindowStart);
  const al = readJson<RawAlignment>('alignment.json');
  // The checks on news are final before the rest are (methods.json gates.news.frozen): a news
  // line that is not published is hidden now, as every failing voice is once all gates are frozen.
  const newsFrozen = raw.gates_frozen || methods.gates?.news?.frozen === true;
  cache = raw.cities.map((c, i): CityVM => {
    const gaps = readJson<RawGaps>(`gaps/${c.id}.json`);
    const vms = methods.issues.map((iss): IssueVM => {
      const o = official(c.id, iss.id);
      const issueGaps: GapVM[] = [];
      gaps?.gaps.forEach((g, gi) => {
        if (g.issue !== iss.id || monthIndex(g.end) < t0) return;
        const base = `gaps/${c.id}.json#/gaps/${gi}`;
        issueGaps.push({
          voice: g.voice,
          start: Math.max(t0, monthIndex(g.start)),
          end: monthIndex(g.end),
          startText: { text: g.start, ptr: `${base}/start` },
          endText: { text: g.end, ptr: `${base}/end` },
          months: { v: g.months, ptr: `${base}/months` },
          officialDirection: g.official_direction,
          attentionDirection: g.attention_direction,
        });
      });
      const shownOfficial = o.vm && (o.vm.published || !raw.gates_frozen) ? o.vm : undefined;
      const news = attention('news', c.id, iss.id, newsFrozen);
      const search = attention('search', c.id, iss.id, raw.gates_frozen);
      const drawnVoice = { news: news?.drawn, search: search?.drawn };
      const observations: ObservationVM[] = [];
      gaps?.observations?.forEach((g, gi) => {
        // Only a stretch the page draws: both lines on it, and ending inside the score's months.
        if (g.issue !== iss.id || !shownOfficial || !drawnVoice[g.voice] || monthIndex(g.end) < t0) return;
        const base = `gaps/${c.id}.json#/observations/${gi}`;
        observations.push({
          voice: g.voice,
          start: monthIndex(g.start),
          end: monthIndex(g.end),
          startText: { text: g.start, ptr: `${base}/start` },
          endText: { text: g.end, ptr: `${base}/end` },
          officialDirection: g.official_direction,
          attentionDirection: g.attention_direction,
          confirmed: g.confirmed,
        });
      });
      observations.sort((a, b) => b.end - a.end || (a.voice < b.voice ? -1 : 1));
      return {
        id: iss.id,
        name: iss.name,
        about: issueAbout[iss.id] ?? iss.name.toLowerCase(),
        official: shownOfficial,
        officialMissing: o.missing,
        officialHidden: o.vm && !shownOfficial ? (o.vm.stale ? 'late' : 'failed') : undefined,
        measured: (iss.voices ?? ['official']).includes('official'),
        news,
        search,
        gaps: issueGaps,
        observations,
        pairs: pairsOf(al, c.id, iss.id),
      };
    });
    const ends = vms.flatMap((v) => [
      ...(v.official?.components.flatMap((k) => k.trend.slice(-1).map((p) => p.t)) ?? []),
      ...(v.news?.trend.slice(-1).map((p) => p.t) ?? []),
      ...(v.search?.trend.slice(-1).map((p) => p.t) ?? []),
    ]);
    const news = readJson<RawNews>(`news/${c.id}.json`);
    // With no official figures, the score begins at the first month of the voices it does draw
    // (news begins in 2020), so no stave is half empty.
    const attentionOnly = !vms.some((v) => v.official || v.officialMissing);
    const heardFrom = vms.flatMap((v) => [v.news, v.search].flatMap((a) => (a?.drawn && a.raw.length ? [a.raw[0].t] : [])));
    const cityT0 = attentionOnly && heardFrom.length ? Math.max(t0, Math.min(...heardFrom)) : t0;
    const aboutCity = c.voices.news.gate?.checks.find((k) => k.id === 'about_city');
    const newsDrawn = vms.some((v) => v.news?.drawn);
    const newsNotAboutCity = !!aboutCity && !aboutCity.passes && typeof aboutCity.measured === 'number' && !newsDrawn;
    // The news checks that failed on a result, as opposed to those not run yet.
    const newsFailedOn = (c.voices.news.gate?.checks ?? []).filter((k) => !k.passes && k.measured !== null && k.measured !== undefined);
    const area = (voice: 'official' | 'news' | 'search'): Text | undefined => {
      const text = c.voices[voice].area;
      return text ? { text, ptr: `cities.json#/cities/${i}/voices/${voice}/area` } : undefined;
    };
    return {
      id: c.id,
      name: c.name,
      nameLocal: c.name_local && c.name_local !== c.name ? { text: c.name_local, ptr: `cities.json#/cities/${i}/name_local` } : undefined,
      country: c.country.name,
      lat: { v: c.coordinates.lat, ptr: `cities.json#/cities/${i}/coordinates/lat` },
      lon: { v: c.coordinates.lon, ptr: `cities.json#/cities/${i}/coordinates/lon` },
      areas: { official: area('official'), news: area('news'), search: area('search') },
      searchStart: searchStartOf(c.id),
      issues: vms,
      t0: cityT0,
      t1: Math.max(...ends),
      outlets: news?.panel.outlets ?? [],
      panelNote: news?.panel.note,
      gatesFrozen: raw.gates_frozen,
      listed: !raw.gates_frozen || vms.some((v) => v.official || v.news?.drawn || v.search?.drawn),
      gapsProvisional: gaps?.status === 'provisional',
      gapsSummary: gaps?.method.summary,
      gapRule: gaps && gaps.status !== 'provisional' && gaps.method.summary ? { text: gaps.method.summary, ptr: `gaps/${c.id}.json#/method/summary` } : undefined,
      cityLevel: cityLevelOf(al, c.id),
      asOf: status?.as_of ?? '',
      attentionOnly,
      newsNotAboutCity,
      newsThin:
        !newsNotAboutCity && !newsDrawn && newsFailedOn.length > 0
          ? { outlets: newsFailedOn.some((k) => k.id === 'outlets'), stories: newsFailedOn.some((k) => k.id === 'items') }
          : undefined,
      newsCheckOpen: (() => {
        const failed = (c.voices.news.gate?.checks ?? []).filter((k) => !k.passes);
        return failed.length > 0 && failed.every((k) => k.measured === null || k.measured === undefined);
      })(),
    };
  });
  return cache;
}

/**
 * The panel's outlets with no story in the checked sample (validation file sample.by_outlet), by
 * name with its pointer. The about-the-city check and the label check read only sampled stories,
 * so they do not cover these outlets; the city's pages say so (number audit F2: no page from
 * kens5.com or four Melbourne outlets could be read). The file holds each outlet's count and not
 * the reason an outlet has none, so the pages give the count's meaning and no cause. Empty where
 * the file does not list outlets.
 */
export function unsampledOutlets(city: string): Text[] {
  const file = `news/${city}.json`;
  const raw = readJson<RawNews>(file);
  const byOutlet = readJson<RawValidation>(`validation/${city}.json`)?.sample?.by_outlet;
  if (!raw || !byOutlet) return [];
  return raw.panel.outlets.flatMap((o, i) => (o.id && !(byOutlet[o.id] > 0) ? [{ text: o.name, ptr: `${file}#/panel/outlets/${i}/name` }] : []));
}

/** The month a city's search series begins, as words ("July 2016"), traced to its search file. */
function searchStartOf(city: string): CityVM['searchStart'] {
  const file = `search/${city}.json`;
  const month = readJson<RawSearch>(file)?.method?.start?.month;
  return month ? { text: periodLabel(month), ptr: `${file}#/method/start/month`, t: monthIndex(month) } : undefined;
}

/**
 * What a page may say about where a city's search begins. `first` is the first month the search
 * line on that page has a figure. A page says the line starts in a month only when it does:
 *
 * - `line`: the line on the page starts in the start month ("The search line starts in July 2016").
 * - `before`: Google's data starts before the score does (January 2015 for most cities), so the
 *   line starts with the score and the page says only where the data starts.
 * - `data`: the start month is inside the score but the first figure comes later (a share needs
 *   the reference set to read above zero), so again only the month the data starts is given.
 */
export function searchStartSays(city: Pick<CityVM, 'searchStart' | 't0'>, first: number | undefined): 'line' | 'before' | 'data' | undefined {
  const start = city.searchStart;
  if (!start) return undefined;
  if (start.t < city.t0) return 'before';
  return first === start.t ? 'line' : 'data';
}

let statusCache: { cities: Record<string, { search?: { published: boolean; failed_checks: string[] } }> } | undefined;
/**
 * Why a city's search voice is not shown, where status.json says it was collected and failed a
 * check: `area` (the only figures cover a wider area) or `sparse` (every set read zero too often,
 * counted from the month Google's data for the area starts).
 * The city page says so instead of "No search figures yet" (rescore of PR 64, 2026-12-13).
 */
export function searchHiddenBy(city: string): 'area' | 'sparse' | 'other' | undefined {
  statusCache ??= readJson('status.json');
  const s = statusCache?.cities?.[city]?.search;
  if (!s || s.published) return undefined;
  return s.failed_checks.includes('area') ? 'area' : s.failed_checks.includes('sparse') ? 'sparse' : s.failed_checks.length ? 'other' : undefined;
}

/** The cities that get pages (see `CityVM.listed`). Every page, list and file that names cities reads this. */
export const listedCities = (): CityVM[] => loadCities().filter((c) => c.listed);

/* ---------- What the pages about the site read: methods, status, files ---------- */

const at = (obj: unknown, pointer: string): unknown =>
  pointer
    .split('/')
    .slice(1)
    .reduce<unknown>((o, k) => (o && typeof o === 'object' ? (o as Record<string, unknown>)[k.replace(/~1/g, '/').replace(/~0/g, '~')] : undefined), obj);
/** A stored number at `file#pointer`, with its pointer, or nothing where the file has none. */
export function factAt(file: string, pointer: string): Fact | undefined {
  const v = at(readJson(file), pointer);
  return typeof v === 'number' ? { v, ptr: `${file}#${pointer}` } : undefined;
}
/** A stored string at `file#pointer`, with its pointer, or nothing where the file has none. */
export function textAt(file: string, pointer: string): Text | undefined {
  const v = at(readJson(file), pointer);
  return typeof v === 'string' && v ? { text: v, ptr: `${file}#${pointer}` } : undefined;
}

export interface CoderVM {
  role: Text;
  name: Text;
  version?: Text;
  reads?: Text;
}
export interface MethodsVM {
  gatesFrozen: boolean;
  /** The checks on news are final, ahead of the rest (methods.json gates.news.frozen). */
  newsFrozen: boolean;
  official: { years?: Fact; grace?: Fact };
  news: { since?: Text; outlets?: Fact; items?: Fact; aboutCity?: Fact; kappa?: Fact; stableMonths?: Fact; stableCorr?: Fact };
  /** What the news pull tried, checked and publishes (methods.json news_pull, contract 1.6). */
  newsPull?: { labeled?: Fact; checked?: Fact; passing?: Fact; published?: Fact };
  search: { zeroShare?: Fact; minMonths?: Fact; scopes: Text[] };
  alignment: { periods?: Fact; summary?: Text; caution?: Text; interval?: Text; bands?: Text; reliability?: Text; ranks?: Text; cityLevel?: Text; computed?: Fact; committed?: Text };
  /** The gap rule as the gaps files state it. `provisional` while any city's gap bands are still the study's. */
  gaps: { provisional: boolean; rule?: Text; caution?: Text; history?: Text; tested?: Fact; flagged?: Fact };
  study: {
    title?: Text;
    repository?: string;
    news?: { est: Fact; lo: Fact; hi: Fact; pairs?: Fact };
    search?: { est: Fact; lo: Fact; hi: Fact; pairs?: Fact };
    fp?: { trials: Fact; wrong: Fact; nominal?: Fact };
  };
  /** Per city with a validation file: which models labelled the news and what the agreement figure measures. */
  validation: { city: string; what?: Text; note?: Text; kappa?: Fact; coders: CoderVM[] }[];
}

export function loadMethods(): MethodsVM {
  const m = 'methods.json';
  const g = '/gates';
  const pooled = (voice: string) => {
    const b = `/study/pooled/${voice}/h1`;
    const est = factAt(m, `${b}/est`);
    const lo = factAt(m, `${b}/ci_low`);
    const hi = factAt(m, `${b}/ci_high`);
    return est && lo && hi ? { est, lo, hi, pairs: factAt(m, `${b}/n_pairs`) } : undefined;
  };
  const scopes = (at(readJson(m), `${g}/search/area_scopes_that_match`) as string[] | undefined) ?? [];
  const fpTrials = factAt(m, '/study/false_positive_check/trials');
  const fpWrong = factAt(m, '/study/false_positive_check/intervals_that_wrongly_excluded_zero');
  const validation = loadCities().flatMap((c) => {
    const file = `validation/${c.id}.json`;
    const raw = readJson<{ coders?: { role: string; model_details?: { listed_name?: string; version?: string }; model: string; reads?: string }[] }>(file);
    if (!raw) return [];
    return [
      {
        city: c.name,
        what: textAt(file, '/what_this_measures'),
        note: textAt(file, '/note'),
        kappa: factAt(file, '/overall/kappa'),
        coders: (raw.coders ?? []).map((k, i) => ({
          role: { text: k.role, ptr: `${file}#/coders/${i}/role` },
          name: k.model_details?.listed_name ? { text: k.model_details.listed_name, ptr: `${file}#/coders/${i}/model_details/listed_name` } : { text: k.model, ptr: `${file}#/coders/${i}/model` },
          version: k.model_details?.version ? { text: k.model_details.version, ptr: `${file}#/coders/${i}/model_details/version` } : undefined,
          reads: textAt(file, `/coders/${i}/reads`),
        })),
      },
    ];
  });
  const gapFiles = loadCities()
    .map((c) => `gaps/${c.id}.json`)
    .filter((file) => readJson(file));
  const gapFile = gapFiles[0];
  const pull = '/news_pull';
  return {
    gatesFrozen: Boolean(at(readJson(m), '/gates_frozen')),
    newsFrozen: Boolean(at(readJson(m), '/gates_frozen')) || at(readJson(m), `${g}/news/frozen`) === true,
    newsPull: at(readJson(m), pull)
      ? { labeled: factAt(m, `${pull}/cities_labeled`), checked: factAt(m, `${pull}/cities_checked`), passing: factAt(m, `${pull}/cities_passing_about_city`), published: factAt(m, `${pull}/cities_published`) }
      : undefined,
    official: { years: factAt(m, `${g}/official/min_history_years`), grace: factAt(m, `${g}/official/stale_grace_months`) },
    news: {
      since: textAt(m, `${g}/news/outlets_since`),
      outlets: factAt(m, `${g}/news/min_outlets_every_month`),
      items: factAt(m, `${g}/news/min_median_items_per_month`),
      aboutCity: factAt(m, `${g}/news/min_share_about_city`),
      kappa: factAt(m, `${g}/news/min_kappa`),
      stableMonths: factAt(m, `${g}/news/stable_panel/min_months_share`),
      stableCorr: factAt(m, `${g}/news/stable_panel/min_rolling_corr`),
    },
    search: { zeroShare: factAt(m, `${g}/search/max_zero_month_share`), minMonths: factAt(m, `${g}/search/min_months_from_start`), scopes: scopes.map((s, i) => ({ text: s, ptr: `${m}#${g}/search/area_scopes_that_match/${i}` })) },
    alignment: { periods: factAt(m, `${g}/alignment/min_matched_periods`), summary: textAt('alignment.json', '/method/summary'), caution: textAt('alignment.json', '/method/interval_caution'),
      interval: textAt('alignment.json', '/method/interval'),
      bands: textAt('alignment.json', '/method/bands'),
      reliability: textAt('alignment.json', '/method/reliability'),
      ranks: textAt('alignment.json', '/method/ranks'),
      cityLevel: textAt('alignment.json', '/method/city_level'),
      computed: factAt('alignment.json', '/method/pairs_computed'),
      committed: textAt('alignment.json', '/method/thresholds_committed'),
    },
    gaps: {
      provisional: gapFiles.some((file) => at(readJson(file), '/status') === 'provisional'),
      rule: gapFile ? textAt(gapFile, '/method/summary') : undefined,
      caution: gapFile ? textAt(gapFile, '/method/caution') : undefined,
      history: gapFile ? textAt(gapFile, '/method/history') : undefined,
      tested: gapFile ? factAt(gapFile, '/method/pairs_tested') : undefined,
      flagged: gapFile ? factAt(gapFile, '/method/pairs_flagged') : undefined,
    },
    study: {
      title: textAt(m, '/study/title'),
      repository: textAt(m, '/study/repository')?.text,
      news: pooled('news'),
      search: pooled('search'),
      fp: fpTrials && fpWrong ? { trials: fpTrials, wrong: fpWrong, nominal: factAt(m, '/study/false_positive_check/nominal_rate') } : undefined,
    },
    validation,
  };
}

export interface StatusCell {
  issue: string;
  published: boolean;
  stale: boolean;
  /** The ids of the checks that did not pass. */
  failed: string[];
  last?: Text;
  expected?: Text;
}
export interface StatusVM {
  asOf?: Text;
  dataVersion?: Text;
  gatesFrozen: boolean;
  cities: { city: CityVM; official: StatusCell[]; news?: StatusCell; search?: StatusCell }[];
  /**
   * Cities in cities.json with no page: once the gates are frozen, a city whose every voice is
   * hidden or past its expected update has none. Status still names them and lists their late
   * series (number audit F7, 2026-12-13).
   */
  unlisted: { city: CityVM; official: StatusCell[]; news?: StatusCell; search?: StatusCell }[];
  /** The monthly refresh (contract 1.4): its last run, and when each voice was last brought up to date. */
  refresh?: { lastRun?: Text; voices: { voice: string; lastUpdated?: Text }[] };
}

interface RawFresh {
  last_period_end?: string;
  last_month?: string;
  expected_next_by?: string;
  stale?: boolean;
}
interface RawStatusVoice {
  published: boolean;
  failed_checks: string[];
  freshness?: RawFresh;
}

/** status.json: which voices are published for each city, which checks failed, and which series are past their expected update. */
export function loadStatus(): StatusVM {
  const f = 'status.json';
  const raw = readJson<{ gates_frozen: boolean; cities: Record<string, { official?: Record<string, RawStatusVoice>; news?: RawStatusVoice; search?: RawStatusVoice }>; refresh?: { voices?: Record<string, unknown> } }>(f);
  const cell = (r: RawStatusVoice, issue: string, base: string): StatusCell => {
    const lastKey = r.freshness?.last_period_end !== undefined ? 'last_period_end' : 'last_month';
    return {
      issue,
      published: r.published,
      stale: !!r.freshness?.stale,
      failed: r.failed_checks,
      last: textAt(f, `${base}/freshness/${lastKey}`),
      expected: textAt(f, `${base}/freshness/expected_next_by`),
    };
  };
  const row = (city: CityVM) => {
    const s = raw?.cities[city.id];
    const b = `/cities/${city.id}`;
    return {
      city,
      official: Object.entries(s?.official ?? {}).map(([issue, r]) => cell(r, issue, `${b}/official/${issue}`)),
      news: s?.news && cell(s.news, 'news', `${b}/news`),
      search: s?.search && cell(s.search, 'search', `${b}/search`),
    };
  };
  return {
    asOf: textAt(f, '/as_of'),
    dataVersion: textAt(f, '/data_version'),
    gatesFrozen: !!raw?.gates_frozen,
    refresh: raw?.refresh
      ? {
          lastRun: textAt(f, '/refresh/last_run'),
          voices: ['official', 'news', 'search']
            .filter((v) => raw.refresh?.voices && v in raw.refresh.voices)
            .map((voice) => ({ voice, lastUpdated: textAt(f, `/refresh/voices/${voice}/last_updated`) })),
        }
      : undefined,
    cities: listedCities().map(row),
    unlisted: loadCities()
      .filter((c) => !c.listed)
      .map(row),
  };
}

export interface ManifestVM {
  dataVersion?: Text;
  asOf?: Text;
  contract?: Text;
  pipeline?: Text;
  /** Every file under v3/data the manifest lists, with its size in bytes. */
  files: { path: string; bytes: Fact }[];
}

export function loadManifest(): ManifestVM {
  const f = 'manifest.json';
  const raw = readJson<{ files?: Record<string, { bytes: number }> }>(f);
  return {
    dataVersion: textAt(f, '/data_version'),
    asOf: textAt(f, '/as_of'),
    contract: textAt(f, '/contract_version'),
    pipeline: textAt(f, '/pipeline_version'),
    files: Object.entries(raw?.files ?? {}).map(([path, x]) => ({ path, bytes: { v: x.bytes, ptr: `${f}#/files/${path.replace(/~/g, '~0').replace(/\//g, '~1')}/bytes` } })),
  };
}
