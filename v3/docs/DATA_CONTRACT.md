# Data contract

Contract version 1.9. This is what the pipeline writes to `v3/data/` and what the site reads. It fills in section 4 of `BRIEF.md`.

The pipeline is the only writer. Nothing under `v3/data/` is edited by hand, and a test fails if a file on disk differs from what the pipeline builds. The machine-readable form of this contract is the JSON Schemas in `v3/data/schemas/`, which the pipeline writes from `v3/pipeline/src/och_pipeline/contract.py`.

```sh
cd v3/pipeline
python -m och_pipeline build       # write v3/data/
python -m och_pipeline validate    # check v3/data/ against this contract
python -m och_pipeline trace --site ../site/dist   # check the built site
```

## What is in v3/data/ today

Hong Kong, New York and London's official and search files are built from the published data of the fall 2026 study "Measuring What Matters" ([CaydenAuyang/measuring-what-matters](https://github.com/CaydenAuyang/measuring-what-matters)), and say so in `provenance.basis: "study"`. Three of those official files hold a series fetched again from its publisher (Hong Kong safety and education, New York economy); their note names it. Hong Kong's and New York's search files hold index fields from Trends requests pulled for v3, one for each term set, once those are staged (since the staging of 2026-12-15); their note names the term sets and the days, and `provenance.inputs` lists every such download. From 1.9 the study's three requests are pulled for those two cities every month. Once all three have enough downloads of one range, and the shares computed from them agree with the study's published shares (`method.study_agreement`, below), the whole search file is built from those downloads with the study's arithmetic, and its provenance then says `basis: "pipeline"`. Until then, and whenever they do not agree, the file stays the study's, and its note says which of the two it is. London's search area is a region and is not pulled. Every other file's provenance says `basis: "pipeline"`: news and validation for every city, the other cities' official and search files, `alignment.json`, the gaps files, `baseline.json`, and `cities.json`, `methods.json` and `status.json`, which hold every city.

Thread 4 added official data for 107 more cities (`basis: "pipeline"`): US series from BLS and EPA, UK series from ONS (through Nomis) and OHID, and Eurostat's city statistics for European and Turkish cities. These cities have official files and no news or search files yet. Every city in the gazetteer also has country values in `baseline.json` from the World Bank. Raw downloads are stored in `v3/pipeline/inputs/official/` with a hash of each; the method and what is still missing are in `v3/docs/feasibility/`.

The news thread's own pull (`v3/docs/news/METHOD.md`) covers January 2020 to November 2026 for every city with an outlet panel. Since 1.6 the build takes news from that pull for every city, not only the three study cities, and writes a news file, a validation file and a gaps file for a city only while its news passes the whole news gate with at least one issue kept. Seven cities do today. Five of them have no official or search figures, so news is their only voice: they get a row in `cities.json` like any other city. The set is read from the gate results each time the data are built and is written nowhere else. A city whose news does not pass keeps no news series in this folder. What stays is the gate as measured (`voices.news.gate` in `cities.json`) and its line in `status.json`. Hong Kong and London are the exception because they are the test cities: their files hold the test run's record, marked unpublished.

The study files the build reads are copied unchanged into `v3/pipeline/inputs/study/`, with the study commit and a hash of each file in `MANIFEST.json`.

## Rules for every file

- **Cities** are named by `id`, which is also the URL slug and the folder name: `hong-kong`, `new-york`, `london`. An id never changes once published.
- **Issues** are named by the ids in `v3/pipeline/config/issues.yml`: `safety`, `economy`, `housing`, `transport`, `environment`, `health`, `education`, `cost_of_living`, and `governance` (attention only, so it has no official file).
- **Months** are `YYYY-MM`. Dates are `YYYY-MM-DD`.
- **Shares** are numbers between 0 and 1. A page multiplies by 100 to show a percent.
- **Missing is `null`.** A value is never filled in, carried forward or estimated. NaN is not allowed.
- **Figures copied from a source keep the source's precision.** Figures the pipeline computes are rounded to six decimals (nine for shares).
- **Every file has** `contract_version` and `provenance` (`basis`, a note, and the input files it was built from).
- **`published`** says whether a voice passed its gate. The data stay in the file either way, so a page can show a voice as unpublished with the reason. One exception (1.6): news for a city outside the three test cities has a file only while it is published, so nothing from a news pull that failed its gate sits in this folder.
- **`gate`** is `{passes, checks: [{id, passes, measured, required, rule}]}`. Each check carries what was measured and what was required.
- **`facts`** are plain figures for sentences (latest value, a year earlier, the change). They are computed by the pipeline so that a page does not do arithmetic that cannot be checked.
- **Key order is fixed** and lists of numbers sit on one line, so diffs between data versions are readable.

