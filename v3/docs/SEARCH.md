# Search: what residents search for (Thread 6)

The search voice shows, for each issue, how much of a city's Google searching about civic
problems goes to that issue, month by month from the month Google's data for the city's area
starts (January 2004 at the earliest). It follows the fall study's method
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

### Month by month

The plan's range ends with the last full month. Each month `python -m och_pipeline search roll
--through YYYY-MM` moves the end on a month (it refuses a month that has not ended, by UTC, and
never moves back), and every request the plan asks for is pulled again over the longer range. Job ids hang on the
terms alone, so a request keeps its id and its downloads from month to month.

A download's range is named by the last month it covers. Which rule a monthly download enters
under (`DECISIONS.md`, "Search refreshes itself monthly on the Mac"):

- It is read only once it is staged ("The staging point", below).
- Once staged it counts for its area's start month at once, whatever range it covers and
  however few downloads of that range there are.
- Its values are averaged only with downloads of the same range, because a Trends value is
  scaled to the highest point of its range. A city's shares come from the newest range in
  which both shared requests have `pulls_min` downloads. A set's own index comes from the
  newest range in which its own request has them, and has no value for the months after that
  range. Until a new range is complete the figures stay last month's.
- A download that covers a month that was not over when it was made fails the raw check.

`search progress` prints, for the plan's range, how many shared and one-set requests the plan
asks for (`jobs`), how many of them have enough downloads and how many are settled (enough, or
refused twice by Trends for too little data), and how many requests are in the plan and not
asked for (`not_asked`; "Each set's own index", below). `search compare --against FOLDER`
prints what the staged files here change against another copy of them: start months that moved
and cities that gain or lose search. With `--lost` it prints only the cities whose search was
shown and is not now, which the monthly job puts in an issue. It refuses a folder that holds
no staged file, and one that holds a file it cannot read as a staged file: a city skipped
there would read as staged for the first time.

### The start month

Not in the study (Cayden, 2026-12-14; `DECISIONS.md`, "The search line starts where Google's
data for the area starts"). Google has no numbers for some areas in the early years: every set
reads zero in every month until its data for the area begins (Seoul until July 2016). Those
months are missing data, not months without searches.

- The start month is the first month in which any of the area's nine term sets reads above zero
  in any download of the area: requests A and B and each term set's own one-set request
  (`search_shares.start_month`). "<1" is a reading. Every such download up to the staging point
  counts, one download of a request being enough. One start month per city, the same function
  for every city, nothing set by hand.
- The search file begins at the start month: shares, ratios, each set's own index and the facts.
  `method.start` records the month and how many months were left out.
- The 10% line is counted over the months from the start month on.
- A city needs at least 60 months from its start month to the last month pulled
  (`gates.yml`, `search.min_months_from_start`; the `history` check), or its search is not shown.
- A city with one stray early reading starts there, and the empty months after it count as
  zeros. A new download can move a start month earlier, never later. `search stage` names
  every city this happens to.
- A set's own one-set request can read above zero before requests A and B do (ten cities in the
  staged downloads). It counts (Cayden, 2026-12-14, "Count every download of the area"): the
  series starts there, and the months requests A and B read zero after it are zero months.
  Such a download is held to the city's area and months: the build stops when it names another
  area than requests A and B, or reads above zero only outside the months they cover.
- A download is read only as Trends writes one: every row a month, given once, and every cell
  "<1" or a whole number from 0 to 100. Anything else stops the raw check and the build, because
  one cell can move a start month.

`python -m och_pipeline search build` writes `v3/pipeline/staged/search/{city}.json` in the
contract's `search` shape for every matched city with enough pulls. They move into `v3/data/`
when the city also has news, validation and gaps files and a row in `cities.json`, which the
contract requires (Thread 8). The three study cities' files in `v3/data/` are built by the study's
build (`study/build.py`): London's from the study's table, Hong Kong's and New York's from the
study's table or from v3's own downloads of the study's requests ("Hong Kong and New York, month
by month", below).

### The staging point

The Mac pushes a round of downloads to the branch `claude/search-pulls` about every hour and a
half, for days. The build must not change with each round, or the committed files stop being
what the pipeline builds. So the build reads only the downloads retrieved at or before the
staging point, `staged_through` in `config/search/pulls.yml`. A download that lands later
changes nothing until it is staged:

1. Bring the downloads in (merge `claude/search-pulls`).
2. `python -m och_pipeline search stage` checks the raw folder, moves the staging point to the
   newest download and rebuilds `staged/search/`. If a download is at fault it stops and
   changes nothing. The point never moves back: if it is later than every download in the
   folder, the line is wrong or staged downloads are missing, and the step stops. It prints
   every start month that moved and every city that gains or loses search or term sets, then
   the count of cities shown before and after. Put those lines in the pull request.
3. `python -m och_pipeline build` rebuilds `v3/data/` (Hong Kong's and New York's one-set
   requests are read by this step, up to the same point).

`search build` on its own rebuilds the staged files up to the point as it stands, and
`search status` says how many downloads are newer than it. Pull progress and `due_jobs.py` count
every download of the plan's range, staged or not. On the pulls branch, where the build no longer reads a new
download, each round is checked by `raw_problems` instead (the test
`test_the_raw_folder_is_sound`): a row marked ok must name a file that is there, matches its
hash and reads as its job's request, its path is written the one plain way (`job/file.csv`), a
job's downloads all name one area and so do all the requests of one area, no file is in the
folder without a row, and the staging point is not later than the newest download.

### Each set's own index

Alignment also reads each set's own Trends value, its `index`, as a second form of the series. In requests A and B the largest set fixes the 0 to 100 scale, so a small set reads 1, 2 or 3 for years. The plan therefore also has one request per set (`S-safety`, `S-housing` and so on, `phase: index`), which gives each set its own scale. Hong Kong and New York get these too, with the study's term sets. London does not, because its area fails the search gate. `due_jobs.py` runs the shared requests (A and B, and the study's three in Hong Kong and New York) up to `pulls_min` first, then the one-set requests, then any third pulls (the monthly job stops at `pulls_min`: `OCH_PULLS_MIN_ONLY=1`). Among the one-set requests, those whose city and issue have a published official figure go first, because only they can enter alignment's gap test. After them come the study cities, then the rest by city size. A set's index comes from its own request once that has `pulls_min` pulls of one range (the newest such range), and from the shared request until then (`index_request` names which). A set carries an index only when its median monthly value is at least 10 (`index_min_median`). A request that Trends answers twice with "not enough data" is not asked again.

Since 30 December 2026 only the one-set requests a page reads are asked for (`index_requests_for: paired` in `pulls.yml`; `DECISIONS.md`, "The monthly job pulls only what a page reads"). The index is read in one place, the alignment figures, where a set stands beside a published official figure. So a one-set request is asked for when its city and issue have one: 220 of the 1,089 today, in 41 cities. The plan follows `v3/data/official/` and is written again on every run of the monthly job. Every request stays in the plan and says which it is (`asked`). One that is not asked for keeps its id and its downloads, which are read as before, is never due, and its set keeps the index of the last range it was pulled for, with no value for the months after. `index_requests_for: all` asks for every one again; any other value stops the plan. `due_jobs.py` reads the mark the same way: an `asked` that is neither `true` nor `false` is not a plan the pipeline wrote, and no request is listed.

### Hong Kong and New York, month by month

Hong Kong's and New York's shares were the study's, from its downloads of 17 and 18 November 2026, which end with October 2026 and are not refreshed. Since 30 December 2026 the plan also asks for the study's own three requests in both cities (`study_monthly` in `pulls.yml`; `DECISIONS.md`, "Hong Kong and New York are pulled monthly, with the study's requests and the study's arithmetic"): A, B and C, with the study's term sets and areas as `inputs/study/search_term_sets.json` holds them. They are shared requests: always asked for, pulled first, and the month's build waits for them. London is left out, because its area fails the search gate.

The shares are computed by the study's arithmetic (`study/trends_monthly.py`), not by the nine-set rule of the other cities: every set is divided by Economy in its own download, ratios are averaged across the downloads of a request, Safety comes from request A, and a share is a ratio over the sum of all twelve, the three sets the site does not show included. A test holds the code to the study: from the study's own raw downloads it must give the study's published table, 9,864 rows, every ratio and share to within 0.000000001 and every count and flag exactly.

The build (`study/build.py`, `build_search`) takes the downloads under the rules every city has. They are read only once staged, and only downloads of one range are averaged. Once all three requests have two downloads of one range at least 20 hours apart, the table is computed from them and set against the study's published shares, over the months both have, for each term set that passes the search gates on the study's table (six in Hong Kong, eight in New York):

- the correlation between the two series of 12-month averages must be at least 0.90, and
- the new mean share must be within 10% of the study's.

Both lines are in `pulls.yml` (`study_monthly.agreement`) and were written before any such download existed. When every set meets both, the whole file is built from the new downloads, every month of it: the study's months are not kept with new ones added on, because a Trends value is scaled within its range. The file then says `provenance.basis: "pipeline"`. When one set misses a line, or until the three requests are complete, the file is the study's table and its provenance note says which. Either way `method.study_agreement` records the comparison once it could be made, and every download read is listed in `provenance.inputs`, since each also counts for the start month.

The two figures are stored to four decimals and judged as stored, so a reader who applies the lines to the file gets the build's answer. A correlation is cut and never rounded up, and a ratio of means is taken away from 1, so neither is stored better than it is: 0.89996 is stored as 0.8999 and does not pass (break pass, 2026-12-30). The lines themselves may have four decimals at most.

Which term sets a file built from the downloads shows is then decided on those downloads, by the gates every city has. A new pair of downloads reads zero in other months than the study's pair did, so a set can go (Hong Kong's Health reads zero in 25 of the study's 274 months, and the check allows a tenth) or come in, and one that comes in was not compared with the study's. Only the months both tables have shares for are compared, so downloads that give no shares for some of the study's months can still meet both lines on the rest.

`python -m och_pipeline search study` prints a line for each of the two cities: built from the month's downloads, or keeping the study's table and why (`--kept` prints only the second kind). For a city built from the downloads the line names every term set they take away or bring in, with the count of zero months that took it away, and says how many of the study's months could be compared when that is not all of them. `search compare` cannot say this: it reads `staged/search/`, where these two cities have no file. The monthly job puts the lines in its pull request and opens an issue for a city that is kept.

## 4. On Cayden's Mac

The pulls need a browser that Google treats as a person, so they run in a thread on Cayden's
computer with Ego Lite (`tools/trends/`, ported from the study's downloader):

1. `fetch_geos.mjs` saves Google's list of Trends areas. Then `search areas` and `search plan`.
2. `run_round.sh [limit]` pulls the jobs that are due, one at a time with a 20 to 40 second
   pause, checks each page before exporting, saves the CSV bytes unchanged under
   `inputs/search/raw/{job}/` and appends to `inputs/search/raw/manifest.csv`. It stops at the
   first captcha, 429, consent page or chart error. After a stop, wait at least an hour.
3. `search status` shows progress; `search stage` takes the new downloads into the files
   (section 3, "The staging point").

From January 2027 the monthly job does all of this by itself: `tools/trends/monthly.sh`, started
hourly by launchd, rolls the plan, runs the rounds, stages, builds and opens its own data pull
request (`REFRESH.md`, "Search on the Mac"). `tools/trends/install_monthly.sh` installs it and
`uninstall_monthly.sh` removes it; both take `--dry-run`. The loop that made December's pulls
on the branch `claude/search-pulls` was stopped on 15 December and is not used again.

The Google Trends API (alpha) would replace the browser for Thread 9's monthly refresh. Its
application form is filled in on the Mac and stopped before submitting, for Cayden to review.
