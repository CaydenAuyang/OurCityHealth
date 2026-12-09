# Does one voice move before another?

Exploratory. Nothing here is on the site, and nothing here changes the alignment method, its thresholds, the gap rule (version 2 is in force) or any gate. Under the framing Cayden set on 2026-12-09 (the site informs and educates, it does not make a claim), no result here becomes a headline.

The code is `v3/pipeline/src/och_pipeline/explore/`. The made-up-series results are `lead-lag-made-up.json`, and the results on real cities are `lead-lag-results.json`, both in this folder.

## Order of work

1. The method, the made-up-series check and the plan below were written and committed before the lead-lag test was run on any real city. The commit that holds this section with the made-up results filled in and no real results is the record of that.
2. Then the real run, once, as planned.
3. Anything tried after the real run is listed as such under "After the run", and carries no weight.

## The question

Does attention (search, or news) move before the official figure does? If searches for jobs rose a few months before the unemployment rate did, in city after city, that would be something worth teaching: search can show what people are starting to notice before an official count catches up. It would also be easy to fool ourselves about, so the test is built to be hard to pass.

## What is compared

The same yearly changes the alignment code uses: each period minus the same period a year earlier, the official change signed so that positive means worse, the attention change averaged over the months each official value covers. Breaks marked in an official file are left out.

For each pair, the correlation is taken at every lag from a year before to a year after:

- monthly official figures: lags of -12 to +12 months
- quarterly figures: -4 to +4 quarters
- yearly figures: -1 to +1 year

A positive lag means the attention value is taken from before the official one. Every lag is read over the same official periods: the ones at least a year inside the stretch both sides cover. Without that trim, the lags that reach past the ends would be read over fewer periods than the others.

## The lead score

For lags 1 to K (a year), the score is the mean of [correlation with attention k periods earlier] minus [correlation with attention k periods later], turned to the sign of the pair's overall relation. Positive means attention moves first, in the direction of the relation. Negative means the official figure moves first.

Why this and not, say, "does past search predict the official figure beyond its own past": that kind of test mistakes "less noisy" for "earlier". If the official figure and search are both noisy views of the same thing in the same month, and search is the noisier one, past official values predict future searches better than the reverse, and the test calls an official lead that is not there. The lead score has no such trap: with no lead, the correlation k periods before and k periods after are the same in expectation whatever the noise on either side. The made-up series below check that.

## Chance

The attention series is redrawn many times, keeping its own rhythm (the same strength at every frequency) and shuffling its timing (random phases), as in `ALIGNMENT.md`. Two kinds of redraw, for two questions:

- **No relation** (for "do they move together in the same period at all"): the attention series redrawn on its own.
- **No lead** (for the lead score): the attention series rebuilt as the part the official figure explains in the same period, plus its own remainder redrawn. Such a series moves with the official figure as strongly as the real one does, and never before or after it. A first version measured the lead score against unrelated redraws instead. It never called a lead that was not there, but it was so cautious that a planted one-month lead was found in none of 40 pairs and a three-month lead in 35%. The no-lead redraw fixed that, and the check below is on the no-lead version.

When pairs are pooled, every attention series in one redraw gets the same random phases. Searches in neighbouring cities move together (a national cycle), so they are not separate evidence, and redraws made one series at a time would treat them as if they were. The made-up families below show how far wrong that goes.

## Made-up series

Run with `python -m och_pipeline.explore.made_up_leadlag` on 2026-12-09, before any real city: 400 pairs per row, 1,000 redraws each, and 100 families per family row. With 400 pairs, a true 5% shows up as anything from about 3% to 7%; with 100 families, from about 1% to 9%.

The lead score's p-values, two-sided:

| Pair | Months | Official | Planted lead | p below 0.05 | says attention first | says official first | p below 0.01 |
| :-- | --: | :-- | --: | --: | --: | --: | --: |
| Unrelated, two random walks | 275 | monthly | none | 4.2% | 2.2% | 2.0% | 0.2% |
| Unrelated, strong memory against a walk | 275 | monthly | none | 4.5% | 2.2% | 2.2% | 0.8% |
| Unrelated, a walk under heavy noise against a walk | 275 | monthly | none | 7.0% | 4.8% | 2.2% | 2.0% |
| Unrelated, a walk with bursts against strong memory | 275 | monthly | none | 5.8% | 2.8% | 3.0% | 0.5% |
| Unrelated, two random walks | 275 | yearly | none | 5.2% | 2.0% | 3.2% | 1.5% |
| Unrelated, a walk under heavy noise against a walk | 83 | monthly | none | 10.2% | 4.8% | 5.5% | 1.2% |
| Same month, official clean, attention noisy | 275 | monthly | none | 4.5% | 2.8% | 1.8% | 0.8% |
| Same month, official noisy, attention clean | 275 | monthly | none | 0.0% | 0.0% | 0.0% | 0.0% |
| Same month, both noisy | 275 | monthly | none | 1.2% | 1.0% | 0.2% | 0.0% |
| Same month, official clean, attention noisy | 275 | yearly | none | 0.0% | 0.0% | 0.0% | 0.0% |
| Same month, official noisy, attention clean | 275 | yearly | none | 0.0% | 0.0% | 0.0% | 0.0% |
| Same month, official clean, attention noisy | 83 | monthly | none | 5.0% | 2.5% | 2.5% | 0.8% |
| Same month, plus one large shared shock | 275 | monthly | none | 5.0% | 2.0% | 3.0% | 1.2% |
| Attention first | 275 | monthly | attention 1 mo | 32.2% | 32.2% | 0.0% | 12.2% |
| Attention first | 275 | monthly | attention 3 mo | 92.2% | 92.2% | 0.0% | 77.2% |
| Attention first | 275 | monthly | attention 6 mo | 99.5% | 99.5% | 0.0% | 92.8% |
| Attention first | 275 | yearly | attention 12 mo | 85.8% | 85.8% | 0.0% | 49.8% |
| Attention first | 83 | monthly | attention 3 mo | 21.5% | 20.8% | 0.8% | 5.5% |
| Official first | 275 | monthly | official 3 mo | 93.5% | 0.0% | 93.5% | 75.0% |