## The files

### `cities.json`

One entry per city.

| Field | Meaning |
| :-- | :-- |
| `id`, `name`, `name_long`, `name_local` | Slug, short name ("New York"), long name ("New York City"), local-script name or null. |
| `country` | `{code, name}`. Two-letter code. |
| `coordinates` | `{lat, lon, source}`. |
| `boundary_source` | Where the city boundary comes from. Null for the three study cities: the study did not use one. |
| `voices.official`, `.news`, `.search` | `published`, `issues_published`, `issues_with_data`, and `area`: one plain line naming the place the voice covers, or null when the voice has no data for the city. |
| `voices.news.gate` | (1.6) The news gate as measured, in the usual `gate` shape, for every city whose news was pulled and labeled. It equals the gate in the city's news file where there is one, and it is the only record here of a city whose news did not pass. `measured` on the `about_city` check is null where no sample has been scored (the city missed a count check, or one of the three models has not finished its sample). Absent for a city with no labeled news. |
| `voices.alignment.published` | True when at least one pair in `alignment.json` is published. |
| `gates_frozen` (top level) | False until the gates are calibrated and frozen. |

### `official/{city}/{issue}.json`

One official indicator for one issue, with its backup indicator.

| Field | Meaning |
| :-- | :-- |
| `indicator.id`, `.role` | Series id and `main` or `backup`. |
| `indicator.name`, `.short_title` | Full name, and a card heading of 40 characters or fewer. |
| `indicator.unit`, `.unit_short` | The unit in full and as it sits beside a value. |
| `indicator.worse_when` | `higher`, `lower`, or `faster` (a price or rent index: the problem is how fast it rises). |
| `indicator.change_rule` | How the yearly change is taken: `pct_log` (100 times the log of the ratio), `points` (difference), `inflation_points` (change in the 12-month rate). |
| `indicator.frequency`, `.window_months` | `M`, `Q` or `A`, and how many months each value covers. |
| `indicator.status` | `ok`, `partial`, or `missing` (planned but not built; `components` is empty). |
| `indicator.construction`, `.caveats` | How the series was built and what to watch for. |
| `area` | `{name, scope}`. Scope is `city`, `wider` or `narrower`. Every official indicator states its own area. |
| `source` | `publisher`, `links`, `license`, `license_note`, `retrieved_between`, `fallback_used`, `attribution`. |
| `source.license` | `{name, url, reuse, conditions, checked}` or null. `reuse` is `open`, `non_commercial`, `permission_required` or `unverified`, read from the publisher's terms on the `checked` date. The registry is `v3/pipeline/config/official/licenses.yml`. |
| `source.attribution` | The credit line a page shows beside the figures, or null (credit the publisher by name). Some terms require a set wording, such as "Powered by TfL Open Data". |
| `revisions` | One entry per retrieval that changed a value. The study retrieved once. |
| `breaks` | Marked breaks: `{start, end, kind, note}`. |
| `release_lag_months`, `history_years`, `freshness` | The usual lag, years between first and last value, and `{last_period_end, expected_next_by, as_of, stale}`. |
| `components[]` | `{id, name, values, facts}`. Most indicators have one component with id `value`. Hong Kong air quality has two (`no2`, `pm10`). |
| `components[].values[]` | `{period, period_end, value, provisional, break}`, in date order. |
| `components[].facts` | `latest`, `year_ago`, `five_years_ago` (each `{period, value}` or null), `change_1y`, `change_1y_pct`, `change_5y`, `change_5y_pct`, `rate_12m`, `rate_12m_year_ago`, `highest`, `lowest`, `first`, `n_values`. |
| `yearly_change[]` | `{month, value, break}`. Change from the same period a year earlier, signed so that positive means worse. With several components it is their mean. |
| `latest_yearly_change` | The last entry of `yearly_change` plus `direction`: `worse`, `better` or `same`. |
| `backup` | The backup indicator in the same shape with its own `gate`, or null. |

