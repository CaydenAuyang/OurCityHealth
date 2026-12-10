# Search: what residents search for (Thread 6)

The search voice shows, for each issue, how much of a city's Google searching about civic
problems goes to that issue, month by month since 2004. It follows the fall study's method
(Appendix B) and extends it from three cities to every candidate city whose Google Trends area
matches.

## 1. Area matching

Google Trends reports for countries, for regions, and in the United States for metros. It has no
city level. The search gate publishes a city's search only when the area matches the city.
Cayden's rule (2026-12-07): a metro area counts if the page names it; a country or a region does
not. So a city matches when its Trends area is the city itself (a city-state, or a region whose
boundary and government are the city's own) or a US metro named after it.

- Config: `v3/pipeline/config/search/areas.yml` (every decision, with a note where it is close).
- Report: [`SEARCH_AREAS.md`](SEARCH_AREAS.md), generated from the config and the gazetteer.
- Countries left out: mainland China (Google is blocked) and North Korea.
- Turkey (Cayden, 2026-12-07): the 30 metropolitan municipalities match. Since the 2012 reform
  their boundary is the whole province, so the province is the city. Other Turkish provinces
  stay out. Fifteen of the 30 are in the gazetteer.
- Close calls kept out: Bremen (holds Bremerhaven), Caracas (the Capital District is one of five municipalities), four Vietnamese
  cities whose provinces merged in July 2025, Nay Pyi Taw.
- Codes are confirmed against Google's own list of Trends areas
  (`inputs/search/trends_geos.json`, fetched on the Mac) before any pull. A code that is not in
  the list makes the city unmatched until the config is fixed.

## 2. Term sets by language

`v3/pipeline/config/search/terms/` holds one pack per language or local variant. Each covers the
eight issues plus Governance with the everyday problems a resident would type, following the
study's concepts. A city takes its languages in turn up to six terms per set, or its own override
for an issue (mayors by title, for example). Every pack was drafted with a language model on
2026-12-07 and has not been checked by a speaker. The sparseness gate catches a set nobody
searches; it does not catch a set that measures the wrong thing, so a speaker's check is owed
before launch. It is on the independent audit's list (Thread 10).

## 3. Pulls and averaging

`python -m och_pipeline search plan` writes `inputs/search/plan.json`: one job per area,
request and set of terms. Request A holds Economy (the reference), Safety, Housing, Transport and
Environment; request B holds Economy, Health, Education, Cost of living and Governance. Cities
that share a metro and language share jobs (Dallas and Fort Worth).

Each job is pulled on separate days (at least `pulls_min` = 2, target 3, 20 hours apart) because
Trends samples its data. The math is the study's: "<1" is 0.5; each set is divided by Economy in
the same download; ratios are averaged across pulls; a share is a ratio over the sum of the nine
ratios; a set that reads zero in more than 10% of months is sparse and unpublished.

`python -m och_pipeline search build` writes `v3/pipeline/staged/search/{city}.json` in the
contract's `search` shape for every matched city with enough pulls. They move into `v3/data/`
when the city also has news, validation and gaps files and a row in `cities.json`, which the
contract requires (Thread 8). The three study cities keep the study's files in `v3/data/`.

### Each set's own index

Alignment also reads each set's own Trends value, its `index`, as a second form of the series. In requests A and B the largest set fixes the 0 to 100 scale, so a small set reads 1, 2 or 3 for years. The plan therefore also has one request per set (`S-safety`, `S-housing` and so on, `phase: index`), which gives each set its own scale. Hong Kong and New York get these too, with the study's term sets. London does not, because its area fails the search gate. `due_jobs.py` runs requests A and B up to `pulls_min` first, then the one-set requests, then any third pulls. Among the one-set requests, those whose city and issue have a published official figure go first, because only they can enter alignment's gap test. After them come the study cities, then the rest by city size. A set's index comes from its own request once that has `pulls_min` pulls, and from the shared request until then (`index_request` names which). A set carries an index only when its median monthly value is at least 10 (`index_min_median`). A request that Trends answers twice with "not enough data" is not asked again.

## 4. On Cayden's Mac

The pulls need a browser that Google treats as a person, so they run in a thread on Cayden's
computer with Ego Lite (`tools/trends/`, ported from the study's downloader):

1. `fetch_geos.mjs` saves Google's list of Trends areas. Then `search areas` and `search plan`.
2. `run_round.sh [limit]` pulls the jobs that are due, one at a time with a 20 to 40 second
   pause, checks each page before exporting, saves the CSV bytes unchanged under
   `inputs/search/raw/{job}/` and appends to `inputs/search/raw/manifest.csv`. It stops at the
   first captcha, 429, consent page or chart error. After a stop, wait at least an hour.
3. `search status` shows progress; `search build` writes the files.

The Google Trends API (alpha) would replace the browser for Thread 9's monthly refresh. Its
application form is filled in on the Mac and stopped before submitting, for Cayden to review.