Pooled tests:

| Family of 30 pairs | Planted lead | Shared phases: p below 0.05 | p below 0.01 | Each series redrawn alone: p below 0.05 |
| :-- | --: | --: | --: | --: |
| Unrelated, with a shared national movement on each side | none | 6.0% | 0.0% | 22.0% |
| Same month, with a shared national movement | none | 8.0% | 0.0% | 7.0% |
| Attention first, with a shared national movement | attention 1 mo | 100.0% | 100.0% | 100.0% |
| Attention first, with a shared national movement | attention 3 mo | 100.0% | 100.0% | 100.0% |

What this says:

- **It does not see a lead in chance, or in a same-month relation.** With 275 months, unrelated pairs and same-month pairs give p below 0.05 between 0% and 7% of the time, about evenly split between the two directions. Noisy official figures against clean attention, the case that fools a "does the past predict" test, gives 0%. One large shared shock in the same month gives 5%.
- **It finds real leads.** A three-month lead is found in 92% of single pairs, a six-month lead in nearly all, a one-year lead in yearly figures in 86%. A one-month lead is found in a third of single pairs, and in every family of 30.
- **Pooling needs the shared phases.** With the attention series redrawn one at a time, an unrelated family with a shared national movement gave p below 0.05 in 22% of families. With shared phases it was 6%. Every pooled test on real cities uses shared phases.
- **The short news series is generous.** With 83 months, unrelated noisy pairs gave p below 0.05 in 10% of pairs, about twice what it should. A planted three-month lead was found in 21%. Any news result is weaker than its p-value says, and has almost no power.
- **The same-month family is slightly generous at 5%.** 8% of families at 0.05 (1 to 9% is the range for a true 5%), 0% at 0.01. A pooled lead has to pass false-discovery control across the whole family, which asks for far less than 0.05 at the top, so this matters little.

## Families and corrections

**The primary family.** Every pooled test below goes into one family, with Benjamini-Hochberg at 5% across all of it:

- Lead, search before official: all monthly pairs; each issue with five or more monthly pairs; all yearly and quarterly pairs; each issue with five or more yearly pairs.
- Same period, search with official: each issue with five or more pairs, monthly and yearly separately. This is the "do they move together at all" angle, pooled by issue across cities, with no-relation redraws.
- Lead, news before official, and news before search: published news only. Only New York's news passes its gates today (Economy, Housing, Transport and Governance), so these are three and four pairs.

A pooled test's statistic is the mean lead score across its pairs (the mean correlation on Fisher's z scale for the same-period angle), against the same mean on every redraw.

**Per pair.** Every pair's own lead p-value and same-period p-value, each with Benjamini-Hochberg at 5% across all pairs, for the record. Per-pair results are not used to pick a finding.

**Not in any family.** The same news tests with Hong Kong's and London's news included, though it fails their gates (85% of items about the city). Shown for interest only.

## What counts as convincing

A lead (either way) is called convincing only if all of these hold:

1. Its pooled test passes the primary family at 5%.
2. With the months whose yearly change touches March 2020 to June 2021 left out of both sides, its pooled test still has p below 0.05, with the same sign. Spring 2020 was one shock that hit every city at once; a lead that rests on it is one event, not a pattern.
3. In each half of the cities (split by a fixed hash of the city's id, chosen before the run), the same sign with p below 0.10.

Anything short of that is described as not shown. An effect that passes 1 but not 2 or 3 is reported as resting on one event or on some of the cities.

## Data

- Official: every published official file in `v3/data/official/` for a city with published search.
- Search: Hong Kong and New York from `v3/data/search/` (London's search is not published: its Trends area is England). The other cities' search files are not yet in `v3/data/`. They were built in a scratch folder from the raw Trends pulls on branch `claude/search-pulls` at `cbc58487`, with the pipeline's own `search.build.build_all` (only cities whose every request has enough pulls). Their SHA-256 hashes are in `lead-lag-results.json` under `search_sources`. When the search thread moves them into `v3/data/`, the numbers here can shift slightly as more pulls are averaged.
- News: `v3/data/news/`.

167 search-and-official pairs in 33 cities: 84 monthly (26 Economy, 22 Safety, 16 Housing, 16 Cost of living, and 4 others), 82 yearly (31 Transport, 24 Health, 19 Environment, and 8 others) and 1 quarterly. Most are US cities. 4,000 redraws per test.
