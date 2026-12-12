// One finding per city, picked by rule and written by template (BRIEF.md rule 1).
// The rule: among the city's gaps (a run of months in which the official figure and
// an attention voice moved in opposite directions), take the longest; if two are as
// long, the one that ended most recently. A city with no gap leads with the issue where a
// shown voice most clearly moved with the official figure (alignment.json), and failing that
// with the issue whose official line has the most figures to draw. A city with no official line
// to draw leads with the issue its local news (failing that, search) covered most over the
// latest twelve months. Nothing here is chosen by hand or by a model.
import type { CityVM, GapVM, IssueVM } from './data';
import { clearness, shownPairs } from './alignment';
import { officialFigures, scoreVoices } from './score';
import { period, type Part } from './sentence';

export interface Finding {
  city: CityVM;
  issue: IssueVM;
  gap?: GapVM;
}

export function findingFor(city: CityVM): Finding | undefined {
  let best: { issue: IssueVM; gap: GapVM } | undefined;
  for (const issue of city.issues) {
    if (!issue.official) continue;
    for (const gap of issue.gaps) {
      if (!issue[gap.voice]?.drawn) continue;
      if (!best || gap.months.v > best.gap.months.v || (gap.months.v === best.gap.months.v && gap.end > best.gap.end)) best = { issue, gap };
    }
  }
  if (best) return { city, ...best };
  // No gap: the issue where a voice shown on the page most clearly moved with the official
  // figure, read off the likely range (lib/alignment.ts clearness: how far it sits from zero);
  // the first in the issue list's order on a tie. Only a published pair whose attention voices
  // are drawn counts, and only when the official line has figures to draw.
  let clearest: IssueVM | undefined;
  let far = 0;
  for (const issue of city.issues) {
    if (officialFigures(issue, city.t0, city.t1) === 0) continue;
    for (const p of shownPairs(issue)) {
      if (p.pairing === 'news_search' || !issue[p.pairing]?.drawn) continue;
      const c = clearness(p);
      if (c > far) {
        far = c;
        clearest = issue;
      }
    }
  }
  if (clearest) return { city, issue: clearest };
  // Otherwise the issue whose official line has the most figures to draw, the first of them in
  // the issue list's order. A city with no line to draw has no finding.
  let lead: IssueVM | undefined;
  let most = 0;
  for (const issue of city.issues) {
    const n = officialFigures(issue, city.t0, city.t1);
    if (n > most) {
      most = n;
      lead = issue;
    }
  }
  if (lead) return { city, issue: lead };
  // No official line to draw (a city shown for its news alone): the issue the drawn voice gave
  // the largest share to over the latest twelve months, the first in the issue list's order on
  // a tie. News is asked first; search only where no news line is drawn.
  for (const kind of ['news', 'search'] as const) {
    let heard: IssueVM | undefined;
    let share = 0;
    for (const issue of city.issues) {
      const a = issue[kind];
      if (!a?.drawn || !a.latest12 || !scoreVoices(issue, city.t0, city.t1).some((v) => v.id === kind)) continue;
      if (a.latest12.v > share) {
        share = a.latest12.v;
        heard = issue;
      }
    }
    if (heard) return { city, issue: heard };
  }
  return undefined;
}

/** The pieces of the sentence, kept apart so the page can set each voice's words in its own line style. */
export interface FindingWords {
  /** "In London," */
  where: string;
  /** "the official figure on housing" */
  official: string;
  /** "got worse" */
  officialMoved: string;
  /** "for", 12, "months" */
  months: Part;
  /** "news about it" */
  attention: string;
  /** "fell" */
  attentionMoved: string;
  voice: 'news' | 'search';
  /** "August 2023 to July 2024" */
  when: Part[];
}

/** A gap in words. It says what moved and never why. */
export function findingWords(f: Finding): FindingWords | undefined {
  const g = f.gap;
  if (!g) return undefined;
  return {
    where: `In ${f.city.name},`,
    official: `the official figure on ${f.issue.about}`,
    officialMoved: g.officialDirection === 'worsening' ? 'got worse' : 'got better',
    months: { v: g.months.v, from: [g.months.ptr], derive: 'identity', decimals: 0 },
    attention: g.voice === 'news' ? 'news about it' : 'searches about it',
    attentionMoved: g.attentionDirection === 'rising' ? 'rose' : 'fell',
    voice: g.voice,
    when: [period(g.startText), ' to ', period(g.endText)],
  };
}

/**
 * A city's second finding, for the front door that turns through findings: its longest gap
 * in which the official figure moved the other way from its first finding (most recent on
 * a tie). So a city whose longest gap is "got better while attention rose" also shows its
 * longest "got worse while attention fell", if it has one. Picked by this rule only.
 */
export function secondFindingFor(city: CityVM): Finding | undefined {
  const first = findingFor(city);
  if (!first?.gap) return undefined;
  let best: { issue: IssueVM; gap: GapVM } | undefined;
  for (const issue of city.issues) {
    if (!issue.official) continue;
    for (const gap of issue.gaps) {
      if (!issue[gap.voice]?.drawn || gap.officialDirection === first.gap.officialDirection) continue;
      if (!best || gap.months.v > best.gap.months.v || (gap.months.v === best.gap.months.v && gap.end > best.gap.end)) best = { issue, gap };
    }
  }
  return best && { city, ...best };
}

/** Cities that have a finding with a gap, in the order of the data file. */
export const featured = (cities: CityVM[]): Finding[] => cities.flatMap((c) => findingFor(c) ?? []).filter((f) => f.gap);

/** Every city's first finding, then every city's second, so turning through them changes city each time. */
export const featuredAll = (cities: CityVM[]): Finding[] => [...featured(cities), ...cities.flatMap((c) => secondFindingFor(c) ?? [])];
