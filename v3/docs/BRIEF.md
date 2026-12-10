# OurCityHealth v3: build brief

For threads in the **OurCityHealth** Claude Code Project. Repos in play: `CaydenAuyang/OurCityHealth` (public), `CaydenAuyang/measuring-what-matters` (public, the fall study), and the vault copy (private, read-only).

Paste this whole brief into the first thread. Thread 0 commits it to the repo, and every later thread starts from one line: "Read `v3/docs/BRIEF.md` on branch `v3` and run Thread N."

## 1. What we are building

A free public site where anyone can look up a city and see, for each civic issue, three voices side by side: what the official statistics say, what local news covers, and what residents search for. It shows where those voices agree and where they part. It replaces the V2 demo, which scored cities from news alone.

The site must be true before it is impressive, and then it must be impressive. The target is Awwwards Developer Award standards on every page and two set pieces at Site of the Day craft.

Scale is decided by quality gates. The pipeline attempts every city in the gazetteer and publishes whatever passes. Hong Kong, New York and London are the test set, because the study already produced their answers.

## 2. Rules that do not bend

1. **No number on the site is written by a language model.** Code computes every figure from a stored series. Models may label headlines, summarize what coverage was about, and draft text that is marked as drafted. A build test fails if any rendered number cannot be traced to a data file.
2. **V1 and V2 stay untouched.** Everything new lives under `v3/`. Do not edit `archive/`, `v2_engine/`, the root README or the live demo. `main` changes only when Cayden says launch.
3. **Branches.** `v3` is the integration branch. Each thread branches from `v3` (or from the open branch it depends on, stated in the pull request), opens one draft pull request into `v3`, and never merges without Cayden's go-ahead. Commit and push work in progress often.
4. **BigQuery.** Filter on `_PARTITIONTIME`, run a dry run first, set `maximum_bytes_billed`, and log bytes and cost for every query. The study's `src/gdelt_extract.py` is the pattern.
5. **Models.** Code reads the model from config and names no provider. The methods data records the exact model and version behind every labeling run. A model change needs a relabeled bridge sample and a reported agreement figure.
6. **Public repo.** No secrets. Nothing copied from the vault. No application material, private notes or audits of earlier versions.
7. **Money.** Stop and ask before any step estimated above $50. Keep a running cost log in the pull request.
8. **Honest wording.** Say "checked by three independent models and against publishers' own sections". Do not say a person coded anything. Say "free and non-commercial", not "nonprofit". Describe gaps and never assign blame.
9. **Finish properly.** Before calling a thread done, run the tests and the build, state what ran and what happened, attach screenshots for any interface work, and end with a "For the vault:" section listing decisions and results.
10. **No manual steps for Cayden.** If a step needs his Mac (listed in section 8), say that it has to run in a thread on his computer. Those threads stop before any submit, purchase or send.

## 3. Product

- **City page.** One plain sentence per issue, built from the numbers by template. Then the city score: eight staves, one per issue, three voices on each. The official reading comes first, attention second, the gap third.
- **Issue view.** The official line and the attention lines on one chart, gap periods listed, what coverage was about, sources, and a card that turns over to show how we know.
- **Question pages.** One page per city and issue that answers one thing ("Is crime going up in Chicago?") with the number, the trend and the chart.
- **Alignment.** A city by issue matrix of how closely the voices move together, with intervals. Bands by default. Ranks only where intervals separate.
- **Rankings.** Only between cities measured by the same indicator from the same source.
- **Baseline layer.** Harmonized global indicators so every dot on the globe holds a real number.
- **About, Methods (plain and technical), Data and downloads, Limits, Status, Changelog, Report a problem, Add your city.**
- **Issues.** Safety, Economy, Housing, Transport, Environment, Health, Education and Cost of Living with official indicators, plus Governance as attention only. Keep the list in config. Cayden has not yet confirmed dropping Culture, Community and Technology.
- **Not building:** an overall city score, model-written causes, a chat box, a paid tier.

