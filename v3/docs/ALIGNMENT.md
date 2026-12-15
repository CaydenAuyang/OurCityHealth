# Alignment and gaps

How v3 measures whether the voices move together (`alignment.json`) and where they part (`gaps/{city}.json`). The code is `v3/pipeline/src/och_pipeline/alignment/`. The thresholds are in `v3/pipeline/config/thresholds.yml`, committed before any figure was computed on v3 data. The made-up-series results are in `v3/docs/alignment/calibration.md` and `v3/docs/alignment/detection.md`.

No model is called anywhere in this. Every figure is computed from the official, news and search files in `v3/data/`.

## What is compared

For each city and issue there are up to three pairings.

| Pairing | What moves against what |
| :-- | :-- |
| `news` | The official indicator against local news attention |
| `search` | The official indicator against search attention |
| `news_search` | News attention against search attention. This is the only pairing Governance has, since it has no official series. |

Everything is in yearly changes: each period minus the same period a year earlier. The official change is signed so that positive means worse. The attention change is averaged over the months the official value covers (one month, a quarter or a year), and a window needs three quarters of its months. A positive correlation means attention rose when the official figure got worse.

A yearly change that the official file marks as crossing a break is left out, and it ends any run of gap periods. It compares two different counts.

## The correlation and its interval

`r` is the plain correlation of the matched yearly changes. The hard part is the interval.

The fall study used a 12-month block bootstrap. On unrelated made-up series its intervals excluded zero in 7 of 40 trials, where a 95% interval should do so in 2. The cause is persistence: a sluggish series has far fewer independent points than it has months, and blocks of 12 months do not carry enough of that.

v3 uses surrogates instead. The attention series is redrawn 2,000 times with its own rhythm kept and its timing shuffled: each redraw has the same strength at every frequency as the real series (so the same sluggishness and the same month-to-month noise) and random phases. The spread of the correlation across the redraws is how far chance alone carries it. The interval is that spread around `r`, on the Fisher z scale, at 95%.

Details that matter:

- **Redraws are made month by month and then averaged** over the official value's window, exactly as the real series is. A quarterly or yearly pairing gets the right spread without a separate rule.
- **All forms of one attention series get the same random phases**, so the forms stay related to each other as they are in the data.
- **The series is mirrored before the transform.** A transform treats a series as a loop. A series that ends far from where it began has a jump at the join, which turns into fast wobble in every redraw and makes them less sluggish than the data.
- **The mean is kept, with a random sign.** A sluggish series often sits above or below zero for its whole length. Redraws that always averaged zero had shorter runs than the data, and the gap test flagged unrelated series up to 18% of the time. Which way one series drifts relative to another is a coin toss, so the sign is one.
- **The interval is never narrower than it would be for the same number of independent points.** `n_eff` is the number of independent points the interval's width amounts to. It is at most `n`.

`p` is the two-sided p-value from the same spread. `p_adjusted` is adjusted across every pair computed (Benjamini-Hochberg).

## Reliability

Noise weakens a correlation. A weak link in a noisy series is not evidence that there is no link, and two pairs can only be compared if they are about as noisy.

`reliability` is the share of the movement in the attention series' yearly change that carries from one month to the next, as against month-to-month jitter. It runs from 0 to 1. A noiseless random walk reads about 0.92. Classes: `high` at 0.8 or more, `moderate` at 0.6 or more, otherwise `low`.

## Bands

A band is read off the interval and never off the point estimate.

| Band | Rule |
| :-- | :-- |
| `high` | The whole interval is at or above 0.5 |
| `middle` | The whole interval is above zero |
| `low` | The interval includes zero and lies inside -0.5 to 0.5, and reliability is 0.6 or more |
| `opposite` | The whole interval is below zero |
| `unclear` | Anything else. `band_reason` says why. |

`low` is a claim (a strong link either way is ruled out), so it needs a narrow interval and a series that is not too noisy. Most short series come out `unclear`, which is the honest reading of a wide interval.

Where the attention series has a second form (see Gaps), the second form can take a band away and never give one. If it reads differently the pair is `unclear`. Two positive bands agree, and the pair gets the weaker. `single_form: true` marks a pair that had no second form to check against.

