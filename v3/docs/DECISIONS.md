# Decisions

Cayden's standing rule (7 December 2026): a thread decides technical, design, data and wording questions itself, writes the decision and its reason here, and keeps going. He is told afterwards.

How to add one: put it under your thread's heading, newest last, as one line with the date, the decision and the reason. If a later decision replaces an earlier one, say so in the new line and leave the old one in place. Decisions Cayden made himself are marked "(Cayden)".

## Thread 2: design system and city pages

The full reasoning, with test results, is in `DESIGN.md`. This is the list.

- 2026-12-07 · The concept is the city score: nine staves, three voices on each, drawn against each voice's own average since 2015. Reason: official figures, news shares and search shares have no common unit, and a shared axis in real units would need two scales on one chart, which misleads. Cayden signed off the idea. Later the same day he withdrew the sign-off for how the pages look, and an art direction thread is redrawing the city page and the front door (`DESIGN.md` section 14).
- 2026-12-07 · A card's headline uses the same measure as the line on its chart: a 12-month average beside a 12-month-average line, the latest year beside an annual line, the yearly change beside a price index (Cayden). Reason: one month against one month beside a smoothed line can point the other way and looks like a contradiction.
- 2026-12-07 · The typeface is Overpass, self-hosted, with Newsreader for quoted headlines only. Reason: of the faces tried, its tabular figures were the cleanest at small sizes, and self-hosting keeps every request on our own origin.
- 2026-12-07 · The news voice is `#C27D00` on light pages, not the brief's Sodium `#FFB23F`. By night search is `#5B9BF0` and the gap color is `#F0679A`. Reason: Sodium has 1.66:1 contrast as a line on the Daylight background, and the final trio passes the color-vision checks recorded in `DESIGN.md` section 3.
- 2026-12-07 · Charts are SVG written at build time with HTML labels. City and issue pages use no canvas and no WebGL. Reason: the page stays sharp at every width, works without script, and ships under 3 KB of script against a 150 KB limit.
- 2026-12-07 · The build publishes `v3/data/` unchanged under `/data/` and the playhead reads its values from those files. Reason: the trace test cannot check a number a script writes, and copying the series into each page made a city page four times heavier.
- 2026-12-07 · In preview, a voice that fails a check still under calibration is drawn with a "check still open" note. At launch the gates are frozen and every voice that fails one is hidden, with no site change (Cayden). The step is on the launch checklist in the repo's `CLAUDE.md`.
- 2026-12-07 · A voice that fails a check Cayden has already ruled on is not drawn even in preview: a search area wider than a named metro area, and a share of stories about the city under the rule. Reason: those results will not change with calibration, so showing them as "open" would mislead. The list is `decidedChecks` in `v3/site/src/config/site.ts`.
- 2026-12-07 · Credit lines: an issue page shows the source's own credit wording under the headline figure and under Sources with its terms of use. The city page lists each distinct credit line once under the score. Where a source sets no wording, the line is "Source:" and the publisher's name. Reason: several licenses require an acknowledgement where the figure appears, and eight repeated lines on a city page would bury the figures they credit.
- 2026-12-07 · The site reads data contract 1.1 and 1.2. Reason: pull request 7 changes the license field and adds cities with official figures only, and the pages should not break on the day it merges.
- 2026-12-07 · A rate below one is written with two decimal places, and axis labels take as many places as their step needs. Reason: 0.16 against 0.15 read as "0.2, up from 0.2".
- 2026-12-07 · Browser checks run against a plain static server (`v3/site/tests/serve.mjs`), not `astro preview`. Reason: the preview command detaches from the test runner in CI-like shells, so the runner believed the server had died.
- 2026-12-07 · The site study covers fourteen sites, not twelve, and leaves out three Awwwards winners that could not be opened from the capture network. Reason: two extra sites were captured to make up for them, and the notes say which were skipped.

## Thread 4: official data at scale

The method and evidence are in `v3/docs/feasibility/`. This is the list.

