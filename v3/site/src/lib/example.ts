// The one example the pages about the site draw from: the first city, in the order the city
// index lists them, whose lead issue (lib/finding.ts) has a single official series and draws the
// most voices. Picked by rule, never by hand, so it follows the data.
import { listedCities, type CityVM, type IssueVM } from './data';
import { findingFor, type Finding } from './finding';
import { scoreVoices } from './score';

let cache: { city: CityVM; issue: IssueVM; finding: Finding } | null | undefined;

export function example(): { city: CityVM; issue: IssueVM; finding: Finding } | undefined {
  if (cache !== undefined) return cache ?? undefined;
  const pick = listedCities()
    .map((c) => ({ c, f: findingFor(c) }))
    .filter((x) => x.f?.issue.official && x.f.issue.official.components.length === 1)
    .map((x) => ({ ...x, n: scoreVoices(x.f!.issue, x.c.t0, x.c.t1).length + (x.f!.gap ? 1 : 0) }))
    .sort((a, b) => b.n - a.n)[0];
  cache = pick ? { city: pick.c, issue: pick.f!.issue, finding: pick.f! } : null;
  return cache ?? undefined;
}