## Ranks

`rank` is a range: `best` and `worst` are the highest and lowest place the pair could hold, given the intervals. `position` is filled only when they are the same, which is the brief's "ranks only where intervals separate".

A pair is ranked only among pairs that are published, for the same issue and pairing, measured by the same indicator from the same publisher in the same unit and frequency, and in the same reliability class. Pairs in the `low` class are never ranked. Two cities' Economy pairs are compared only if both use, say, the same statistical office's unemployment rate.

## A city's own figure

`city_level.{city}.{news|search}` is the mean correlation across the city's published pairs for that voice, on the Fisher z scale. Its interval comes from redrawing all the issues together with the same phases, because a city's issue shares are not independent of each other. It needs three or more published pairs. The band uses the same rules.

## The gate

The brief's starting rule was "48 or more matched periods". That was written with monthly series in mind, where it means four years. Counted in periods, a yearly series would need 48 years. The rule is restated in the unit it meant, with a floor on the number of points:

- the matched periods cover 48 months or more, and
- there are 8 or more of them.

Eight is the fewest independent points at which a true correlation of 0.8 gives an interval clear of zero at least three times in four (67% at 7 points, 76% at 8, 82% at 9). Monthly and quarterly series that pass the first rule always pass the second, so the second is in practice the rule for yearly series: eight years.

When the gate fails nothing is computed for the pair. `excluded` says why.

## Gaps

A gap is a stretch in which the official figure moved one way and attention moved the other. The rule, from the brief:

1. **Six or more months in a row.** For a quarterly indicator that is two quarters, for a yearly one a single year.
2. **A minimum size.** Each period's size is the smallest of the three movements (official, attention in the first form, attention in the second form), each in units of its own usual yearly swing. The run's mean size must be 0.5 or more.
3. **Two forms of the attention measure agree.** Both must move against the official figure in every period of the run.
4. **False-discovery control across all pairs.** See below.

### Why the two forms are fixed

The brief names three forms: share, rate and log-ratio. "Any two of three" would not work. A share is a closed sum: when one issue's share rises the others fall, with no change in their coverage. The log-ratio is the share rescaled and falls with it, so share and log-ratio agreeing shows nothing.

The second form has to fail in a different way. For news it is `rate_per_outlet`, the items on the issue per outlet, which does not move when another issue's coverage does. It has its own fault (it moves with how many items are read from an outlet), which is why both are required. The log-ratio is computed and reported but does not count.

`tests/test_alignment_made_up.py` has the case this guards against: another issue surges, this issue's share falls though its own coverage rises, and the official figure worsens. The share alone shows a gap of more than a year. The two forms together show none.

### The test

For each pair the statistic is the score of its largest run: the sum of the period sizes, times the months each period covers. The same redraws used for the interval give the chance distribution: how often does an unrelated series with the same rhythm produce a run that scores as high? That share is the pair's p-value. Redraws continue until at least ten have scored as high, or 100,000 have been made.

Then Benjamini-Hochberg at 5% across every pair tested, published or not. Testing only the published pairs would leave the choice of family to the gates. A pair that passes is flagged, and its gaps are the runs whose own p-value is under the cutoff.

`gaps/{city}.json` has two lists. `gaps` holds the flagged ones, and only those are gaps. `tests` has one row per pair with its p-values and every run that met rules 1 to 3, flagged or not, so a reader can see what was looked at and what did not pass.

A gap states what moved. It never says why.

### Version 2 of the rule

The rule above is version 1. It was committed on 2026-12-08 in a8e7ee5e and run on Hong Kong, New York and London. It tested 16 news pairs and confirmed no gap.

Version 2 was written after that result. It was committed with its made-up-series results before it was run on any city.

**What changes.** Every yearly change the rule reads is first averaged over the 12 months up to each period: the official figure and both forms of attention. A stretch needs three quarters of its months, like any other window. The redraws are averaged the same way, so chance is measured on the same kind of series. The false-discovery rate is 2.5%, half of version 1's.