## 4. Data contract

Versioned files under `v3/data/`, written by the pipeline and read by the site:

- `cities.json`: id, names, country, coordinates, boundary source, which voices are published.
- `official/{city}/{issue}.json`: indicator name, unit, direction of worse, frequency, values with dates, source link, license, retrieval date, revision history, marked breaks, backup indicator.
- `news/{city}.json`: outlet panel, items per month, and for each category the share, the rate per outlet, and the log-ratio.
- `search/{city}.json`: search area, term sets, share per category, pulls averaged.
- `alignment.json`, `gaps/{city}.json`, `validation/{city}.json`, `status.json`.

Each card on the site titles itself with the indicator ("Unemployment rate") and shows the issue as its category. Each voice states the area it covers.

## 5. Gates, validation and gaps

Starting values. Calibrate them on the three test cities, commit them to `v3/pipeline/gates.yml`, and freeze them before running other cities.

| Voice | Published for a city when |
| :-- | :-- |
| Official | Five or more years of history, updated within its expected lag, source and license recorded, breaks marked |
| News | Three or more outlets present every month since January 2020, a median of 300 or more labeled items a month, 85% or more of sampled items about the city, and the category passes validation in that city and language |
| Search | The search area matches the city and the term set is not sparse |
| Alignment | 48 or more matched periods |

**Validation.** Three coders from different model families label the same stratified sample per city and language. Where an outlet's web addresses carry sections (business, crime, transport, health, education, property), map them to categories and use them as a reference chosen by editors. Report agreement, precision and recall per category. A category is published in a city only at kappa 0.61 or higher. Publish a public audit sample with a way to flag errors.

**Gaps.** Commit the thresholds file before computing any flag on new data. A gap needs six or more consecutive months, a minimum size, agreement between at least two forms of the attention measure (share, rate, log-ratio), and false-discovery control across all pairs. Test the code on made-up series with known answers.

**Stale data.** A series past its expected update date is hidden by rule and listed on the Status page.

## 6. Design

**Concept: the city score.** A city's score is a sheet of eight staves with three voices on each. Where the voices move together it reads as harmony, and where they part, the gap is visible as space. The front door is the globe at night with cities as lights. Choosing a city dives from night into day, and the city page is light, quiet and made for reading. Optional sound lets a visitor hear the three voices.

**Starting tokens (test contrast and color-blind safety before committing):** Night `#0B1026`, Sodium `#FFB23F` (lights and the news voice), Daylight `#F3F6FA`, Ink `#0E1525`, Search blue `#2C7BE5`, Gap rose `#E0457B`. The official voice is Ink by day and white by night. Every voice also has its own line style.

**Type.** One grotesque with tabular figures for the site's own voice (test Schibsted Grotesk, Overpass and Barlow). Quoted headlines in a news serif. Search terms as search pills. Sentence case everywhere.

**Avoid:** cream with a serif and a clay accent, near-black with one acid accent, identical rounded cards with soft shadows, all-caps labels above headings, monospace for data labels, glass panels, starfields, and any jargon shown to the public.

**Motion, each tied to meaning:**

- Liquid cursor reveal in the hero: the pointer or a finger wipes away the headline layer to show the measured data beneath.
- Fly-through from the globe into a city, night to day, under 1.5 seconds and skippable.
- Momentum on the globe when flicked.
- Particles once: a city's lights break apart and re-form as its three lines.
- Card flip to show how we know.
- Clip-path reveals for charts: lines draw in and gap bands wipe open.
- Methods page: one chart assembles itself through the real pipeline steps.
- Not used: hyperspace tunnel, genie scroll, cylinder carousel (revisit after launch).

**Budgets.** City and question pages: no WebGL, largest paint under 2 seconds on a mid-range phone on 4G, under 150 KB of script, layout shift under 0.05. Front door: globe loads after first paint with a still image as fallback, and holds 60 FPS on an iPhone 11 class device. Every effect has a reduced-motion version and a keyboard path. No scroll hijacking outside the front door and the story. Lighthouse runs in CI.

