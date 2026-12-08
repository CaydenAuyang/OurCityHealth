# v3 decisions

Decisions made by the build threads under Cayden's standing rule of 2026-12-07: decide,
write the decision and its reason here, keep going. Newest first within each section.

## News (Thread 5)

- 2026-12-08. **National dailies excluded from London's panel.** The Express, Telegraph,
  Sun and Metro passed the rule because they are based in London, but they are national
  papers; the Mail, Mirror and Guardian were already out on share, and the national
  weeklies were excluded. Items already labeled for these outlets are dropped at build
  (the panel file is the record). London keeps the Evening Standard, MyLondon, City A.M.,
  Londonist, LBC and the borough titles.
- 2026-12-08. **One Newsquest title for London, borough papers included.** The cap keeps
  This Is Local London and drops Ham&High, the Hackney Gazette, the Newham, Ilford and
  Romford Recorders and others. They are real borough papers, but they run one shared
  London feed, and counting them separately would overstate the number of independent
  outlets. Kept as decided.
- 2026-12-08. **Test-city panels were reviewed by hand; other cities are not.** About 90
  exclusions came from reading the three test cities' candidate lists (trade titles,
  entertainment and lifestyle magazines, fan sites, listings, aggregators, places of the
  same name abroad). For the other cities the safeguards are the rule itself, the
  exclusion list as it stands, the 85% about-the-city gate and per-category validation.
- 2026-12-08. **Test-city labeling ran without a Console balance check.** The batch was
  estimated at $5.70 (158,222 items) against $144.67 of Ultra credit read earlier the same
  day; the Mac's browser profile for the Console was not reachable. Nothing can be billed
  beyond the credit with auto-reload off.
- 2026-12-07. **Panel stability check before any news category publishes** (Cayden's
  requirement). Shares were already per outlet, then averaged across the outlets present
  that month. Every month where the set of outlets changed is now marked in the news file
  (`method.breaks`). Each city and issue is compared with a series built only from outlets
  present in 90% of months. "Disagree" is defined in `gates.yml` (news.stable_panel): the two
  12-month rolling means correlate below 0.8, or the latest 12-month change, the figure the
  page shows, points different ways (changes under 10% of the level count as no change).
  Why these: the page shows a 12-month level and its change, so the check tests exactly
  that; rolling means are used because a single outlet's month is noisy, and 0.8 is a
  conventional bar for "the same series". With fewer than two steady outlets nothing can be
  checked and the city's news stays hidden. The comparison is in VALIDATION.md.
- 2026-12-07. **Presence rule lowered from 90% to 50% of months.** GDELT stopped reading
  the Evening Standard for 24 months, amNY for 31, the Staten Island Advance for 30 and The
  Standard (Hong Kong) for 24, so at 90% every strongest local in the three test cities was
  out and syndicated feeds with steady volume got in. Continuity is still enforced where it
  matters: the publishing gate needs three outlets present in every month since 2020.
- 2026-12-07. **Publishers are read from the outlets' own home pages.** A hand list could
  not keep up: the fourth London run picked 11 more Newsquest titles from outside London.
  Publishers name themselves in their footers ("Newsquest", "Reach plc", "Schneps Media"),
  so `news publishers` reads each eligible outlet's home page once and records the match.
- 2026-12-07. **Not local news, excluded:** OK! magazine, Digital Spy, Artdaily, the
  Architects' Journal, and Harringay Online (a community forum).
- 2026-12-07. **One outlet per publisher.** The third London run picked 13 Newsquest titles
  out of 15, carrying one shared London feed (two are not London papers: Ludlow and Greater
  Manchester). Counting them as 13 outlets would overstate both the 3-outlet gate and their
  weight, so a panel keeps the largest title of each publisher in `news_publishers.yml`.
  The map is hand-kept and grows when a panel shows the pattern.
- 2026-12-07. **Excluded:** aol.co.uk (aggregator), singtaousa.com (Sing Tao's US edition,
  not the Hong Kong paper), alarmeringen.nl (Dutch alert feed).
- 2026-12-07. **Hong Kong's panel balance is described, not corrected.** Three of its five
  rule outlets are Beijing-aligned. The rule chooses by coverage, not by stance; choosing by
  stance would be an editorial judgment the method avoids. The method note says so and the
  page lists the outlets.