For a `faster` indicator show `rate_12m` (the percent rise over 12 months), not the index level. Annual Education series are matched to the school year, so their `yearly_change` month is August.

### `news/{city}.json`

Monthly news coverage. Column layout: `months` is one list and every series is a list of the same length.

| Field | Meaning |
| :-- | :-- |
| `area` | The outlet panel in one line. |
| `panel.outlets[]` | `{id, name, domain, number_only_addresses}`. |
| `panel.city_filter`, `panel.note` | How items were limited to the city, and anything unusual about the panel. |
| `method` | Source, retrieval dates, how each form is computed, the labeling model with its listed version and prompt version, and marked breaks. |
| `months`, `n_items`, `n_outlets` | The months, labeled items in each, outlets present in each. |
| `outlets_missing` | Month to the panel outlets with no items that month. |
| `categories.{issue}.share` | The issue's share of labeled items: computed per outlet, then averaged across outlets with equal weights. |
| `categories.{issue}.rate_per_outlet` | Estimated items about the issue per outlet per month. Null for the three study cities: it needs outlet-level counts, and the study published city averages. |
| `categories.{issue}.log_ratio` | `ln(share / (1 - share))`. Null where the share is 0, 1 or missing. |
| `categories.{issue}.validation` | `passes`, `decision` (`kept` or `dropped`), `kappa` with its interval, `kappa_retest`, `kappa_fresh_sample`, `caution`, `threshold`. |
| `categories.{issue}.facts` | `latest`, `mean_latest_12m`, `mean_prior_12m`, `change`, `mean_all`, `peak`, `rank_latest_12m` (1 is the most covered of the nine issues). |
| `not_shown` | Labels in the denominator that v3 does not show, with their summed share. The issues plus `not_shown` sum to 1 in every month. |

A category is published when the city passes the news gate and the category passes validation, which includes the steady-outlets check: the line drawn from every outlet has to agree with the line drawn from the outlets present in 90% of months (`gates.yml` `news.stable_panel`; the result per issue is in the validation file under `consistency.stable_panel`).

A city has a row in `cities.json` when at least one voice has data. A city whose only voice is news has a row only while that news is published (1.6); if it stops passing, for example by going stale, the row, the files and the pages go with it. The build removes them itself: it deletes the files that the folder's `manifest.json` says the last build wrote and that it did not make this time, and names them in its output. It replaces `manifest.json` last. A file no build wrote is left in place, and the validator reports it.

### `search/{city}.json`

Monthly search interest, in the same column layout.

