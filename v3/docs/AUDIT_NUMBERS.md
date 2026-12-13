# Number audit before launch

An independent check of the numbers, gates and wording of v3, done by a thread that built none of it. It lists what was tested and what was found. It does not say the site is right: where a check found no difference, that is all it says.

- **Commit audited:** `v3` at `c27b076e6597ee1e313be12a566c9863abef5ac1` (data version 2026.12.0, as of 2026-12-07). The full audit was run at `b885f5d1`. `v3` moved while it ran, and the last section says what was run again on each new head. The findings below are as they stood at `c27b076e`.
- **Final rerun:** `v3` at `0de5b162` (after the launch fixes and Sofia's fix), checked again at `4f7355fb` (after the last page fixes) and at `95b0fc30` (after the phone revision). The next section says where each finding stands now.
- **Two builds were read.** The build as committed (gates not frozen at the top level, 1,688 pages) and a launch rehearsal: the same commit with `frozen: true` at the top of `gates.yml`, data rebuilt, site rebuilt (1,617 pages). The rehearsal was made in a scratch copy and is not part of this pull request. Unless a line says otherwise, page findings are from the rehearsal, because that is what a visitor will see at launch.
- **Nothing was fixed.** This pull request adds this file only.
- **If `v3/data` or `v3/site` changes again before launch,** the page checks and the rehearsal have to be run again.

## Where each finding stands at the final rerun

Run again on `v3` at `0de5b162` (after pull request 64, the launch fixes, and pull request 67, Sofia's murder counts), with the gates open as committed and in a freeze rehearsal, and checked again at `4f7355fb` (after pull requests 66, 68 and 70) and at `95b0fc30` (after pull request 73, the phone revision); the last table has every run. The audit fixed none of these: each was fixed, or not, by a build thread, and this table only says what the rerun found. The findings further down keep their wording as at `c27b076e`, so this table is the current state.

**Nothing blocks launch. The one item left under the rule for the front door, the methods page and the limits page was the front door's headline (B3); Cayden decided on 2026-12-13 to keep it as it is. Two items to fix before launch are open: F1 and F2, now disclosed on the pages, whose method changes wait for the January pilot. F12 and F13, found in this rerun, were fixed in pull request 70. No published figure differed from a value recomputed from the raw inputs.**

| | Rating | Now | What the rerun found |
| :-- | :-- | :-- | :-- |
| B1 | Blocks launch | Fixed | "Check still open" is on 0 pages after the freeze. Status gives Genoa, Islamabad and Vilnius "Not shown: a check not yet run", in the key and the grid, and on no other page. The Status description no longer says "which checks are still open". |
| B2 | Blocks launch | Fixed | Methods and About now say the checks "were set on three test cities before any other city was run, and every change since is recorded with its reason". That matches the commit history in "Gates" below. No page calls every city "scored"; About and the changelog use the word of the earlier version only. |
| B3 | Blocks launch | Fixed, headline kept by Cayden | Fixed everywhere else: the front door's description and hint, Methods ("up to three voices … so most cities show one or two", true for 123 of 125), About, and every issue page's description, which now names only the voices the page draws (1,125 of 1,125). The front door's story says "Eight staves like this one make New York's score. Most cities have fewer": New York draws 8, and 80 of 125 cities draw fewer. The headline is unchanged: "What the figures say, what the news covers, what people search for, in your city". All three are shown in 2 of 125 cities. PR 64 kept it as the signed-off design. Under the rule for the front door it still reads as a promise of three voices; Cayden decided on 2026-12-13 to keep it as it is. |
| B4 | Blocks launch | Fixed | Limits and Methods say the 85% is "estimated from a checked sample weighted to the city's mix of outlets". The technical page's table of checks was not changed (F13). |
| B5 | Blocks launch | Fixed | The labeler fragment is now three full sentences. "At least two downloads": every search file averages two. "Some search readings rest on the share of tracked searches alone … and the page says so": all 132 single-form readings say so on their page, and none of the 66 two-form readings does. "Listed on the status page" is now true: Status lists the six cities with no page and their 11 late series, 182 in all. |
| F1 | Fix before launch | Open, disclosed | Limits now says a month's share "averages each outlet's share with equal weight, so an outlet with only one or two stories that month can move it." The four readings in F1 are published unchanged, among them New York Economy's 4.4% "up from 3.7%". A floor on stories per outlet-month waits for the January pilot (PR 55). |
| F2 | Fix before launch | Open, disclosed | The pages name the outlets with no story in the checked sample: kens5.com for San Antonio; the Herald Sun, drive.com.au, themusic.com.au and artshub.com.au for Melbourne. Checked on all 30 pages that show news: every outlet with no sampled story is named and no sampled outlet is. The check itself still does not cover those outlets. |
| F3 | Fix before launch | Fixed (wording) | Melbourne: "14 local outlets, 7 of which rarely cover any of the nine issues". The recount from the monthly counts agrees. The panel is unchanged, so the Transport reading still leans on drive.com.au. |
| F4 | Fix before launch | Fixed (wording) | "Too few people searched" and "Too few searches" are on 0 pages. The pages state the rule as coded (zero in more than one month in ten over the whole Trends record). The rule itself is unchanged, and hidden sets stay in the "tracked searches" denominator. |
| F5 | Fix before launch | Fixed | "Followed through attention only" is on 49 Governance issue pages and on the Governance stave of 39 city pages, and nowhere else. 3 issue pages are titled "in the news and in search", and all 3 draw news and search. |
| F6 | Fix before launch | Fixed | The 14 cities whose every official series is late say "Every official series for … is past its expected update, so none is shown". |
| F7 | Fix before launch | Fixed | Status dates searches 9 December 2026, the newest download. The six cities with no page are named with their late series. `status.json` says the gates are frozen once they are. |
| F8 | Fix before launch | Fixed | Limits says the sets of searches were drafted with a language model, and so does every issue page that lists its searches (464). |
| F9 | Fix before launch | Fixed | About no longer says the site describes gaps. It says the site marks stretches in which a line and the official figure moved apart, and that chance alone can make one. Every such stretch on a page carries that caveat. |
| F10 | Fix before launch | Fixed | The answer and its sentence agree on all 337 question pages, and all 345 official sentences follow the 5% rule on the figures as printed (one page and one sentence fewer than before: Sofia's). |
| F11 | Fix before launch | Fixed | `official/sofia/safety.json` keeps 2001 (80) and 2008 (24) and is hidden as past its expected update. `/sofia/are-murders-and-violent-deaths-going-up/` is gone and no page links to it. `/sofia/safety/` says the official figures are past their expected update, and Status lists Sofia Safety as late (newest figure 2008). Sofia shows official figures for Transport only. The screen finds no run of murder counts of 1; the single 1s in Genoa, Palermo and Zaragoza are scattered years, as before. No page says "1 murders" or "1 deaths"; Genoa's and Zaragoza's question pages say "it was 1 death". |
| F12 | Fix before launch | Fixed (new, found in this rerun) | See F12 below. At `4f7355fb` `cities.json`, `methods.json` and `status.json` give basis `pipeline` with a note naming the downloads and the model labeling; Hong Kong Safety and Education and New York Economy say which series were fetched again; the 72 pipeline search files say the shares sum to one across every set pulled, hidden sets included (true to 3e-9). The 24 files that still say "No new data were pulled" all come from the study's own run of 17 and 18 November 2026. |
| F13 | Fix before launch | Fixed (new, found in this rerun) | See F13 below. At `4f7355fb` the technical page's table reads "Share of stories about the city, estimated from a checked sample weighted to the city's mix of outlets". |

The notes N1 to N13 are unchanged, and N3, N10, N11, N12 and N13 read as before on the pages. N14's preview text now appears on more pages as committed (212 with "Check still open", 116 with "Checks still open", 133 with a "Preview" paragraph) and on none after the freeze; N15 (Zagreb's unemployment rate, 11.88 for 2013 to 2016) is still published and still open with the official-data thread. Three notes were added in this rerun, N16 to N18.

Not audit findings, but they decide whether the launch steps work: pull request 66, which makes the browser suite pass with the gates frozen, merged at `9cf18ce6` (its checker reports 937 passed and 0 failed frozen on the branch of pull request 70). Disabling the v2 workflow, deciding `auto_merge_main` and the freeze commit itself have not run (see "The launch checklist, line by line").

## Ratings

| Rating | Meaning |
| :-- | :-- |
| Blocks launch | A launch-checklist condition fails, or a sentence on the front door, the methods page or the limits page is not true with today's data. Cayden set that rule for those three pages. |
| Fix before launch | A sentence elsewhere that is not true as written, or a published reading that rests on a weak basis. |
| Note | For the record, or a decision that can wait until after launch. |

## Summary

This summary, and the findings after it, are as at `c27b076e`. Where each one stands now is in the section above.

No published figure was found to differ from a value recomputed from the raw inputs in the repository. That covers the official values and trends, the news shares and count gates, the search shares and gates, the correlations, the bands, the counts written in words and the figures in the sentences on the issue, question and ranking pages. What could not be recomputed is listed near the end.

Matching the source is not the same as being believable. One published figure matches its source and cannot be right: Sofia's count of murders and violent deaths reads 1 for every year since 2010 (F11). The first version of this report missed it, because it compared figures with their sources and ran no screen for values that cannot be true. The thread that builds the official data found it. A screen was then added to this audit and found no second case of that kind among the 341 published official series.

The findings are about three other things: what the launch freeze leaves on the Status page, sentences that are not true with today's data, and a few published news readings that hinge on one or two stories.

| | Count |
| :-- | :-- |
| Blocks launch | 5 |
| Fix before launch | 11 |
| Note | 15 |

The five that block launch, each a change of wording except the first, which may need one more checking run:

1. **B1.** After the freeze the Status page still says "Check still open" for three cities' news. The launch checklist forbids it.
2. **B2.** Methods says the checks were "written down before any city was scored". They were calibrated on three cities and added to afterwards.
3. **B3.** The front door and the methods page promise three voices for every city. Two cities of 125 have all three.
4. **B4.** Limits and methods say news needs "at least 85% of a checked sample" about the city. The figure is a weighted estimate, and two published cities are under 85% on a plain count.
5. **B5.** Four sentences on the limits page are wrong or broken.

With today's data the site shows 125 city pages after the freeze: 47 with official figures only, 38 with official figures and search, 33 with search only, 4 with news only (Lviv, Melbourne, Tunis, Tyumen), 1 with news and search (Saint Petersburg) and 2 with all three voices (New York, San Antonio). No gap is confirmed anywhere.

## What was checked, and how

"Second route" means the figure was worked out again by code written for this audit, from the raw files under `v3/pipeline/inputs/`, without calling the pipeline's functions. The pipeline's code was read to learn each rule.

### The pipeline's own checks

| Check | Result |
| :-- | :-- |
| Pipeline build, as committed | Writes 722 files, the same byte for byte as the committed data |
| Site build, as committed | 1,688 pages |
| `och_pipeline validate` | Data matches the contract |
| `och_pipeline trace` | 1,688 pages, 93,520 traced numbers, 0 problems |
| `pytest` in `v3/pipeline` | 579 passed (403 at `b885f5d1`, before the pilot code and its tests merged) |
| `ruff check` | Passed |
| Rehearsal: rebuild with the gates frozen | 722 files written; only `cities.json`, `manifest.json`, `methods.json` and `status.json` differ from the committed data |
| Rehearsal: validate and trace | Contract holds; 1,617 pages, 90,571 traced numbers, 0 problems |

The Playwright and Lighthouse suites were not run here. CI runs them.

### Inventory

131 city rows. Official figures published in 87 cities (341 city-issue series, of 533 files). Search published in 74 cities (464 term sets). News published in 7 cities (23 city-issues): Lviv, Melbourne, New York, Saint Petersburg, San Antonio, Tunis, Tyumen. 209 published alignment pairs. These match the counts the build was handed over with.

### News (second route, from `inputs/news`)

| What | Compared | Differences |
| :-- | :-- | :-- |
| Monthly share, rate per outlet, stories and outlets, 9 news files | Every month and issue | 0 |
| Facts (latest, 12-month means, change, mean, peak, rank) | 9 files | 0 |
| Count gates (3 outlets every month, median 300 stories) | 170 labeled cities, against the 75 city rows that carry a news gate | 0 |
| Stable-panel check (outlets present in 90% of months) | 9 validation files | 0 |
| Published set, derived from the gates alone | 23 city-issues in 7 cities | Identical |
| About-the-city sample: rows, languages and per-outlet shares | 54,668 sample rows, 9 validation files | 0 |
| `news_pull` summary: 170 labeled, 108 checked, 9 passing about-the-city, 7 published | `methods.json` | 0 |

### Official figures (second route, from the stored downloads)

| Source | Series | Values | Differences |
| :-- | --: | --: | --: |
| Eurostat city statistics | 341 | 4,249 | 0 |
| BLS (unemployment, consumer prices) | 61 | 13,529 | 0 |
| FBI crime data | 32 | 4,330 | 0 |
| EPA air quality | 32 | 831 | 0 |
| Census ACS (rent, commute, uninsured) | 96 | 1,760 | 0 |
| UK (Nomis unemployment and claimant rate, Fingertips life expectancy) | 14 | 1,630 | 0 |
| The fall study's series (Hong Kong, New York, London) | 47 | 11,917 | 0 |
| World Bank baseline for the globe | | 26,295 | 0 |

The values the adapters leave out (German rents for 2022, Lisbon 2022 to 2024, Madrid, Málaga and Zaragoza 2018, one part-year EPA figure, 62 FBI months) are the ones `DECISIONS.md` says they leave out. The copy of the study's data under `inputs/study/` is byte for byte the study repository's `data/public/`. The study repository was read and not changed.

Facts, yearly changes (9,181), history length, expected dates, stale flags and gate results were recomputed for all 623 indicator documents, main and backup: 0 differences. The study results carried in `methods.json` match the study's `results.json` (news 0.07, search 0.26, 7 of 40).

A screen for values that cannot be true was run on the 341 published official series, added after the first version of this report:

| Screen | Found | Judged |
| :-- | :-- | :-- |
| The same value in 3 or more yearly figures in a row, or 6 or more monthly ones | 21 series | Sofia's murder count, 1 for 16 years, cannot be right (F11). Zagreb's unemployment rate repeats 11.88 for 2013 to 2016 (N15). The other 19 are whole-number air quality medians, smoothed unemployment rates, and counts or rates of rare events, where a repeat is ordinary. |
| Neighbouring figures 5 times or more apart with no break marked | 15 pairs in 9 series | Sofia again (24 in 2008, 1 in 2010). Twelve are murder counts under 50 in Bremen, Dresden, Düsseldorf, Genoa, Palermo and Zaragoza, where a few cases move a year. Two are in 2020 (Boston unemployment, UK inflation). |
| A murder count of exactly 1 in a city whose other years have a median of 4 or more | Sofia (16 of 18 years), Genoa (4 of 12), Zaragoza (4 of 21), Palermo (1 of 13) | Only Sofia's is a pattern. In the other three the 1s are scattered years among small counts. |

### Search (second route, from the raw Trends downloads)

| What | Compared | Differences |
| :-- | :-- | :-- |
| The 484 CSV files behind 121 staged cities | SHA-256 against the pull manifest | 0 |
| Share and ratio to the reference set | 299,475 values each | 0 |
| Each set's own index and its spread between pulls | 66,000 values | 0 |
| Zero-month share, sparse flag, published flag | 1,089 term sets | 0 |
| Facts | 1,089 sets | 0 |
| Which staged cities reach the data folder | 72 of 121 | As the rule says |
| Hong Kong, New York, London (the study's pulls) | 7,398 shares against the study's CSV and against its 18 raw files; 822 index values | 0 |

### Alignment and gaps

| What | Compared | Differences |
| :-- | :-- | :-- |
| Matched periods, first and last month, the gate (48 months and 8 periods) | 344 pairs | 0 |
| Correlation, every form of the attention measure | 946 | 0 |
| Share of periods moving in opposite directions | 304 pairs | 1, a rounding artifact (N9) |
| Band read off the stored interval, with the second-form rule | 304 pairs | 0 |
| Benjamini-Hochberg adjustment from the stored p-values | 304 pairs | 0 |
| Published flag of each pair | 375 entries | 0 |
| Each city's own figure (mean on the Fisher z scale) | 42 | 0 |
| Described stretches (`observations`) | 319 in 79 files | 0 |
| `gaps` lists | 79 files | All empty |
| Calibration summary (42 sets, 5.0%, 2.5% to 7.8%, 15.4%) | Recomputed from `calibration.json` | 0 |

The intervals and p-values come from seeded random redraws. Rerunning the pipeline reproduced `alignment.json` exactly, which shows the run is repeatable and not that it is right. As a second opinion, a simpler interval was written from the method's description (phase-randomised redraws, 1,000 per pair) and run on the 201 published pairs that set attention against an official figure. It put 200 of them in the same class as the stored interval (clear of 0.5, clear of zero, or neither), with a width ratio whose median is 1.00. The one that differed was Nashville, Environment, where the stored interval is the more cautious. The gap test's p-values were not redone independently.

### Pages

| What | Compared | Differences |
| :-- | :-- | :-- |
| News and search sentences on issue pages | 487 (464 search, 23 news): figure, earlier figure, month, direction word under the 5% rule | 0 |
| Official sentences on issue pages | 346 on 341 pages: figure, earlier figure, period, direction, "the same", and each case where no direction is called | 6 on the word "slightly" (F10) |
| Question pages | 338: answer against its sentence | 6, the same six (F10) |
| Ranking pages | 13 pages, 219 rows: figure for the stated period, order, same indicator and kind of area | 0 |
| Status grid | 125 rows by 10 columns against the data | See B1 and F7 |
| "Where the lines parted" sentences | 136 on 90 pages: dates, direction, chance caveat, no "confirmed" | 0 |
| News "How we know" sample sizes | 7 cities | 0 |
| Counts written in words | See below | 0 |
| Data page file sizes | 5 files | 0 |

Counts in words, which the trace test does not cover:

| Page | Sentence | Recount |
| :-- | :-- | :-- |
| `/alignment/` | "news on six issues in Hong Kong, news on six issues in New York, news on four issues and searches on two issues in London, news on two issues and searches on one issue in San Antonio and searches on seventy issues across thirty-four more cities" | 6, 6, 4 and 2, 2 and 1, 70 across 34. Total 91, as in `method.gap_tests` |
| `/alignment/` | "Sixty-nine of the two hundred and one readings" | 69 of 201 |
| `/methods/technical/` | "sixty-six of the one hundred and ninety-eight search readings" | 66 of 198 |
| `/limits/` | "9 of the 108 cities checked so far" | 9 of 108 |

## Findings that block launch

### B1. "Check still open" stays on the Status page after the freeze

- **Rule.** The launch checklist in `CLAUDE.md`: freeze the gates, rebuild, and "check that no page says 'check still open' or 'Preview' afterwards".
- **Rehearsal.** "Preview", "still being calibrated" and "not frozen" are on 0 pages. "Check still open" is on `/status/` four times: once in the key, and as the news cell for Genoa, Islamabad and Vilnius. The Status page's description still reads "Which voices are shown for each city, which checks are still open, and which official series are past their expected update."
- **Why.** These three cities' share of stories about the city has not been measured, so the gate has no answer to hide them by. They need the third checking model's run, or the Status wording for an unmeasured check has to change. Madrid was the fourth until its rescore merged in `c27b076e`: it measures 51.5%, fails, and now reads "Hidden: a check failed".
- **Also.** The key lists "Check still open" as one of five states, so the phrase stays on the page even with no city in that state.

### B2. "Checks written down before any city was scored" is not what happened

- **Pages.** `/methods/`: "A voice is shown for a city only when it passes checks written down before any city was scored." `/about/`: "A voice is shown for a city only when it passes checks set before any city was scored, and the site says why where one is missing."
- **What `gates.yml` itself says.** The official checks were "calibrated and frozen… before any city beyond the three test cities was built", and the freshness grace moved from 0 to 1 month in that step. The news checks were "calibrated on the three test cities and frozen on 2026-12-08, before any other city ran"; the stable-panel check and its four values entered in the commit that reported those three cities. So the checks were settled with Hong Kong, New York and London in hand, then fixed before other cities ran.
- **Rules added after other cities' results existed.** Outlets from the wrong place leave a panel, and an outlet stays only with a newsroom confirmed inside the metro area (2026-12-12, after two US papers were found in Saint Petersburg's panel). The score groups a sample by the languages of the pool it is scored against (2026-12-12, after the rescore stopped on Madrid). Both change which cities can publish news, and both are recorded with their reasons in `DECISIONS.md`.
- **Second problem with the sentence.** It calls every city "scored". Only the fall study's cities have been scored in that sense.
- **A true version is available.** The checks are public, the same for every city, were fixed on three test cities before the others were run, and every change since is recorded with its reason.

### B3. Lines that promise three voices for every city

News is shown in 7 of 125 cities and all three voices in 2.

| Page | Line |
| :-- | :-- |
| Front door, headline | "What the figures say, what the news covers, what people search for, in your city" |
| Front door, description | "Find your city on the night side of the Earth and read what official statistics say, what local news covers and what people search for." |
| Front door | "Every city is read the same way. Nine staves like this one, on one line of time, make a city's score." The stave beside it is New York's Economy with three lines. Cities have between one and nine staves: 18 have one (Damascus is one of them) and 5 have nine. 123 of 125 never have three lines on any stave. |
| `/methods/` | "For each issue in a city, the site sets three voices side by side: what official statistics say, what local news covers and what people search for." |

The same promise is made off the three named pages:

| Page | Line |
| :-- | :-- |
| `/about/` | "A free and non-commercial site where anyone can look up a city and see, issue by issue, what official statistics say, what local news covers and what people search for, and where the three part." |
| Issue pages, the description shown by search engines and link previews | "…the official figures, local news coverage and search interest side by side." It is on 783 of 1,125 issue pages. 5 of those pages show all three voices and 357 show none. |

City pages do this correctly: each city page's description names only the voices it shows (125 of 125).

### B4. "At least 85% of a checked sample" is a weighted estimate, and two cities pass only on the weighting

- **Pages.** `/limits/`: "News is shown for a city only where at least 85% of a checked sample of its stories is about the city itself, and 9 of the 108 cities checked so far reached that." `/methods/`: "at least 85% of a checked sample about the city itself".
- **What is computed.** The share is weighted to the city's mix of outlets and labels, then combined across language groups. The weighting was in the code when the news gate was frozen, so the gate as coded passes. No gate value is in question.
- **The two cities.** San Antonio: weighted 86.6%. On a plain count 81.9% of its 337 sampled stories are about the city, and 83.5% of the English group that decides. Tunis: weighted 86.1%. On a plain count 80.7% of its 518 sampled stories; by group, French 88.9% weighted on 300 stories and English 72.7% weighted on 170. Tunis's page does state the sample by language, as asked.
- **Why it blocks.** A reader who opens the public validation file and counts will get 81.9% for San Antonio against a page that says at least 85% of the sample. The sentence has to say it is an estimate weighted to the city's mix of outlets, or the two cities have to be looked at again.
- **How close the others are.** Four of the seven published cities are within two points of the line (Lviv 85.8, Tunis 86.1, Melbourne 86.3, San Antonio 86.6). A sample of about 300 carries roughly four points of sampling error either way. Chicago misses at 84.8.
- **The weighted share itself could not be recomputed** (see "What was not checked").

### B5. Limits page: four sentences

- **A stray fragment.** "Stories are sorted into issues by language models. How often the labeler, which saw only the headline words in each web address and GDELT's topic tags, agrees with three independent models that read the real headline and opening lines. The reference is the label at least two of the three gave." The second sentence is a field description from the data file and is not a sentence.
- **"The site averages several downloads."** Every search file averages two. The target in `pulls.yml` is three.
- **"Search readings rest on the share of tracked searches alone until a second form of the measure is available."** The technical methods page says 66 of the 198 search readings already have the second form.
- **"A series past its expected update is hidden and listed on the status page."** Also on `/methods/`. Not true for the six cities that lose their page at the freeze (F7).

## Findings to fix before launch

### F1. Some published news readings hinge on one or two stories

- **Method as built.** A month's share is each outlet's share averaged across outlets with equal weights, with no minimum number of stories for an outlet to count in a month.
- **New York, Economy, November 2026.** The page's table and chart show 15.1%. One outlet (qchron.com) had one labeled story that month, about the economy, so it counts as 100% and is averaged with seven other outlets. Without that one story the month is about 2.9%. The prior-year average is 3.4%. New York, Housing, November 2026 (14.3%) is the same thing: 2 of 4 stories at one outlet and 2 of 12 at another.
- **How often.** Outlet-months with fewer than 5 stories, of all outlet-months: Lviv 16 of 454, Melbourne 9 of 942, New York 30 of 699, Saint Petersburg 0 of 539, San Antonio 11 of 418, Tunis 1 of 576, Tyumen 0 of 325.
- **Published sentences that change with it.** Each of the 23 published readings was recomputed two other ways: dropping outlet-months under 10 stories, and pooling all stories. The word in brackets is what the site's own 5% rule would print.

| Page | Sentence | As published | Outlet-months of 10 or more | Pooled |
| :-- | :-- | :-- | :-- | :-- |
| `/new-york/economy/` | "4.4% of local stories in the year to November 2026, up from 3.7%." | 4.37 against 3.69 (up) | 4.03 against 3.69 (up) | 3.85 against 3.86 (about the same) |
| `/lviv/safety/` | "15.1% of local stories were about safety in the year to November 2026, about the same as the year before." | 15.06 against 14.59 (about the same) | 15.06 against 16.68 (down) | 15.06 against 16.70 (down) |
| `/lviv/housing/` | "2.9% of local stories were about housing in the year to November 2026, up from 2.4% the year before." | 2.91 against 2.41 (up) | 2.91 against 2.80 (about the same) | 2.90 against 2.74 (up) |
| `/melbourne/cost_of_living/` | "0.4% of local stories were about the cost of living in the year to November 2026, up from 0.3% the year before." | 0.45 against 0.27 (up) | 0.28 against 0.27 (up) | 0.34 against 0.25 (up) |

The first three change their direction word under one alternative or both. Melbourne keeps "up", but the rise shrinks from 0.18 points to 0.01 with small outlet-months dropped. The other 19 published readings keep their word under both alternatives.

- **Decision needed.** A floor on stories per outlet-month is a change of method, so under the standing rule it is piloted on about ten cities first. Until then the sentences above say more than the data can carry.

### F2. The about-the-city sample has no story from some outlets

The 85% check is made on a sample of each city's stories. In two published cities the sample leaves out outlets that carry much of the line. The other five cities' samples have stories from every outlet.

- **San Antonio.** 337 sampled stories from 5 of 6 outlets. None from kens5.com, the largest outlet in the panel: 25% of the city's stories, and 16% to 28% of the stories labeled with each published issue.
- **Melbourne.** 288 sampled stories from 10 of 14 outlets. None from heraldsun.com.au, drive.com.au, themusic.com.au or artshub.com.au, which together supply 24% of the city's stories: 31% of those labeled Transport, 22% of Health and 41% of Cost of living.

### F3. Melbourne's "14 local outlets"

- **Pages.** `/melbourne/` and its issue pages: "Counted across 14 local outlets."
- **The panel.** neoskosmos.com, beat.com.au, rrr.org.au, starweekly.com.au, sen.com.au, drive.com.au, 3aw.com.au, starcommunity.com.au, heraldsun.com.au, noise11.com, themusic.com.au, artshub.com.au, rsn.net.au, joy.org.au. Seven of them (beat, rrr, sen, noise11, themusic, artshub, rsn) are music, arts and sports outlets with 94% to 99% of their stories labeled with none of the site's nine issues. The Herald Sun is present in 43 of 83 months and is 6% of the stories. drive.com.au, a motoring site, supplies 22% of the stories labeled Transport and 26% of those labeled Cost of living.
- **Why it matters.** The panel passes the rules as coded. "Local news" and "local outlets" describe it loosely, and the Transport reading ("2.6% of local stories were about transport in the year to November 2026, down from 4.5% the year before") leans on a motoring site.

### F4. "Too few people searched about it in this area" is not what the check measures

- **Pages.** City pages, for example `/damascus/`: "No line here for safety, housing, transport, environment, health, education, cost of living and governance: too few people searched about them in this area." Issue pages, for example `/damascus/safety/`: "Searches about safety are not shown for Damascus. Too few searches for these terms in this area." The first wording is on 28 city pages and the second on 202 issue pages.
- **What the check measures.** A term set is hidden when it reads zero in more than 10% of the months since January 2004. Of the 198 sets hidden in the 72 cities built by the pipeline, 129 have no zero month since 2015 and 114 have every zero month in 2004 to 2010. Only 53 still read zero in more than 10% of months since 2015. For most hidden sets the check records how early Google had figures for the area.
- **Example.** Damascus: Safety is hidden for 35 zero months, all in 2004 to 2006. Over the latest twelve months it is the largest of the nine sets at 43.7%. The one set shown, Economy, reads "12.4% of tracked searches".
- **Related.** Hidden sets stay in the denominator, which is the study's rule, so "of tracked searches" includes searches the page does not show.
- **The same rule keeps 49 matched cities off the site entirely**, including Seoul, Taipei, Busan and Bogotá. Seoul's downloads are zero for every set until June 2016 and non-zero from July 2016, so all nine sets read zero in 54.5% of months.
- **No gate value should move for this.** The wording has to say what the check measures. Whether the check should count only months inside the score window is a method decision for later, with a pilot.

### F5. "No official measure" on pages whose city has one, and titles that name voices the page does not show

- **Sentence.** "No official measure. This issue is followed through attention only." is on 135 issue pages. 94 are for an issue other than Governance, which is the only issue the site follows through attention alone. On 28 of them the city has an official series for that issue, hidden as past its expected update. `/hong-kong/safety/` is one: Hong Kong's crime series exists and is on the Status page as late.
- **Titles.** 136 issue pages are titled "… in the news and in search". 83 of them draw search only, 50 draw nothing and 3 draw both. As committed, before the freeze: 196 pages so titled, and the sentence on 195 issue pages, 140 of them not Governance.

### F6. "Official statistics for …" on city pages that show none

On 14 city pages the "What each voice covers" section reads "Official statistics for Adana. Each indicator states the exact area it covers." and no official figure is on the page, because every series is past its expected update (newest figures from 2004 to 2018). The cities: Adana, Ankara, Antalya, Bucharest, Bursa, Diyarbakır, Erzurum, Istanbul, İzmir, Kayseri, Konya, Oslo, Prague, Vienna.

### F7. Status page

- **"Last brought up to date… Searches 18 November 2026."** That is the study's download date for Hong Kong, New York and London. The other 72 search files were downloaded from 7 to 9 December 2026.
- **Six cities fall off Status at the freeze.** Athens, Copenhagen, Dublin, Gaziantep, Malatya and Van have a row in `cities.json`, nothing to show, and so no page and no Status row. Their 11 late series are listed nowhere. The grid is headed "Every city". The late-series count on the page (170) is right for the 125 cities it lists.
- **`status.json` after the freeze** still carries the note "The gates are the brief's starting values and are not frozen, so `published` here is provisional." The file is served from `/data/`.

### F8. No page says the search terms were drafted by a model

The search data files say it: "Term sets were drafted with a language model and have not yet been checked by a speaker of each language." No built page contains the word "drafted". The limits page says only "It follows a fixed set of searches for each issue, in the local language." Rule 1 of the brief asks that model-drafted text is marked as drafted. The terms themselves are listed on each issue page.

### F9. About page: "The site describes those gaps"

"Putting them side by side shows when attention follows the figures, when it runs ahead of them, and when a problem grows with little attention at all. The site describes those gaps." No gap is confirmed in any city. What the site describes are stretches in which two lines parted, each with the caveat that chance can produce one. No other page reports attention running ahead of the figures. The paragraph reads as a finding the site does not have.

### F10. Six question pages where the answer and its sentence disagree on "slightly"

The answer is worked out from the two figures as rounded on the page; the sentence under it from the unrounded ones. They fall on different sides of the 5% line on six pages, and the same sentence is on each issue page.

| Page | As shown |
| :-- | :-- |
| `/new-york/is-unemployment-going-up/` | "Yes. 5.4%… up slightly from 5.1%" |
| `/dallas/is-unemployment-going-up/` | "Yes. 4.2%… up slightly from 4.0%" |
| `/fort-worth/is-unemployment-going-up/` | "Yes. 4.2%… up slightly from 4.0%" |
| `/san-francisco/is-unemployment-going-up/` | "No, slightly down. 3.9%… down from 4.1%" |
| `/oklahoma-city/are-more-people-going-without-health-insurance/` | "No, slightly down. 11.8%… down from 12.4%" |
| `/columbus/are-more-people-going-without-health-insurance/` | "Slightly. 11.6%… up from 11.1%" |

The figures themselves match the data on all six.

### F11. Sofia's murder count reads 1 for every year since 2010

- **Pages.** `/sofia/are-murders-and-violent-deaths-going-up/`: "No change. 1 murders and violent deaths in 2025, the same as a year earlier." `/sofia/safety/` carries the same figure.
- **The data.** `official/sofia/safety.json` holds 80 for 2001, 24 for 2008 and 1.0 for each of the 16 years from 2010 to 2025. The file matches the stored Eurostat download, so the earlier checks passed it.
- **Why it cannot be right.** A city of more than a million people does not record exactly one violent death a year for sixteen years after recording 80 and 24. In the same stored download, Bulgaria's national figure is 52 to 113 a year for 2010 to 2022, while its 18 cities together report 5 to 17 a year and none reports more than 3.
- **Who found it.** That thread, not this audit. It is fixing it in pull request 67, which leaves those years out, so the series hides as out of date. Not merged at the time of writing; to be checked here after it merges.
- **Wording.** The sentence also reads "1 murders".

### F12. Two notes in the public data files are not true (found in the final rerun)

- **"No new data were pulled and no model was called."** This is `provenance.note` in `cities.json`, `methods.json` and `status.json`, all served under `/data/`. Each of those files now carries results of the pipeline's own work: official downloads, news labeled by language models, Trends downloads. The same note is in the official files of Hong Kong, New York and London, including three whose `source.license_note` says the series was "Fetched again": Hong Kong Safety and Education (hidden as late) and New York Economy, which is shown and is the stave on the front door. The note is true of the files built only from the study's data.
- **"Every term set pulled is shown, so the shares sum to one."** This is `not_shown.note` in 72 of the 75 search files. In 67 of them at least one set is hidden, 198 sets in all; Damascus shows one set of nine. The shares do sum to one across all the sets in each file, hidden ones included. The design reviewer of the search pages pointed this out; the counts here are the audit's own.
- No built page shows either sentence. Both are fixed text in the pipeline (`study/build.py`, `search/build.py`).

### F13. The technical page still calls the 85% a plain share (found in the final rerun)

- **Page.** `/methods/technical/`, the table of checks: "Share of a checked sample about the city", "at least 85%". Nothing on that page says the share is weighted.
- **Why.** Methods and Limits now say the share is "estimated from a checked sample weighted to the city's mix of outlets" (B4). On a plain count San Antonio's sample is 81.9% about the city and Tunis's 80.7%, and both publish news. The page that gives "every check and its threshold" is the one a reader would check against the validation files.

## Notes

- **N1. Agreement figures rest on few stories for some issues.** The published agreement for New York Economy is 0.65 with a stored range of 0.32 to 0.93, on 17 reference stories; Lviv Housing 0.64 (0.28 to 0.93); Melbourne Cost of living 0.63 (0.30 to 0.87) on 8 reference stories; Tunis Governance 0.63. The gate reads the point value against 0.61. Tunis Safety misses at 0.609959 and is not shown.
- **N2. `news_pull.cities_with_a_panel` is 291 and cannot be checked.** It is the length of a working list on the machine that holds the article-level files. The repository's `panels.json` has 172 cities, 170 with an outlet. No page prints the figure.
- **N3. "Who labels the news"** on the technical methods page lists the three checking models. The labeler itself is named in `methods.json` and not in that list.
- **N4. Seventeen published official series have no download behind them.** They come from the fall study's files, and only four study series are collected again. With the refresh running on the 3rd of each month, they hide on these runs unless an adapter is added: January 2027, Hong Kong Cost of living and Environment, London Cost of living and Housing; February 2027, Hong Kong Economy, Housing and Transport, London Economy and Safety, New York Cost of living, Environment, Housing and Transport; March 2027, Hong Kong Health, New York Health and Safety. London Education lasts until 2028.
- **N5. Search and news go stale on known dates if nothing new is collected.** Search data to November 2026 hides on the March 2027 run (deadline 2027-02-28). Hong Kong and New York, whose pulls end in October 2026, hide on the February 2027 run. News to November 2026 hides on the March 2027 run. Search has no route that runs without the machine the pulls were made on. With `auto_merge_main: false`, each month's data pull request into `main` waits for a merge, and stale figures stay live until then.
- **N6. Search rests on two pulls per request.** The target is three. 31 term sets in the 72 cities are within one point of the 10% line (34 across all 121 staged cities), so a third pull could move some across it.
- **N7. Hong Kong's and New York's search shares use the study's twelve term sets as the denominator; the other 72 cities use nine.** The data files say so. The site does not compare search shares between cities, and rankings leave attention out, so no page sets the two kinds side by side.
- **N8. Described stretches before 2015 are in the data files and not on pages.** 233 stretches on published pairs are stored. Pages describe 136 of them. The other 97 all end before January 2015, where the charts begin. Every one shown matches a stored stretch, carries the chance caveat, and none says "confirmed".
- **N9. One share differs by a rounding artifact.** Hong Kong, Environment, search: `opposite_share` is stored as 0.396078 (101 of 255) and recomputes as 0.394531 (101 of 256). One month's change is zero in the pipeline's arithmetic and 7e-18 in the file's values.
- **N10. The US unemployment ranking** says "Each figure is the average of the twelve months ending in the same month". October 2025 has no figure for any of its cities, so each is an average of eleven months. The issue pages say so ("one of its months has no figure"); the ranking page does not.
- **N11. `/ankara/environment/`** reads "0.3% of tracked searches were about the environment in the year to November 2026, down from 0.3% the year before." The two figures round to the same value and the direction word is kept.
- **N12. "Score" has two senses on the site.** The front door says nine staves "make a city's score", in the musical sense, and the methods page says "No overall score."
- **N13. Small wording points.** `/methods/`: "Start with what the city's statistics office publishes" (New York's unemployment rate is from a federal office). The technical page's table gives the alignment check as "Matched periods at least 8" and leaves out the 48 months. The same page says a line "whose largest deviation would pass 2.7 is scaled down"; the city score uses 2.7 and the issue page's stave uses 3.3. `/report/` says "every report is read", which one maintainer will have to keep.
- **N15. Zagreb's unemployment rate repeats 11.88 for 2013 to 2016.** Four yearly figures identical to two decimals, with no flag in the source. The series is published. The years its page compares are 2024, 2023 and 2019, which the repeat does not touch.
- **N14. Text that goes away at the freeze.** As committed, "Check still open: Updated within its expected lag." is on 129 issue pages, "Checks still open: …" on 52, and a "Preview" paragraph on 133 pages (127 city pages, three rankings and the limits, methods and technical pages), one of which says the thresholds "are not frozen" though every block of `gates.yml` is. None of it is in the rehearsal build.
- **N16. The technical page prints a field description as text** (found in the final rerun). Under "Who labels the news", each of the nine city blocks reads "How often the labeler, which saw only the headline words in each web address and GDELT's topic tags, agrees with three independent models that read the real headline and opening lines." That is the fragment B5 found on Limits, still printed here, and each block ends "consistency.by_language has every language", which names a field of the data file.
- **N17. The "drafted with a language model" line on the study's cities** (found in the final rerun). It is on every issue page that lists its searches, including 14 for Hong Kong and New York. Those two cities use the fall study's term sets, fixed in its pre-registered methodology (Appendix B). Their search files carry the study's provenance note and not the "drafted" note the other 72 files carry. How the study's sets were written, and whether a speaker checked them, is not recorded in this repository, so the line was not checked for those two cities.
- **N18. `manifest.json` still says `"basis": "study"`** (found in the final rerun). The manifest lists every data file, most of them built from the pipeline's own downloads. The field is not defined in the data contract and carries no note, and no page shows it.

## The known items, judged

| Item | Judgment |
| :-- | :-- |
| New York Economy news at 15.1% in the latest month against 3.4% the year before | An artifact of one story at an outlet with one story that month (F1). |
| Ciudad Juárez Transport, a similar late jump | Juárez's news is not published, so the figure is on no page. Not examined further. |
| Melbourne's outlets | F3. The panel passes as coded; "local news" describes it loosely. |
| Tunis's English group of 170 stories | The page states the sample by language. The city passes only on the weighted estimate (B4). |
| Search terms drafted by a model and unchecked by speakers | Said in the data files, on no page (F8). |
| Stale dates | Confirmed from the rule: search from the March 2027 run, Hong Kong and New York from February 2027, news from March 2027 (N5). |
| "Check still open" for four cities' news on Status | Madrid is cleared by its rescore. Genoa, Islamabad and Vilnius stay after the freeze (B1). |
| Cities with only old official figures | Hidden as past their expected update, as the rule requires. 14 cities whose every official series is hidden still carry the line "Official statistics for …" (F6). |
| Only the study's cities may be called "scored" | Two sentences use "scored" of every city (B2). The changelog and About use it correctly of the earlier version. |
| The fall study is finished | Read as evidence. Nothing in it was changed. The site's copy of its data is identical to the study's. |

## Gates

Nothing published fails a gate as coded: the published sets of official series, news issues, search sets and alignment pairs were each derived again from the checks and match the data.

No value in a block of `gates.yml` changed after that block was marked frozen. Commit dates are UTC.

| Commit | Date | Change |
| :-- | :-- | :-- |
| `9e071584` | 2026-12-07 | Starting values: 5 years of history, grace 0; 3 outlets, 300 stories, 85%, 0.61; 10% zero months; 48 matched periods. |
| `a9765f3c` | 2026-12-07 | Search area: city or named metro area. |
| `6c2acdd2` | 2026-12-07 | Official block marked frozen; grace moved from 0 to 1 month in the same commit, with its reason. |
| `85502ea7` | 2026-12-08 | News block marked frozen; stable-panel check added in the same commit. |
| `6006899f` | 2026-12-08 | Alignment block marked frozen; 48 periods restated as 48 months and 8 periods in the same commit. |
| `b885f5d1` | 2026-12-13 | Search block marked frozen. Its values are unchanged since 2026-12-07. |

`thresholds.yml` has one commit and has not changed. Rules outside `gates.yml` that also decide what is published were added later, each with an entry in `DECISIONS.md`: the floor on a set's own search index in `search/pulls.yml` (2026-12-08) and the outlet-panel rules in `news.yml` (2026-12-12). `4648ea29` adds pilot settings to `news.yml` and `models.yml` that reach no published figure. `c27b076e` adds Madrid's score to the news inputs and changes no setting.

The top-level `frozen` flag is still `false`. Setting it is launch-checklist step 3.

## The launch checklist, line by line

| Line | Checked by | Result |
| :-- | :-- | :-- |
| Publish v3, not v2: disable the v2 workflow, set `OCH_V3_LIVE`, run "v3 deploy" | Reading `v3-deploy.yml`, `deploy-frontend.yml` and `DEPLOY.md` | The v3 deploy job runs only on `main` with the variable set. The v2 workflow runs on every push to `main`, so the merge of v3 will publish v2 once more, and any later push will again until it is disabled. The documented order (merge, disable v2, set the variable, run v3 deploy) is consistent with the files. Not run. |
| Refresh schedule and `auto_merge_main` | Reading `v3-refresh.yml` and `refresh.yml` | The schedule fires on the 3rd of each month once the file is on `main`. `auto_merge_main` is `false`; the checklist recommends on. With it off, late figures stay live until someone merges (N5). Undecided. |
| Freeze the gates, rebuild, check for "check still open" and "Preview" | Rehearsal build | The freeze hides every voice that fails a gate, and the build passes validate and trace. "Preview": 0 pages. "Check still open": `/status/` (B1). The freeze also removes 71 pages and six cities (F7), and leaves the note in `status.json` (F7). |

At `0de5b162`, and again at `4f7355fb` and `95b0fc30`, the rehearsal shows "Check still open" and "Preview" on 0 pages. The freeze still removes 71 pages (1,687 to 1,616) and the pages of the same six cities, which Status now lists, and `status.json` now says the gates are frozen.

## What was not checked

- **Agreement (kappa) and the weighted about-the-city share.** They need each checking model's answer for each sampled story, which the repository does not hold. The sample rows, their languages and the per-outlet shares were checked; the weighting and the agreement figures were not.
- **Anything at the level of single news stories.** Which stories were collected for a city, the city filter, the labels. Those files are not in the repository. The audit starts from the monthly counts per outlet.
- **The gap test's p-values**, beyond rerunning the pipeline's own seeded run. The intervals had a second opinion; the p-values did not.
- **Three Hong Kong series collected again from DATA.GOV.HK** were not compared with their raw downloads. Two of them (Safety, Education) are hidden as late in the rehearsal build.
- **No figure was compared with a publisher's live website.** Official values were compared with the downloads stored in the repository. The screen for values that cannot be true covers repeats and large jumps in the official series only. A figure that is wrong at its source and looks ordinary would pass every check here.
- **The lines drawn on charts and the month-by-month tables.** The trace test ties each number to a data file; this audit did not check them a second way.
- **City pages** were read for six cities. Their sentences come from the same code as the issue pages, which were checked in full.
- **Share cards, the search index (`find.json`), the design page.**
- **Accessibility and performance.** Covered by the browser audit in `AUDIT.md` and by CI. Not rerun here.
- **Deploying, the refresh workflow and repository settings.** Read, not run.
- **In the final rerun:** the news, search and alignment recomputations were not run again, because their data files are unchanged since `c27b076e` apart from two panel names and Sofia's excluded alignment pair. The Playwright and Lighthouse suites were not run here; CI runs them.
- **At `95b0fc30`:** how the pages look on a phone. This audit reads what the pages say, not how they are laid out; the design review and the browser suite cover the layout. The official recomputation and the screen were not run again, because `v3/data` and the official code are unchanged since `4f7355fb`.

## How to repeat it

The audit's scripts are kept with the project's working files, not in this repository, so this pull request stays a change to documents only. Each check above states its rule closely enough to be written again: the news share is the per-outlet share averaged with equal weights; the search share is each set's ratio to the Economy set, averaged across pulls, over the sum of all ratios; an alignment pair is the correlation of yearly changes matched at each official period with a window that needs three quarters of its months; a sentence's direction word follows the 5% rule in `v3/site/src/config/site.ts`.

The rehearsal: set `frozen: true` at the top of `v3/pipeline/config/gates.yml` in a scratch copy, run `python -m och_pipeline build`, then `validate`, then build the site and run `trace`.

## Rerun on the final head

| Date (UTC) | `v3` head | What was run | Result |
| :-- | :-- | :-- | :-- |
| 2026-12-13 | `b885f5d1` | Everything above | As reported |
| 2026-12-13 | `4648ea29` | `git diff` of `v3/data` and `v3/site` against `b885f5d1`; pipeline build, validate and tests; the freeze rehearsal's data build | `v3/data` and `v3/site` are unchanged, and the site is built from those two folders only, so every page check above carries over. The build reproduces the committed data files exactly and they match the contract. The rehearsal's data is file for file the same as at `b885f5d1`. 579 tests pass. |
| 2026-12-13 | `c27b076e` | Madrid's rescore changed `cities.json`, `methods.json`, `manifest.json` and the news scores. Run again: pipeline build, validate, tests, both site builds and both traces; the news recomputation, count gates, published set and about-the-city sample; the Status grid; all 833 issue-page sentences; question pages, rankings, titles, "where the lines parted" sentences, counts in words; every quote in this report | The build reproduces the committed data. 579 tests pass. Trace: 1,688 pages and 93,520 numbers as committed, 1,617 pages and 90,571 numbers frozen, 0 problems in each. Three things changed and are written into the report above: Madrid's news reads "Hidden: a check failed" (51.5%), so B1 is down from four cities to three; `news_pull` counts 108 cities checked; the limits page says "9 of the 108". Nothing else in the findings moved. Official, search and alignment data files are unchanged since `b885f5d1` and were not recomputed again. |
| 2026-12-13 | `99523a92` | Not a full rerun. `v3/data` differs from `c27b076e` only in the name of two outlet panels. Recounted that name from the monthly counts; ran the screen for values that cannot be true (official data files are unchanged since `b885f5d1`) | The panel name now reads "14 local outlets, 7 of which rarely cover any of the nine issues" for Melbourne and "13 local outlets, 1 of which rarely covers any of the nine issues" for London. The recount agrees with both, and no other published city has such an outlet. F3's quote above is the wording at `c27b076e`. The screen's results are in F11, N15 and the table under "Official figures". |
| 2026-12-13 | `f825aa67` | Pull request 64 (launch fixes) changed templates and wording across the site and one line of the data build. Run again: pipeline build, validate, tests and lint; both site builds and both traces; the official recomputation (Eurostat, BLS, FBI, EPA, ACS, UK, the study's series, facts) and the screen; every issue-page sentence, the question pages, rankings, titles, the Status grid and its late list, "where the lines parted", counts in words, every city and issue page's description, the outlets named as missing from the checked sample, every quote in this report; the front door, Methods, Limits and About read sentence by sentence against the data. The news, search and alignment data files are unchanged since `c27b076e` except two panel names, so their recomputations were not run again. | The build reproduces the committed data and matches the contract. 681 tests pass; ruff passes. Trace: 1,688 pages and 93,489 numbers as committed, 1,617 pages and 90,519 numbers frozen, 0 problems in each. Official: 0 differences. Page checks: 0 differences. B1, B2, B4, B5 and F3 to F10 are fixed, B3 is fixed except the headline, and F1 and F2 are disclosed; detail in "Where each finding stands". F12, F13, N16 and N17 are new. |
| 2026-12-13 | `0de5b162` | Pull request 67 left out Sofia's murder counts for 2010 to 2025 and made a count of 1 take the singular unit. Its tree is identical to that pull request's head, `6141523c`. Run again: pipeline build, validate and tests; both site builds and both traces; the official recomputation and the screen; the same page checks as on `f825aa67`. | The build reproduces the committed data and matches the contract. 686 tests pass; ruff passes. Trace: 1,687 pages and 93,470 numbers as committed, 1,616 pages and 90,496 numbers frozen, 0 problems in each. Official: 0 differences; Eurostat now has 4,233 values, the 16 Sofia years fewer. The screen runs on 340 published series: 20 repeats and 14 jumps, Sofia in neither, and no run of murder counts of 1. Two lines of the facts script's output are artifacts of the script, the same as on `f825aa67`: UK periods named like "Jan 2004-Dec 2004" sort out of order as text, and two backup series' history lengths differ from the script's by 0.1 year (12.2 against 12.3, 14.2 against 14.3). Neither reaches a published figure or a gate. Page checks: 0 differences on 337 question pages, 345 official sentences, 487 news and search sentences, 219 ranking rows and the Status grid (182 late series). The front door, Methods, Limits, About, alignment and technical pages read word for word as on `f825aa67`. F11 is fixed. |
| 2026-12-13 | `4f7355fb` | Pull request 66 (browser tests only), 68 (the front door's story stylesheet) and 70 (London Health's plain page, F12 and F13, the data-file notes). Run again: pipeline build, validate, tests and lint; both site builds and both traces; a page-by-page comparison of the frozen build with the one at `0de5b162`; the issue-page sentences, question pages, rankings, titles, the Status grid, descriptions and the outlets named as missing from the sample; the notes in every data file. | The build reproduces the committed data and matches the contract. 688 tests pass; ruff passes. Trace: 1,687 pages and 93,466 numbers as committed, 1,616 pages and 90,492 numbers frozen, 0 problems in each. The same pages exist in both frozen builds. Two read differently: `/london/health/` is now the plain page (London has no official Health figure because the source could not be collected; news and search are hidden for the reasons given, both true), and the technical page's 85% row (F13). The front door and the data page changed in markup only, and their text is the same. Every page check: 0 differences. F12 and F13 are fixed. |
| 2026-12-13 | `95b0fc30` | Pull request 73 (the phone revision) changed templates, scripts and styles in `v3/site`; pull requests 69, 71 and 74 (the news pilot report, method spec and panel trial) changed news code, config and tests only. `v3/data` is unchanged since `4f7355fb`. Run again: pipeline build, validate, tests and lint; both site builds and both traces; a page-by-page comparison of both builds with the ones at `4f7355fb`; the issue-page sentences, question pages, rankings, titles, the Status grid, descriptions, "where the lines parted" and the outlets named as missing from the sample, each compared with its output at `4f7355fb`; every new label checked against the data; the strings the new scripts write; the front door, Methods, Limits, About and alignment pages word for word; the frozen build searched for "check still open", "Preview" and claims of a gap. | The build reproduces the committed data and matches the contract. 840 tests pass (the new ones are news tests); ruff passes. Trace: 1,687 pages and 93,466 numbers as committed, 1,616 pages and 90,492 numbers frozen, 0 problems in each, the same counts as at `4f7355fb`. The rehearsal changes the same four data files. The same pages exist in both frozen builds, and no line of text was removed or reworded on any of them; four kinds of text were added, all labels. Every page's city list now has a field to find a city by name and two groups, "With news or search" (78 cities) and "Official figures only" (47): each city is in the right group by the voices `cities.json` publishes, and its listed voices match. Each open stave now shows the first and last years of its score (616 staves): every pair matches the first and last year of that page's score axis and sits at the same place. `/status/` repeats its column headings eight times down the grid, in the same order as the top row, and the grid's 1,250 cells read as before. `/alignment/` adds a "Back to the cities" link to each of 41 city sections, and its target exists. The only text the new scripts write is "Show every city" and "Fold the list"; none writes a number. The front door, Methods, Limits, About, find, data and rankings pages read word for word as at `4f7355fb`. "Check still open", "Preview" and "not frozen": 0 pages. No sentence claims a gap. Every page check: the same output as at `4f7355fb`. Nothing in the findings moved. |

This is the last run before launch, on `95b0fc30`. Nothing found blocks launch: Cayden kept the front door headline (B3) on 2026-12-13, and every other blocking finding is fixed. Open and not blocking: F1 and F2 (disclosed on the pages; their method changes wait for the January pilot) and the notes. If `v3/data` or `v3/site` changes before the freeze commit, the page checks and the rehearsal have to be run again and this table extended.