- 2026-12-07. **Home share lowered from 35% to 25%.** After the borough fix, the New York
  Daily News is New York's most covered city outlet with 89% of its places in the US, but
  only 26% of its city items name New York because it also covers the nation. National
  papers stay out at 25% (Mirror 25%, Guardian 23%, Daily Mail 23% for London). This is a
  panel rule, not a publishing gate; the 85% about-city gate is unchanged.
- 2026-12-07. **Country-code addresses must match the city's country.** The second run
  still put a Polish, a Brazilian and two Dutch sites in London's panel with 50-69% of their
  places in the UK; GDELT's place matching cannot catch that, the web address can. Endings
  sold as generic names (.io, .tv, .fm, .cc) are ignored. Raising the home-country bar to
  75% instead was rejected: it would drop Hong Kong's own papers, which name mainland places
  often.
- 2026-12-07. **Three more excluded hosts:** a Guadalajara (Spain) paper and a Manhattan,
  Kansas radio station that GDELT places in London and New York, and a Saint Petersburg host
  with four months of items placed in London and New York.
- 2026-12-07. **Outlet panels match boroughs to their city.** The first discovery run found
  no rule outlets for New York or Hong Kong, because the gazetteer lists Brooklyn, Manhattan,
  Queens, the Bronx, Kowloon and Victoria as cities of their own and each place went to the
  nearest one. `config/news_city_parts.yml` lists 35 entries that lie inside another city's
  own boundary; for news they count as that city and get no news of their own. Neighbouring
  cities (Giza, Guarulhos, Incheon) stay separate.
- 2026-12-07. **A place counts only inside the city's own state or province.** GDELT's
  first-level area code must match the city's most common one, so Newark does not count as
  New York and Shenzhen does not count as Hong Kong. Same rule in discovery and in the
  article filter.
- 2026-12-07. **City-states match GDELT's country entry.** GDELT often places "Hong Kong",
  "Singapore" and "Macau" as countries, not cities, so that entry counts for the city.
- 2026-12-07. **Home-country check, 30%.** An outlet joins a panel only if at least 30% of
  its items that name any place name a place in the city's country. A Polish and a Spanish
  paper topped London's first list because GDELT put many of their places in London.
  30% is a starting value, to be checked against the test cities' second run before
  `gates.yml` is frozen; it is a panel rule, not a publishing gate.
- 2026-12-07. **An outlet is a registrable domain** (`hk.on.cc` and `orientaldaily.on.cc`
  are one outlet, on.cc).
- 2026-12-07. **Excluded hosts added:** stock-exchange announcements (investegate.co.uk),
  share-price chatter (lse.co.uk), market data (marketscreener.com), a financial newswire
  republisher (finanznachrichten.de) and TV listings (tvguide.co.uk). None is local news.
- 2026-12-07. **BigQuery can run in the cloud** when the secret `OCH_GCP_SA_JSON` holds a
  service-account key; otherwise it runs on the Mac as before. Every query still dry-runs
  first and runs under a byte cap.

### 2026-12-08: Chinese pages count characters, not spaces

The validation fetch kept a paragraph only if it had six or more space-separated words, and cut openings at 90 words. Chinese has no spaces, so almost every Hong Kong Chinese-language page came back with no opening and counted as unreadable (on.cc 0 of 78, takungpao 0 of 67). Reason for the change: the rule measured the script, not the page. Now two CJK characters count as one word, close to the usual ratio for Chinese text, so a Chinese opening is about 180 characters. `news fetch --retry-unreadable` drops the stored unreadable rows and fetches them again. hket.com and news.mingpao.com refuse the request (403) and stay short; if their cells stay below the sample size, the validation report says so.

### 2026-12-08: A language group too small to sample does not decide a city

Hong Kong's labeled items include a few in languages other than English and Chinese. They form an "other" group, and the validation draw found one readable item in it. A category passes in a city only when it passes in every language group, so that one item would have failed every Hong Kong category, and scoring crashed on it. Rule now: a group with fewer labeled items than `min_language_items` (3,000, the size a language needs to be its own group) is scored and reported, but does not decide whether a category passes. Reason: a group that small cannot be sampled to the 300 the method asks for, and it carries too little weight to move the series. London's "other" group (283 sampled items) decides only if its labeled pool reaches 3,000; the validation report states which way it went. The validation report states the group's size and that it did not decide.