| Field | Meaning |
| :-- | :-- |
| `area` | `{name, scope, must_be_named, trends_geo, trends_label}`. Scope is `city`, `metro`, `region` or `country`. The city and a metro area pass the area check. A region or a country does not. When `must_be_named` is true, a page that shows this voice has to name the area. |
| `method` | Source, retrieval dates, date range, `pulls_averaged`, the reference term set, and how a share is computed. `date_range` is the range the averaged downloads cover, read from them (1.8): the plan's range moves on a month at a time, and a city stays on last month's downloads until both its shared requests have enough of the new range. |
| `method.study_agreement` | (1.9) Optional, in Hong Kong's and New York's files only, present once each of the study's three requests has enough downloads of one range made for v3. It records the comparison that decides whether the file is built from those downloads or stays the study's: `compared_with` (what the new shares were set against), `months` (the first and the last month both tables have shares for), the three pass lines as `v3/pipeline/config/search/pulls.yml` holds them (`average_months`, `min_correlation`, `max_mean_difference`), and under `sets`, for each term set that passes the search gate on the study's table, `months_compared`, `averages_compared` (12-month averages of calendar months in a row), `correlation` (of those averages, new against the study's), `mean_ratio` (the new mean share over the study's) and `passes`. The file's `passes` is true only when every set passes. When it is false the file's figures are the study's and its provenance says `basis: "study"`. The lines were written before any such download existed (`DECISIONS.md`, 2026-12-30). |
| `method.start` | (1.7) Where the series begins. `month` is the first month in which any of the area's term sets reads above zero in any download of the area, its shared requests and each term set's own one-set request (null when no month does, and then nothing is published). `first_month_pulled` is the first month the downloads cover, `months_left_out` the months before the start month, `months_from_start` the months from it to the last month pulled, and `rule` the rule in words. `months` begins at `month`: the months before it are not in the file. |
| `categories.{issue}.terms` | The search terms, one string each, for search pills. |
| `categories.{issue}.share` | The term set's share of search interest across all the term sets pulled. |
| `categories.{issue}.ratio_to_reference` | The set's Trends value over the reference set's value in the same request, averaged across pulls. |
| `categories.{issue}.index`, `.index_pull_sd` | Optional. The set's own Trends value on the 0 to 100 scale of its request (a "<1" cell is 0.5), averaged across pulls and not divided by any other set, and the sample standard deviation of that value across pulls (null with one pull). A second form of the series for alignment. A set carries them only when its median monthly index is at least `index_min_median` in `v3/pipeline/config/search/pulls.yml` (10). Trends reports whole numbers, so below that the index moves mostly by rounding, and the pair stays single-form. For the study cities the index comes from the study's raw downloads in `v3/pipeline/inputs/study_trends/` (two pulls), and Economy's comes from request A. Hong Kong's and New York's term sets also have a request of their own, pulled for v3: once it has enough staged pulls a set's index comes from it (`index_request` then reads `S-` and the issue), and the file's provenance says so. From 1.8 a set's index is averaged over the downloads of one range, the newest in which its own request has enough of them; while that range ends before the city's, the months after it are null. |
| `categories.{issue}.sparse`, `.zero_month_share` | Whether the set reads zero in too many months, and the share of months in which it read zero in at least one pull. Counted over the months in the file, so from the start month on (1.7). |
| `categories.{issue}.gate`, `.facts`, `.request` | The area, history and sparseness checks, the same facts as news, and which request the set came from. The `history` check (1.7) is the city's: enough months from the start month. It is in the file's own `gate` and repeated in every term set's. |

### `validation/{city}.json`

How the news labels were checked: the coders and the exact models, the sample, overall agreement, the share of items about the city, and kappa per category. For the three study cities this is the study's record: a second AI coder and a third pass. v3 asks for three coders from different model families and for publishers' own sections as a reference. `reference_sections` and `audit_sample` are null until Thread 5 adds them.

### `alignment.json`

How closely the voices move together. The method is in `v3/docs/ALIGNMENT.md` and the thresholds are in `v3/pipeline/config/thresholds.yml`. The file is built from the official, news and search files, for every city that has a news or a search file.

`cities.{city}.{issue}.{news|search|news_search}`: `news` and `search` pair the official indicator with that attention voice. `news_search` pairs the two attention voices with each other and is the only pairing Governance has.

| Field | Meaning |
| :-- | :-- |
| `published` | The pair is shown: its gate passes and both of its voices are published. The figures are computed whenever the gate passes, shown or not. |
| `gate` | Two checks: the matched periods cover 48 months or more, and there are 8 or more of them. |
| `excluded` | Why nothing was computed (`too few matched periods`, `no official series`, `no attention series`, `no variation`, `too few months to redraw`), or null. |
| `indicator`, `indicator_id`, `frequency` | The official indicator and its frequency. Null for `news_search` (monthly). |
| `n`, `first`, `last` | Matched periods and their span. Periods the official file marks as a break are left out. |
| `n_eff`, `n_eff_years` | The number of independent points the interval's width amounts to (at most `n`), and the years the matched periods cover. |
| `r`, `r_ci_low`, `r_ci_high` | Correlation of the yearly changes, with its 95% interval from surrogates. Positive means attention rose when the official figure got worse. |
| `slope` | Equal to `r` (both series are in standard deviations). Kept from 1.2. |
| `p`, `p_adjusted` | Two-sided p-value from the surrogates, and adjusted across every pair computed (Benjamini-Hochberg). |
| `opposite_share`, `opposite_n` | Share of periods in which the two moved in opposite directions, and the periods counted. |
| `band`, `band_reason` | `high`, `middle`, `low`, `opposite` or `unclear`, read off the interval. `band_reason` says why a band is `unclear`. |
| `single_form` | True when the attention series had no second form to check the band against (every search pair, for now). |
| `reliability`, `reliability_class` | Share of the attention change that is not month-to-month jitter (0 to 1), and `low`, `moderate` or `high`. |
| `forms` | The same figures for each form of the attention measure: `r`, `r_ci_low`, `r_ci_high`, `band`, `reliability`. |
| `rank` | Null, or `{position, best, worst, of, among}`. `position` is filled only where the intervals separate. `among` names the group: pairing, issue, indicator, publisher, reliability class. |
| `gap_test` | `{tested, why_not, forms, p, p_adjusted, flagged, draws, runs_found}`. See `gaps/{city}.json`. Null for `news_search`. |
| `backup` | The same figures on the backup indicator (no gap test), or null. |

`city_level.{city}.{news|search}`: the mean correlation across the city's published pairs for that voice (`r_mean`, `r_ci_low`, `r_ci_high`, `band`, `n_pairs`, `issues`, `reliability_mean`). `published` is false with fewer than three pairs.

`method` holds the sentences a page can quote, the counts of pairs computed and gap tests run, and the SHA-256 of the thresholds file.

### `gaps/{city}.json`

Stretches where the official figure moved one way and attention moved the other, under the rule in `v3/docs/ALIGNMENT.md`: six or more months in a row, a minimum size, agreement between two forms of the attention measure, and false-discovery control across every pair tested. `status` is `final` and `method.thresholds_committed` is true. A city has this file when it has a news or a search file.

| Field | Meaning |
| :-- | :-- |
| `gaps[]` | The flagged gaps, and only these are gaps: `issue`, `voice`, `start`, `end`, `months`, `periods`, `official_direction` (`worsening` or `improving`), `attention_direction` (`rising` or `falling`), `mean_official_change_sd`, `mean_attention_change_sd`, `size`, `score`, `p`, `published` (whether both voices are shown). |
| `tests[]` | One row per pair looked at: `issue`, `voice`, `published`, `tested`, `why_not`, `forms`, `p`, `p_adjusted`, `flagged`, `draws`, `runs_found`, and `runs[]`: every run that met the months, size and two-form rules, with its own `p`. A run under `tests` that is not under `gaps` could be chance and must not be shown as a gap. |
| `observations[]` | (1.5) Stretches of six months or more in which, every month, the drawn lines (the 12-month averages of the official figure and of the attention share) stood on opposite sides of their own values a year earlier, each by the gap rule's minimum size: `issue`, `voice`, `published`, `start`, `end`, `months`, `periods`, `official_direction`, `attention_direction`, `mean_official_change_sd`, `mean_attention_change_sd`, `size`, `confirmed`. A description, not a test: no p-value. `confirmed` is true only where a row under `gaps` overlaps it. A page that describes one always says it can happen by chance. Only pairs that passed the alignment gate. |
| `method` | The rule in a sentence (`summary`), which version of the rule it is (`version`) and how it came about (`history`), what an empty list means (`caution`), `min_months`, `min_size`, `smooth_months` (the months each yearly change is averaged over before the rule reads it, 0 for none), `fdr`, how many pairs were tested and flagged across all cities, and the thresholds file's SHA-256. |

An empty `gaps` list means no gap could be confirmed. It does not mean the voices agree. A gap states what moved and never why.

### `baseline.json`

Harmonized country-level indicators, so that every city on the globe holds a real number. Each value covers the whole country, never the city, and a page says so. These are not the official voice of a city page: they are the globe's baseline layer.

| Field | Meaning |
| :-- | :-- |
| `indicators[]` | One per indicator: `id`, `issue`, `name`, `short_title`, `unit`, `unit_short`, `worse_when`, `frequency` (`A`), `area_scope` (`country`), `construction`, `caveats`, `source` (same shape as an official file's), `release_lag_months`. |
| `indicators[].countries.{code}` | `name`, `published`, `gate` (the official gate), `periods` (years) and `values` in the same order, `history_years`, `freshness`, `facts`. A year with no value is left out. |
| `cities.{id}` | Every candidate city in the gazetteer: `name`, `country`, `lat`, `lon`, `population`. A city's baseline value is its country's. |
| `population_source` | Where `population` comes from (GeoNames, through the v2 gazetteer). It sizes points on the globe and is never printed as a figure. |

### `status.json`

For every city and voice: `published`, the gate checks that failed, and `freshness`. News is listed for every city with a row whose news was pulled, passed or not (1.6), so a city whose news failed a check reads as hidden with the check named, not as a city with no figures. `as_of` is the date the stale rule is judged on. It comes from `v3/pipeline/config/release.yml`, not the clock, so that a build is repeatable. The monthly refresh moves it to the run date.

The stale rule covers every voice. An official series fails its gate's `fresh` check; a news or search file gets a `fresh` check in its gate too (1.4), and when it fails the voice and every category in it are unpublished. All three use the official block's `stale_grace_months`.

`refresh` (1.4, optional): `last_run` (the date of the last monthly refresh, null before the first) and, per voice, `last_updated` (the last date its figures were brought up to date) and `this_run` (`updated`, `unchanged`, `skipped`, `failed`, or null). Read from `v3/pipeline/state/refresh.json`, which the refresh writes.

### `methods.json`

Figures that Methods and About pages quote, so that they can be traced like any other number: the gate thresholds, the issue list, the labeling models, the study's pooled results and counts, the alignment and gap thresholds with the SHA-256 of their file, and `alignment.calibration`: what the method scored on made-up series (how often unrelated series were called related, for this method and for the study's).

`news_pull` (1.6, present when the news pull is): the pull's window and retrieval dates, and five counts a page can quote: `cities_with_a_panel`, `cities_labeled`, `cities_checked` (three independent models read a sample and said whether each item is about the city), `cities_passing_about_city` and `cities_published`, with the published ids under `published`. Each count is recomputed from the gates on every build.

`search_pull` (1.8, present when search is staged for cities beyond the study's): `window` (the first and the last month any of those cities' search files covers), `retrieved_between` (the first and the last day a download read for them was made), `cities_matched` (cities whose Google Trends area matches and whose requests have enough downloads of one range), `cities_through_last_month` (those whose file runs to the window's last month; the others are still on an earlier month's downloads), `cities_published` (those that pass the search gate with at least one term set, their ids under `published`), and `note`, which says the same in words. Recomputed on every build.

### `manifest.json`

`data_version`, `as_of`, the study commit and input hashes, and a SHA-256 for every data file. The validator fails if a file does not match its hash or is not listed.

## Gates

The thresholds are in `v3/pipeline/config/gates.yml`. They started as the brief's values. The data spine measured the three test cities against them and did not calibrate them. Calibration belongs to the voice threads (4, 5, 6 and 7), each for its own voice. The official block is calibrated and frozen (Thread 4): one value moved, `stale_grace_months` from 0 to 1, because the data are refreshed monthly and a release that lands just after a refresh cannot appear until the next one. The alignment block is restated and frozen (Thread 7): "48 matched periods" became 48 months covered and at least 8 periods, so that a yearly series is judged in years. Each block carries its own `frozen` flag.

A gate is never moved just to let a test city pass. A value changes only for a reason that holds without looking at which cities pass, and the reason is written beside the value in `gates.yml`.

What the three cities measure against the starting values:

| Voice | Hong Kong | New York | London |
| :-- | :-- | :-- | :-- |
| News: three or more outlets every month since January 2020 | Fails. One month has two (October 2026, South China Morning Post missing). | Fails. Four months have two (November 2022 to February 2023, Gothamist missing). | Passes. 15 every month. |
| News: median of 300 or more labeled items a month | Passes (713.5). | Passes (400). | Passes (775.5). |
| News: 85% or more of sampled items about the city | Fails narrowly (84.8%). | Passes (92.4%). | Passes (91.2%). |
| News: categories at kappa 0.61 or higher | Cost of Living dropped. | All nine kept. | Cost of Living dropped. |
| Search: the area is the city or a named metro area | Passes. | Passes. The area is the New York metro area, and pages must name it. | Fails. The area is England, a region. London publishes without search. |
| Search: term set not sparse | Safety, Transport and Education are sparse. | Education is sparse. | Education is sparse. |
| Official: a license that lets a free, non-commercial site show the figures | Safety and Education main now come from open DATA.GOV.HK copies (both then fail freshness, see below). The Housing, Transport and Education backups need permission. The rest pass. | Education main fails (InfoHub is on NYC.gov, all rights reserved). Economy now comes from BLS; data.ny.gov terms are open. The rest pass. | All pass. |
| Official: updated within its expected lag plus one month of grace (as of 2026-12-07) | Safety (open copy ends 2024) and Education (open copy ends 2025) are past their expected date. Without the grace month, Environment and Cost of Living were too. | All within. | Transport and Environment are past it. Without the grace month, Housing and Cost of Living were too. Health was never built. |

Two things for whoever calibrates:

- **The alignment gate counted periods, not years.** "48 or more matched periods" is four years of monthly data, and an annual series could not reach it. Thread 7 restated it as 48 months covered and at least 8 periods (reasons in `gates.yml`).
- **Freshness.** The official gate allows one month past a series' expected date (see above). The study's data were retrieved on November 17 and 18, 2026, so a study series flagged stale may only need a new pull (Thread 9).

## Trace test

BRIEF.md section 2, rule 1: a build test fails if any rendered number cannot be traced to a data file. The harness is `v3/pipeline/src/och_pipeline/trace.py`. It reads the built HTML, so it checks what a visitor gets.

A page marks each number:

```html
<data value="24.5636312"
      data-trace="news/new-york.json#/categories/safety/facts/mean_latest_12m"
      data-derive="percent">24.6%</data>
```

| Attribute | Meaning |
| :-- | :-- |
| `data-trace` | One or more pointers, `FILE#/json/pointer`, space separated. FILE is relative to `v3/data/`. |
| `value` or `data-value` | The raw figure. Use `data-value` on SVG text. With one pointer and no `data-derive` it must equal the stored value. With `data-derive` it must equal the result. |
| `data-derive` | `percent` (times 100), `diff` (first minus second), `pct_change` (first against second), `ratio`, `mean`, `sum`. Required when there are several pointers. |
| `data-scale` | Multiply before comparing with the text, such as `0.001` to show thousands. |
| `data-abs` | The text drops the sign because the direction is said in words ("fell 1.5 points"). |
| `data-round` | The text is rounded to this many decimals. `-3` means thousands. |
| `data-trace-exempt` | On an element whose digits are not measurements. The reason must be one of those in `v3/pipeline/config/trace.yml`: `axis-tick`, `ui`, `prose`, `name`. |

What the harness checks:

1. Any digit in visible text outside a traced or exempt element fails.
2. A traced number's `value` must match the data, and the text must be that figure rounded to the decimals it shows. A traced element shows exactly one number.
3. A pointer to a string traces a name or a period. The text must equal the string, or every run of digits in the text must appear in it ("Mar 2024" against `2024-03`).
4. Digits in the page title, meta descriptions, and `aria-label`, `alt` and `title` attributes must repeat a number a traced element on the same page shows.
5. A `<script type="application/json">` or `application/ld+json` block must carry `data-trace` (its content must equal the pointed value) or an exemption.
6. Every exemption is listed in the report, so the audit thread can read them.

What it cannot see: numbers written as words ("three outlets"), numbers a script draws in the browser, and numbers inside images. Render every number in the HTML at build time, and do not put measurements in images.

CI runs it on the built site after `npm run build`.

## What the study data can and cannot give

- **News changes come from the study's published yearly changes.** The study computed news changes on a matched panel of outlets and published city averages. Search pairs rebuild from the level series exactly. News pairs rebuild exactly for London and for most of Hong Kong and New York, but 160 of 1,994 rows differ where the outlet panel changed. `tests/test_study_reproduction.py` pins this.
- **The rate per outlet is missing** for the same reason.
- **One published count is not restated.** The study reports 429,081 labeled items across all listed outlets. Its public sample-size table adds up to 429,065, so v3 does not repeat that figure.
- **London has no official Health series.** The study could not collect it.
- **The study recorded no license for any official source.** Thread 4 read each publisher's terms and recorded them in `v3/pipeline/config/official/study_licenses.yml`.

## Changing the contract

| Version | Change |
| :-- | :-- |
| 1.0 | First version. |
| 1.1 | Search area scope gains `metro`, `region` and `country`. Search files gain `area.must_be_named`. The search area check passes for the city or a metro area. |
| 1.2 | Official `source.license` gains `reuse`, `conditions` and `checked`; `source` gains `attribution`. New file `baseline.json` (its cities carry a GeoNames population for sizing the globe's lights). A city in `cities.json` carries news, search, validation and gaps files only when that voice has data for it, and a city built by the pipeline (not the study) carries official files only for the issues it has data for. `voices.*.area` may be null. |
| 1.3 | `alignment.json` and `gaps/{city}.json` are built by the v3 method (`v3/docs/ALIGNMENT.md`) and no longer hold the study's pair table and runs. Alignment entries gain `indicator_id`, `n_eff`, `band_reason`, `single_form`, `reliability`, `reliability_class`, `forms`, `rank`, `gap_test`, `backup`; `band` is filled; the pairing `news_search` and the block `city_level` are new; `method` is rewritten. The alignment gate has two checks. Gaps files gain `tests`, and each gap gains `periods`, `size`, `score`, `p`, `published`. A gaps file's `method` gains `summary`, `caution`, `version`, `history` and `smooth_months`. A city has a gaps file when it has news or search. `methods.json` gains `alignment` (the thresholds and the made-up-series results). Search categories gain optional `index` and `index_pull_sd` (added by the search thread; `index` is the second form the gap test needs). Replacing these two files was planned from 1.0, which marked them provisional. One field is gone, `method.bootstrap_reps` in `alignment.json` (now `draws`), and the site did not read it. Nothing the site reads was renamed or removed. |
| 1.4 | `status.json` gains the optional `refresh` block (the monthly refresh, Thread 9). News and search gates gain a `fresh` check: a voice past its expected update, plus the official grace, is unpublished with every category (the brief's stale rule, applied to every voice). Search and news `freshness.expected_next_by` is unchanged; `stale` now allows the grace, as official series always did. |
| 1.5 | Gaps files gain `observations` and `method.observations` (Thread 8, 2026-12-09): the stretches in which the drawn lines part, which a page may describe in words. A description, not a test. Nothing was renamed or removed. |
| 1.6 | News for every city that passes the news gate, not only the three test cities (2026-12-12). `cities.json`: `voices.news` gains the optional `gate`, and a city whose only voice is published news gets a row. `methods.json` gains the optional `news_pull`. `status.json` lists news for every city with a row whose news was pulled. The validator checks four more things: a city's `voices.news.gate` equals the gate in its news file, no city outside the test cities keeps a news file that is not published, every row has at least one voice with data, and no city has two rows. Nothing was renamed or removed. |
| 1.7 | The search series starts where Google's data for the area starts (2026-12-14, Cayden's decision; `DECISIONS.md`). Search files gain `method.start`; `months` and every series in the file begin at the start month, no longer always in January 2004; `zero_month_share` is counted from there; the file's gate and each term set's gate gain a `history` check (at least 60 months from the start month). `methods.json` carries the two new values under `gates.search`. The validator checks that a file begins at its start month, that the counts in `method.start` agree with the file, and that every gate carries the one `history` check. It holds that check and each term set's `not_sparse` check to their own numbers and to `gates.yml`: the months or share measured, the value required, whether it passes, the `sparse` flag, and that a gate's `passes` is what its checks add up to (break pass, 2026-12-14). Nothing was renamed or removed. |
| 1.8 | Search refreshes monthly (2026-12-20; `DECISIONS.md`, "Search refreshes itself monthly on the Mac"). `methods.json` gains the optional `search_pull`. In a search file `method.date_range` is read from the downloads averaged, and a set's `index` may be null for the newest months while its own request is a range behind the city's. Nothing was renamed or removed. |
| 1.9 | Hong Kong and New York are pulled monthly (2026-12-30; `DECISIONS.md`, "Hong Kong and New York are pulled monthly, with the study's requests and the study's arithmetic"). Their search files gain the optional `method.study_agreement`, and are built from v3's own downloads of the study's three requests (`provenance.basis` then reads `pipeline`) once those are complete and agree with the study's published shares. Nothing was renamed or removed. |

Adding a field is a minor version: bump `contract_version` in `v3/pipeline/config/release.yml` and `VERSION` in `contract.py`, add a row to the table above, add the field to the schema and to this document, and rebuild. Renaming or removing a field, or changing what one means, is a major version and needs the site changed in the same pull request.