**Before building interface:** study at least twelve sites with screenshots (recent Awwwards Sites of the Day, plus Searching for Birds, Market Map, Our World in Data, The Pudding, Reuters Graphics and City Health Dashboard), write `v3/docs/DESIGN.md` with tokens, type scale and wireframes, and get Cayden's sign-off on the concept from first screenshots.

## 7. Threads

Each thread finishes and checks itself. "Mac" marks steps that need a thread on Cayden's computer.

| # | Thread | Done when |
| :-- | :-- | :-- |
| 0 | **Foundation.** Create `v3`, commit this brief, `v3/` layout (`site/` in Astro, `pipeline/` in Python, `data/`, `docs/`), repo `CLAUDE.md` rules, CI skeleton, and one prompt file per thread in `v3/docs/threads/`. | CI green, long-lived draft pull request `v3` into `main` open and marked do not merge |
| 1 | **Data spine.** Port the study pipeline, write the data contract, build the three test cities from the study's published data with no new API calls. | Tests reproduce the study's published slopes and counts exactly. Trace test in place |
| 2 | **Design system and city page.** DESIGN.md, tokens, chart components, the three city pages on real data. | Budgets met in CI. Screenshots at three widths. Reduced-motion and keyboard checks pass |
| 3 | **Front door.** Night globe, momentum, dive, liquid reveal, fallbacks. | Frame-rate trace attached. Renders with WebGL off |
| 4 | **Official data at scale.** Feasibility report per data family first, then adapters: global baseline, United States, United Kingdom, then others. | Coverage table per city. Ten random values per adapter match the source |
| 5 | **News at scale.** Automated outlet panels with gates, GDELT pulls, labeling, validation. Mac if the thread has no BigQuery or model credentials. | Validation report and a gates table showing which cities pass |
| 6 | **Search.** Area matching, term sets by language, averaged pulls. Mac for Trends exports in a signed-in browser and for the Trends API application (stop before submit). | Search files for every city whose area matches |
| 7 | **Alignment and gaps.** Thresholds committed first, then matrix, intervals, reliability, flags. | Made-up-series tests pass. Results for all published cities |
| 8 | **Pages at scale.** City pages, question pages, rankings, the static pages, search, sitemap, share images. | Build passes for every published city. Link check clean |
| 9 | **Refresh and operations.** Monthly GitHub Action, stale-data rule, Status page, data versioning. Mac for adding secrets and any domain step (stop before purchase). | One full scheduled run completes and opens its own data pull request |
| 10 | **Independent audit.** A fresh thread checks every number against data, runs accessibility and performance audits, and reads all copy. | Written report with every finding fixed or listed |

Threads 2 and 3 can run beside 1. Threads 4, 5 and 6 can run in parallel after 1.

## 8. Things that need Cayden's Mac

- Google Trends exports and the Trends API application.
- BigQuery and model credentials if the cloud thread has none (check with `bq ls` first), and adding secrets to GitHub Actions.
- Any domain purchase or GitHub Pages domain setting that the API cannot do.
- Revoking old keys and shutting down the old Railway service. Stop before the final click and ask.

## 9. Ask or decide

**Ask Cayden:** the concept, from DESIGN.md and first screenshots. The final issue list. Any spend above $50. Launch. Anything that changes wording on `main` or the live demo. Who the second maintainer is.

**Decide and document:** libraries, file layout, chart details, gate calibration within the method above.

## 10. Thread 0, start now

1. Create branch `v3` from `main`. Add `v3/docs/BRIEF.md` with this brief, unchanged.
2. Add the `v3/` layout, a root `CLAUDE.md` section carrying the rules in section 2, and CI that lints, tests and builds only `v3/`.
3. Write `v3/docs/threads/01` to `10`, one self-contained prompt each, from section 7.
4. Open the draft pull request `v3` into `main`, titled "v3 (do not merge until launch)".
5. Report what you ran, what passed, and which threads are ready to start.