- 2026-12-07 · Downloads run in GitHub Actions, triggered by a tag in a commit message (Cayden). Reason: the cloud sandboxes cannot reach statistics sites.
- 2026-12-07 · Adapters in the brief's order: World Bank baseline, United States (BLS, EPA), United Kingdom (ONS through Nomis, OHID), then Eurostat. Reason: the brief's order, and each answered without a key.
- 2026-12-07 · US cities are matched to Census places by name and nearest point within 75 km. Reason: San Francisco's Census interior point is 54 km offshore; 75 km clears it without matching any other city wrongly (tests check the matches).
- 2026-12-07 · Metro-area series (CPI, air quality) are labeled with scope "wider". Reason: they cover suburbs too, and a page must say so.
- 2026-12-07 · Eurostat's release lag is 24 months. Reason: values for 2024 were in the November 2026 release.
- 2026-12-07 · A source counts as licensed only if its terms let a free, non-commercial site show the figures (reuse "open" or "non_commercial"). Reason: the brief's license check, read against what this site is.
- 2026-12-07 · Official gate: `stale_grace_months` 0 to 1, then frozen; kept at 1 (Cayden). Reason: data are refreshed monthly, so a release that lands just after a refresh cannot appear until the next one.
- 2026-12-07 · New York unemployment comes from BLS (series LASCT365100000000003), not data.ny.gov (Cayden). All 608 months the study had are equal; BLS adds October 2026.
- 2026-12-07 · A failing Hong Kong study series is replaced by its DATA.GOV.HK copy where one exists, used under DATA.GOV.HK's terms (Cayden). Where none exists, a permission request is drafted for Cayden to send himself.
- 2026-12-07 · Strings with commas in adapter config are quoted, and a test checks the keys. Reason: an unquoted comma cut "per 10,000" to "per 10" on 56 city pages.
- 2026-12-07 · `baseline.json` cities carry the GeoNames population from the v2 gazetteer, for sizing the globe's lights only. Reason: the front door asked for it; the figure is never printed.
- 2026-12-07 · A refetched study series replaces the study's values only in the official files; the study reproduction keeps reading the study's own rows. Reason: the reproduction tests prove the published study, which must not change.
- 2026-12-07 · Hong Kong crime uses the police's "Police in Figures" data on DATA.GOV.HK (2013 to 2024) and HKDSE uses HKEAA's Table 3d on DATA.GOV.HK (2017 to 2025); both lose their latest year and are hidden as stale until the open copies catch up. Reason: Cayden's rule to use the open copy where one exists; every overlapping year equals the study's.
- 2026-12-07 · New York Education stays on InfoHub (hidden on license). Reason: the NYC Open Data copy stops at the class of 2023, so it would only swap "license" for "stale".
- 2026-12-07 · Downloads now run from the cloud directly (Cayden turned on full network access); the Actions job stays as a backup. A BLS answer saying its daily limit is reached no longer overwrites a stored good answer.
- 2026-12-07 · The Census survey's median rent is the main Housing series only where BLS prices no metro; elsewhere it is the backup to CPI rent. Reason: CPI is monthly and fresher; the survey covers every city, so it fills the gap without replacing a better series.
- 2026-12-07 · Commuting time is marked as broken from 2021. Reason: the survey's commute figures exclude people who work from home, and that share jumped in 2021, so years either side are not comparable.
- 2026-12-07 · US crime is the FBI's monthly violent offenses for the city's own police agency ("<city> Police Department" among City agencies), with four agencies set in config (Jacksonville, Nashville, Charlotte, Las Vegas) and Charlotte and Las Vegas marked as covering a wider area. Each agency's move to NIBRS is marked as a break. A month with no report or a zero is left out. Reason: the agency is the area the count describes, and a zero from a big-city force means no report, not no crime.
- 2026-12-07 · Source checks draw ten values from each source an adapter reads (the US adapter reads four), not ten per adapter. Reason: with ten per adapter, BLS's 16,000 values crowd out the other sources and a broken Census or FBI reader could pass unseen.

## Search (Thread 6)

- **2026-12-07 · Trends pulls stay on Cayden's Mac.** With full network access the cloud reaches
  trends.google.com, but Google answered 429 to the data request on the first try and again
  75 seconds later (Tokyo and Seoul, request A). A home connection gets through. The pulls
  move off the Mac only if the Trends API application is accepted.
- **2026-12-07 · Trends comparisons capped at 100 characters.** Google answered Error 400 to
  Brussels request B, whose longest comparison was 122 characters; every request that worked
  had 100 or fewer. Terms are dropped from the end of a set until it fits (`max_item_chars`).
- **2026-12-07 · Lima left unmatched.** Google's list has "Lima Region" (PE-LIM) but no area for
  Metropolitan Lima, and the Lima Region government excludes the city. 13 cities have no
  city-level area in Google's list and publish without search (see SEARCH_AREAS.md).
- **2026-12-07 · Two pulls minimum, three as the target, 20 hours apart.** Trends samples its
  data, so a single pull is noisy. The study averaged two; three halves the spread further at
  little cost. A file is written once every job has two.
- **2026-12-07 · Up to six terms per set, languages taken in turn.** Mixed-language cities
  (Brussels, Delhi, Nairobi) need terms in each language. Six keeps the strongest terms of two
  languages; the study used four or five in one or two languages.
- **2026-12-07 · Two requests per city with Economy as the reference.** Trends compares five
  items at a time; Economy is in every request so each set can be put on one scale, as in the
  study. Request A: Safety, Housing, Transport, Environment. Request B: Health, Education, Cost of
  living, Governance.
- **2026-12-07 · Excluded on purpose:** mainland China (Google blocked), North Korea (no public
  internet), Bremen (the state holds Bremerhaven), Caracas (the Capital District is one of five
  municipalities), Ho Chi Minh City, Haiphong, Da Nang and Can Tho (provinces merged in July
  2025), Nay Pyi Taw (union territory far wider; Burmese search split across two encodings).
- **2026-12-07 · Districts belong to their city.** Gazetteer entries that are parts of another
  city (Brooklyn, Kowloon, Üsküdar, Çankaya) get no search file of their own.
- **2026-12-07 · Search files are staged, not in v3/data.** The contract requires news,
  validation and gaps files for every city in cities.json, so new cities' search files wait in
  `v3/pipeline/staged/search/` until Thread 8 assembles the city.
- **2026-12-07 · City ids shared across threads** (`och_pipeline/gazetteer.py`): the v2
  gazetteer, ASCII slug, "-cc" on repeats, New York City kept as `new-york`.