### 2026-12-08: Test-city results, and the gates are frozen

Score and build on the three test cities (validation report: `v3/docs/news/VALIDATION.md`, gates table: `v3/docs/news/GATES.md`):

- New York passes the news gate (94.0% of sampled items about the city, median 476 labeled items a month, at least 5 outlets every month). Economy, Housing, Transport and Governance publish. Safety, Environment, Health and Education pass validation but fail the stable-panel check, so they are hidden. Cost of Living fails validation (kappa 0.52).
- Hong Kong fails on share about the city: 81.9% against 85%. Outlets (at least 7 every month) and volume (median 818) pass. On the Chinese side Economy, Transport, Environment, Education and Cost of Living fall below kappa 0.61.
- London fails on share about the city: 83.3%. Every issue also fails the stable-panel check: only two outlets are present in 90% of months, and their series does not track the panel's.

Decision: no gate moves. Cayden's rule is that a gate never moves to let a test city pass, and there is no reason other than the result to move any of these. `gates.yml` is set to `frozen: true` before any other city runs. Hong Kong and London keep their news data files with `published: false` and the reasons in each file's `gate` block.

### 2026-12-08: Tests follow the pipeline's figures, not the study's

Three tests compared the news and validation files with the fall study's published numbers. Once the pipeline's own aggregates are in `v3/pipeline/inputs/news/`, the news files come from those instead, so the tests now recompute every monthly share from the label counts (independently of the build code), check each category's kappa against the scored languages that decide the city, and pin the new gate results. `method.labeling.items_labeled` now gives the city's own count; it was showing the total for all three cities.

### 2026-12-08: Leipzig's gazetteer row is named after a district

The v2 gazetteer names Leipzig's row "Großzschocher" (a district in the south-west of the city) while carrying Leipzig's population, 597,493. `gazetteer.NAME_FIXES` gives it its name, so its id is `leipzig`. The id was never published, so no published id changes.

### 2026-12-08: All-cities BigQuery pull went $0.78 over the approved amount

Cayden approved up to $6 on his card beyond the Cloud credit. The pull ran four queries at list price ($6.25 per TiB, December free tier already used): main extract 1.43 TB $8.14; city filter, cleaning and duplicates 400 GB $2.27; sample draw 38 GB $0.22; monthly counts 8.6 GB $0.05. Total $10.68. With $3.90 of credit left, about $6.78 falls on his card, $0.78 over. Cause: `--cap-usd 9.8` capped each query, not the step, and the city-filter step scales with the number of cities (it was $0.03 for three). Fix: `--cap-usd` is now one budget for the whole step; each query is capped at what is left (`run.Budget`, tested). Cayden was told the same day. No further BigQuery query is needed for labeling.

### 2026-12-08: All-cities labeling, first credit cycle

Submitted 10 batches: 48 cities, 3,404,340 items, estimated $122.73 on this cycle's Ultra credit (approved amount $128, leaving a $10 margin under the logged balance of about $138.49, because the Console balance could not be read). Hong Kong and New York are fully labeled from the test run; 122 cities wait for the next cycle (about 5.2 million items, roughly $190 at the test run's rate).

The planner put cities with the most items first, not the most people, so Tyumen and Omsk went ahead of Singapore. Cayden asked for the largest cities first, which reads as population. The submitted batches stay (cancelling would waste what has already been processed, and the next cycle should cover almost every remaining city anyway). From the next run, `plan_by_city` orders by gazetteer population. Shenzhen has fewer than three panel outlets, so it is not in the news pull at all.

### 2026-12-08: Validation samples only for cities that pass the count checks

The news gate has two checks that need only label counts (3 or more outlets every month since 2020-01, and a median of 300 or more labeled items a month) and one that needs the validation sample (85% about the city). A city that fails a count check cannot publish news whatever its sample says, so `news draw` for the all-cities run first runs the count checks (`precheck_all.json` on the Mac) and draws samples only for the cities that pass. Reason: each validation item costs three coder calls and a page fetch, and the coders' credits are limited. The three test cities keep their test-run validation.