**What does not change.** Six months in a row, the minimum size of 0.5 (now in units of each averaged series' usual swing), the two forms, the test against redraws and Benjamini-Hochberg across every pair tested. The correlations, intervals, bands, ranks and the gate are untouched. For a yearly official figure the two versions are the same rule.

**Why.** Version 1 reads each month's yearly change. A monthly count jitters, one month's sign flips, and the run ends. The charts draw 12-month averages, so a visitor sees a gap as those lines moving apart. Version 2 reads what the chart draws.

**Why half the rate.** A second rule, run after a first found nothing, is a second look at the same cities. Hidden, that is how false findings are made. Here it is written down, and the rate is halved as its price. Version 1 stays in the code (`gap_smooth_months` of 0) and in `thresholds.yml`.

**Dates.** A version 2 gap is dated by the periods in which the averaged series moved apart. A 12-month average trails the figures it is made of, so a gap's dates run up to a year behind the months that caused it.

**The run.** Version 2 was run on 2026-12-08 on Hong Kong, New York and London, with the search index and the latest official series merged in first. It tested 18 pairs, 16 for news and 2 for London's search, and confirmed no gap. Version 1 on the same data also tests 18 pairs and confirms none. Version 2 is the rule in force (`GAP_RULE_VERSION` in `alignment/build.py`), and each gaps file states the version, the 12-month average and this history under `method`.

**A fault found on that run.** As first run, version 2 flagged one pair: New York, Cost of Living, news, for a single run of six months at close to the smallest size allowed, with p at 1 in 100,001. A six-month run with the smallest p there is, beside a 15-month run in Hong Kong at p 0.18, was not believable, so the pair was taken apart before anything was written down as a result.

The p was not real. Cost of Living is thin in New York's news: its share is zero in 12 of 83 months. The log-ratio is undefined in those months, so its yearly change starts later than the share's does. The redraws cover only the months in which every form has a yearly change. The rule read the pair on the months the share and the rate have, which reached four periods further back, and at those periods no redraw had a value. A redraw with a missing value scores zero. All 100,000 scored zero, so nothing beat the pair. With valid redraws of the two gap forms alone the same run has a p of about 0.58 (checked once by hand on 2026-12-08, not stored).

The made-up series never had a form with missing months, so the scoring did not show the fault. Version 1 cannot have it: its periods are the matched ones, and a matched period needs every form.

The fix has no setting in it. The pair is now averaged over the months its redraws cover and no others, so the pair and the redraws are read alike, as the rule says. And a gap test now stops with an error if any redraw has a missing value, in either version, instead of answering. On the corrected run New York's Cost of Living has no run at all. Where every form has the same months the fix changes nothing: 40 made-up pairs gave the same runs and p-values before and after, so the made-up-series results above stand. Version 1 was run again with the stop in place and its empty result stands. Two tests in `tests/test_alignment_made_up.py` reproduce the case and fail on the code as first run.

### What a page may describe (observations)

Since 2026-12-09 the site makes no claim. Where the lines an issue page draws visibly part, the
page may say so in plain words with dates. Those stretches are written to each gaps file as
`observations`: six months or more in which the yearly change in each 12-month average moved in
opposite directions, each by at least `min_size` of its own usual yearly swing, read on the one form
a page draws and cut where the official line turns. The settings are the gap rule's own
(`gaps_v2`), unchanged. There are no redraws, no p-value and no false-discovery step, so a stretch
is a description, not a finding. A page always adds that a split like this can happen by chance
over this much history, and says "confirmed" only where a row under `gaps` overlaps it. It is not
a version of the gap rule and does not count as one.

## What the made-up series show

The method was scored on made-up series, where the right answer is known, with the committed settings. The full table is `v3/docs/alignment/calibration.md`. It is written by `python -m och_pipeline alignment calibrate` from the stored results in `v3/pipeline/inputs/alignment/calibration.json`, and `methods.json` carries the summary so a page can quote it. A test fails if the page and the file differ, if the thresholds have changed since the run, or if the results fall below the bar. The figures below are from the run of 2026-12-08.

- **Unrelated series.** 42 sets of 400 pairs: six kinds of series (no memory, some memory, strong memory, a random walk, a walk under heavy noise, a walk with bursts), against monthly, quarterly and yearly official series, with 83, 142 and 274 months of attention. A 95% interval should wrongly exclude zero 5% of the time. This one did so 5.0% of the time on average, between 2.5% and 7.8% in any one set. With 400 pairs, a true 5% shows up as anything from about 3% to 7%.
- **The study's interval on the same pairs.** The 12-month block bootstrap wrongly excluded zero 15.4% of the time on average, between 6.8% and 23.2%.
- **Related series.** Where the yearly changes were built to correlate at 0.3 or 0.6, the interval held the true value 93.5% to 99.8% of the time. It runs wide on strongly related series, so it errs toward `unclear`.
- **The gap test on unrelated series.** p fell below 0.05 in 4.6% of pairs on average (2.5% to 7.2%).
- **Small p-values.** False-discovery control leans on the smallest p-values, so three cases were run on 4,000 pairs each. On a plain random walk the test is slightly cautious. On a walk with bursts, p fell below 0.002 in 0.35% to 0.47% of pairs, about twice what it should. This is listed under Limits.
- **Planted gaps.** A large planted gap of two or three years is not told from chance with 83 months of history (median p 0.06 to 0.12). With 142 months the median p is about 0.009, and with 274 months about 0.001 to 0.002.

Version 2 of the gap rule was scored on the same pairs and the same redraws, before it was run on any city:

- **Unrelated series.** p fell below 0.05 in 4.3% of pairs on average (1.5% to 6.8% in any one set), so it is no more likely than version 1 to see a gap in chance.
- **Small p-values.** On 4,000 pairs each, p fell below 0.002 in 0.15% to 0.20% of pairs for a walk with bursts, which is where it should be and better than version 1. For a plain random walk with 83 months it was 0.32%, a little high.
- **Planted gaps under month-to-month jitter.** With 274 months and a two-year gap twice the usual yearly swing, under jitter as large as that swing, version 1 gave p below 0.05 in 45% of pairs and version 2 in 87%. Below 0.01 it was 27% against 48%. For a gap half that size it was 8% against 28% at 0.05. With 83 months neither version tells a planted gap from chance (46% and 36% at 0.05, almost none below 0.01).
- **What that means.** Version 2 about doubles the chance of seeing a moderate gap in a long, jittery series. It does not make a short history long. The very small p-values that false-discovery control asks for across many pairs stay rare in both versions (below 0.001 in 10% of pairs for the two-year gap above), so few gaps will be confirmed either way.

## What a longer history would and would not do

Cayden asked on 2026-12-09 whether a longer history would let the gap test confirm gaps, with no threshold loosened. The made-up-series check was run at three lengths, with version 2 exactly as committed: 83 months (news as it stands), 142 (news from February 2015, where GDELT's article data starts) and 274 (search from January 2004, where Google Trends starts). No data was pulled for it.

The full table is `v3/docs/alignment/detection.md`. It is written by `python -m och_pipeline alignment detect` from the stored results in `v3/pipeline/inputs/alignment/detection.json`. A test fails if the page and the file differ, or if a threshold value has changed since the run. The figures below are from the run of 2026-12-09: 400 planted pairs for each case and 2,000 unrelated pairs of each kind. The made-up attention series carry month-to-month jitter matched to the real ones, at the level of the three cities' monthly news shares and at the level of their search shares. Size is the climb per year in units of each series' usual yearly swing.

- **A longer history makes a gap show in the pair's own p-value.** For a three-year gap of size 2 against a monthly official figure, p fell below 0.05 in 24% to 26% of pairs at 83 months, 62% to 65% at 142 and 93% to 94% at 274.
- **It does not get the gap confirmed.** A gap is confirmed only after false-discovery control across every pair tested. Alone among 18 pairs, which is what the three cities have today, the same gap was confirmed in 0% of pairs at 83 months, 1% at 142 and 15% to 17% at 274. Alone among 200 pairs it was 0%, 0% and 2%. Once the other cities have attention data about 440 pairs will be tested together.
- **Sizes beyond what real series hold do better, and still not well.** At size 3 and 274 months a three-year gap was confirmed in 35% to 41% of pairs among 18, 5% to 8% among 200 and 0% to 4% among 1,000.
- **Many gaps at once help only at 274 months, and mostly at sizes real series do not hold.** False-discovery control asks less of each gap when there are many. With a three-year gap in one pair in ten among 200, a size 2 gap was confirmed in 3% to 6% of pairs at 274 months and a size 3 gap in 22% to 30%. At 142 months it was 0% for both.
- **Yearly official figures do worse at every length.** They are 231 of the 341 published official indicators.
- **Why length is not what holds it back.** Both reasons are under Limits. The redraws carry the gap's own swing, so p seldom falls below 0.001: in 13% to 14% of pairs for the size 2 gap at 274 months and 62% at size 6. And the p that false-discovery control asks of a lone gap falls with every pair tested: 0.0014 at 18 pairs, 0.000125 at 200, 0.000025 at 1,000. News pairs count toward that number even where they cannot pass.
- **How large the planted sizes are.** The page compares them with the real official series by the steepest two-year stretch of each series, in its own standard deviations. At 274 months the made-up official series read 1.05 with nothing planted, 1.87 with a three-year gap of size 2 and 2.27 at size 3. The 73 published monthly official series with ten unbroken years since 2005 have a median of 1.32 and a largest value of 1.99. So size 2 is about as steep as the real official data gets, before asking that attention move the other way over the same months.
- **What the run cannot check.** False-discovery control rests on an unrelated pair's p-value falling at or below a bar no more often than the bar itself. Of the 20,000 unrelated pairs, 25 were at or below the bar for 18 pairs, where an exact test gives 27.8. At the bars for 200 and 1,000 pairs there were 5 and 1, where an exact test gives 2.5 and 0.5. Counts that small cannot tell an exact test from one a few times too generous. A p-value at those bars in a large family should have its redraws looked at before it is believed, as the fault on version 2's first run showed.

What follows from it. Taking news back to 2015 would not make news gaps confirmable. It would let a yearly official figure pass the alignment gate against news: such a pair has at most five matched periods today and would have ten. Search over its full history is the only voice where the test has any reach, once each term set has a Trends request of its own, and few confirmed gaps or none should be expected even then. No threshold was changed for this run, and the rule in force is still version 2.

## Limits

- **Seven years of news is too short to confirm a gap.** Two unrelated sluggish series move in opposite directions for a year or two quite often, and with 83 months there are too few separate stretches to tell that from a real gap. On made-up series even a large planted gap of two or three years is not told from chance at this length. Expect no news gap to be flagged until the series is longer. An empty `gaps` list means no gap could be confirmed. It does not mean the voices agree.
- **Yearly indicators need eight years.** News starts in 2020, so a yearly indicator has six matched periods against news and fails the gate until 2028. Against search, which starts in 2004, it passes.
- **Month-to-month jitter breaks runs.** For a monthly official figure the rule reads each month's yearly change, and a run needs six months in a row in both forms. Attention jitters from month to month, so one month's sign often flips and the run ends. In the monthly news pairs of the three cities the longest run in both forms was 1 to 10 months, and small. The rule is strict on monthly series and can miss a real gap of moderate size. This was seen after the first results, so version 1 was left as committed. Version 2 reads the 12-month averages instead.
- **A large, clean gap can still go unconfirmed.** The redraws are made from the attention series itself, so they carry the gap's own swing: a gap that is a large part of a series' movement raises the bar it has to clear. And false-discovery control across every pair asks a single gap for a very small p (at 2.5% and 18 pairs, about 0.0014). The made-up cities in `tests/test_alignment_build.py` show both: 274 months, 16 pairs, a three-year gap planted with no jitter. At four times the usual yearly swing, version 2 places the run at the right dates with the smallest p of the 16 and does not confirm it. Version 1 confirmed the same gap narrowly at its 5%. At six times the swing version 2 confirms it. In a scratch check over four made-up worlds, gaps of four and five years were confirmed in none. So an empty `gaps` list is the likely result for most cities under this rule, in either version, and it must not be read as agreement. Making the rule easier to pass would be a third look at the same cities. It would have to be designed on made-up series alone and judged on cities that have not been run. How often a planted gap is confirmed at 83, 142 and 274 months of history is in the section above and in `v3/docs/alignment/detection.md`.
- **Bursty series.** The redraws keep a series' rhythm but smooth out rare bursts. On made-up bursty series version 1's smallest p-values come up somewhat more often than they should (the table has the rates). Version 2's do not.
- **A share that is often zero.** Where an issue is so thin that its share is zero in some months, the log-ratio is undefined there, fewer periods are matched, and a gap is read only on the months every form has. New York's and London's Cost of Living news are the cases among the three cities.
- **The surrogates treat the series as steady over time.** A series whose rhythm changes partway (a new outlet panel, a change in how searches are sampled) is not steady. The news gate's stable-panel check and the search thread's pull spread are the guards.

## Search

Search files carry `share` and `ratio_to_reference`. Neither is a second form: the ratio is the set over the Economy set, so it falls whenever Economy searches rise and is constant for Economy itself.

The second form for search is `index`: the term set's own Trends index, averaged across pulls (`forms.search.level` in `thresholds.yml`). Where a search category does not carry it, the pair is computed with its band marked `single_form: true`, and no search gap is tested or flagged for it. A category that gains an index is tested on the next rebuild and drops `single_form`, with no change to this code. `tests/test_alignment_build.py` runs that case on a made-up city.

Search files carry `index` since 2026-12-08, and only for a set whose median monthly index is 10 or more (the search thread's rule, `index_min_median` in `config/search/pulls.yml`). Among the three cities that is London's Safety, Economy and Health. London's Safety and Economy search pairs are tested, with no gap. Health has no official series there. Until the staging of 2026-12-15 every Hong Kong and New York search pair was single-form, because no set there had a Trends request of its own. Since that staging they have: five Hong Kong sets (Safety, Housing, Transport, Environment, Cost of Living) and seven New York sets (Safety, Housing, Transport, Health, Education, Cost of Living, Governance) carry an index from a request of their own. The rest of their sets read below the floor in their own request too and stay single-form.

The index has to move to be a second form. Where a term set shares its Trends request with a much larger set, its index reads 1, 2 or 3 on a scale of 100 for years, and its yearly change is exactly zero in most months. A zero is not a move against the official figure, so no run can form, and where the index and the share then read differently the band becomes `unclear`. A trial build on 2026-12-08 with the index first supplied for Hong Kong, New York and London (the study's requests, where Economy sets the scale) tested 21 search pairs under version 1 and confirmed no gap, and two published New York bands turned `unclear`. That is why the search thread set the floor of 10 above. An index from a request in which the set is alone, or is the largest, does not have this problem.

A second form is needed and is not enough. Version 2 reads 12-month averages of the official figure and needs a value in nine of each twelve months (`matching.window_min_share` in `thresholds.yml`). A monthly figure the publisher collects every other month has six, so no average can be made and the pair has no gap test, whatever forms its attention series has. Since the staging of 2026-12-15 this is the case for ten published search pairs, the Cost of Living pair of Baltimore, Boston, Dallas, Detroit, Fort Worth, Houston, Philadelphia, San Francisco, Seattle and Washington, whose consumer price index BLS collects every other month. Such a pair keeps `single_form: false` and its band, and its `gap_test.why_not` says the official figure has too few months for the averages. It does not say a second form is missing. `core.analyse` records which figure fell short in `gaps_unread`, and `tests/test_alignment_build.py` runs the case on a made-up city. The build can give two more reasons, neither met in the data so far: fewer than four periods at which every form has its 12-month average, and a series that does not move over the periods the rule reads. Whatever the rule recorded is read before `single_form`, so a pair whose file carries an index never says it has none. Testing these pairs would take a change to the gap rule, which is Cayden's to make.

## What changed from the study

| | Fall study | v3 |
| :-- | :-- | :-- |
| Interval | 12-month block bootstrap | Surrogates with the series' own rhythm |
| Unrelated made-up series called related | 7 of 40 in the study's own check; 15.4% on the series used here | 5.0% on the same series |
| Gap | Six months of opposite signs | Six months, a minimum size, two forms, false-discovery control |
| Yearly series | Could not pass the 48-period rule | Pass with eight years |
| Bands and ranks | None | Read off the interval |

The study's own pair table and runs are no longer in `v3/data/`. They remain in the study's repository, and `tests/test_study_reproduction.py` still checks that this code reproduces them.
