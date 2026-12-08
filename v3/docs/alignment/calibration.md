# Alignment and gaps on made-up series

Written by `python -m och_pipeline alignment calibrate`. Do not edit by hand. Every series here is made up, so the right answer is known. The method is in `v3/docs/ALIGNMENT.md` and the settings are the committed ones in `v3/pipeline/config/thresholds.yml` (2000 redraws). The numbers are stored in `v3/pipeline/inputs/alignment/calibration.json`, and a test fails if this page differs from them.

## Unrelated series

400 pairs per row. The two series have nothing to do with each other, so a 95% interval should exclude zero about 5% of the time and the gap test should give p below 0.05 about 5% of the time. With this many pairs a rate between about 3% and 7% is what a true 5% looks like.

Across the 42 rows the interval wrongly excluded zero 2.5% to 7.8% of the time (mean 5.0%), and the gap test gave p below 0.05 2.5% to 7.2% of the time (mean 4.6%). The fall study's 12-month block bootstrap, run on the same pairs (1000 resamples), excluded zero 6.8% to 23.2% of the time (mean 15.4%).

The gap rule has two versions (`v3/docs/ALIGNMENT.md`). Version 1 reads each period as published. Version 2 reads every yearly change averaged over 12 months. Both were run on the same pairs and the same redraws. Version 2 gave p below 0.05 1.5% to 6.8% of the time (mean 4.3%). For a yearly official series the two versions are the same rule.

| Official series | Months of attention | Matched periods | Kind of series | Interval excludes zero | Study's block bootstrap excludes zero | Gap p below 0.05 | Gap p below 0.01 | Version 2: gap p below 0.05 | Version 2: below 0.01 |
| :-- | --: | --: | :-- | --: | --: | --: | --: | --: | --: |
| monthly | 83 | 71 | white | 6.2% | 23.2% | 3.8% | 0.5% | 3.2% | 0.5% |
| monthly | 83 | 71 | ar5 | 4.5% | 22.0% | 4.0% | 1.0% | 5.0% | 0.5% |
| monthly | 83 | 71 | ar9 | 4.8% | 22.8% | 2.5% | 1.0% | 4.5% | 1.0% |
| monthly | 83 | 71 | walk | 4.0% | 18.2% | 2.8% | 0.2% | 2.8% | 0.5% |
| monthly | 83 | 71 | walk+noise | 5.5% | 18.5% | 5.2% | 0.5% | 1.5% | 0.8% |
| monthly | 83 | 71 | spiky | 5.5% | 21.0% | 5.2% | 1.2% | 3.0% | 0.8% |
| monthly | 142 | 130 | white | 5.8% | 18.8% | 5.8% | 1.8% | 4.8% | 0.5% |
| monthly | 142 | 130 | ar5 | 5.5% | 22.5% | 4.2% | 0.8% | 5.5% | 0.8% |
| monthly | 142 | 130 | ar9 | 3.5% | 16.5% | 3.0% | 0.8% | 3.8% | 0.2% |
| monthly | 142 | 130 | walk | 5.5% | 17.2% | 3.5% | 0.5% | 5.8% | 0.2% |
| monthly | 142 | 130 | walk+noise | 6.2% | 17.5% | 3.5% | 0.2% | 3.2% | 0.0% |
| monthly | 142 | 130 | spiky | 7.0% | 15.2% | 4.2% | 0.8% | 3.5% | 0.5% |
| monthly | 274 | 262 | white | 3.5% | 12.8% | 5.8% | 1.5% | 3.0% | 0.5% |
| monthly | 274 | 262 | ar5 | 5.0% | 18.0% | 5.0% | 0.5% | 4.0% | 0.2% |
| monthly | 274 | 262 | ar9 | 6.8% | 19.0% | 4.8% | 0.8% | 5.0% | 0.8% |
| monthly | 274 | 262 | walk | 4.0% | 13.8% | 4.5% | 0.8% | 2.5% | 0.5% |
| monthly | 274 | 262 | walk+noise | 6.0% | 11.5% | 5.5% | 0.8% | 3.5% | 1.0% |
| monthly | 274 | 262 | spiky | 6.0% | 14.8% | 7.2% | 2.0% | 6.2% | 1.2% |
| quarterly | 83 | 23 | white | 6.0% | 20.2% | 6.0% | 1.0% | 5.2% | 1.5% |
| quarterly | 83 | 23 | ar5 | 2.5% | 16.0% | 4.8% | 0.8% | 3.8% | 0.5% |
| quarterly | 83 | 23 | ar9 | 3.5% | 18.8% | 4.8% | 1.5% | 3.8% | 0.0% |
| quarterly | 83 | 23 | walk | 3.8% | 19.0% | 3.0% | 0.2% | 2.0% | 0.2% |
| quarterly | 83 | 23 | walk+noise | 4.5% | 18.0% | 3.8% | 0.2% | 2.5% | 0.5% |
| quarterly | 83 | 23 | spiky | 5.0% | 19.8% | 4.8% | 1.2% | 3.5% | 0.8% |
| quarterly | 274 | 87 | white | 5.0% | 13.8% | 5.5% | 1.2% | 5.5% | 1.8% |
| quarterly | 274 | 87 | ar5 | 5.5% | 14.0% | 4.2% | 0.2% | 4.8% | 1.2% |
| quarterly | 274 | 87 | ar9 | 5.2% | 13.5% | 4.8% | 0.8% | 4.5% | 0.5% |
| quarterly | 274 | 87 | walk | 5.2% | 12.8% | 4.5% | 0.5% | 3.5% | 0.0% |
| quarterly | 274 | 87 | walk+noise | 5.0% | 12.5% | 2.5% | 0.5% | 3.5% | 0.2% |
| quarterly | 274 | 87 | spiky | 5.5% | 12.0% | 4.2% | 1.8% | 4.8% | 1.2% |
| yearly | 142 | 10 | white | 7.8% | 15.5% | 6.0% | 1.8% | 6.0% | 1.8% |
| yearly | 142 | 10 | ar5 | 6.8% | 15.5% | 6.5% | 2.0% | 6.5% | 2.0% |
| yearly | 142 | 10 | ar9 | 6.2% | 12.0% | 5.8% | 1.8% | 5.8% | 1.8% |
| yearly | 142 | 10 | walk | 2.8% | 10.5% | 5.8% | 0.0% | 5.8% | 0.0% |
| yearly | 142 | 10 | walk+noise | 4.2% | 10.8% | 3.2% | 0.8% | 3.2% | 0.8% |
| yearly | 142 | 10 | spiky | 3.0% | 6.8% | 4.8% | 0.8% | 4.8% | 0.8% |
| yearly | 274 | 21 | white | 5.5% | 16.0% | 6.8% | 1.2% | 6.8% | 1.2% |
| yearly | 274 | 21 | ar5 | 5.5% | 12.0% | 5.5% | 0.8% | 5.5% | 0.8% |
| yearly | 274 | 21 | ar9 | 2.5% | 8.2% | 5.0% | 1.0% | 5.0% | 1.0% |
| yearly | 274 | 21 | walk | 3.2% | 10.2% | 4.5% | 0.8% | 4.5% | 0.8% |
| yearly | 274 | 21 | walk+noise | 4.5% | 7.5% | 3.2% | 1.0% | 3.2% | 1.0% |
| yearly | 274 | 21 | spiky | 4.5% | 9.0% | 4.8% | 0.8% | 4.8% | 0.8% |

Kinds: `white` has no memory; `ar5` and `ar9` have some and strong memory; `walk` is a random walk, the sluggish kind that fooled the fall study's intervals; `walk+noise` is a walk under heavy month-to-month noise; `spiky` is a walk with rare bursts that fade over about a year.

## Small p-values

False-discovery control leans on the small p-values, so the gap test is checked further out on 4000 unrelated pairs per row.

| Kind of series | Months | Gap p below 0.05 | Below 0.01 | Below 0.002 | Version 2: below 0.05 | Version 2: below 0.01 | Version 2: below 0.002 |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| walk | 83 | 3.6% | 0.50% | 0.08% | 2.6% | 0.57% | 0.32% |
| spiky | 83 | 5.3% | 1.38% | 0.47% | 3.3% | 0.73% | 0.20% |
| spiky | 142 | 5.7% | 1.52% | 0.35% | 4.2% | 0.77% | 0.15% |

## Related series

400 pairs per row, built so that the yearly changes correlate at the stated value. A 95% interval should hold the true value about 95% of the time.

| Official series | Months | Kind | True correlation | Mean r found | Interval holds the truth | Interval clears zero |
| :-- | --: | :-- | --: | --: | --: | --: |
| monthly | 83 | ar9 | 0.3 | 0.28 | 95.5% | 14.8% |
| monthly | 83 | ar9 | 0.6 | 0.57 | 95.8% | 60.5% |
| monthly | 83 | walk | 0.3 | 0.28 | 93.5% | 10.5% |
| monthly | 83 | walk | 0.6 | 0.58 | 97.0% | 50.2% |
| monthly | 83 | walk+noise | 0.3 | 0.29 | 95.0% | 38.8% |
| monthly | 83 | walk+noise | 0.6 | 0.60 | 99.0% | 100.0% |
| monthly | 274 | ar9 | 0.3 | 0.30 | 96.2% | 51.0% |
| monthly | 274 | ar9 | 0.6 | 0.60 | 99.5% | 99.8% |
| monthly | 274 | walk | 0.3 | 0.29 | 96.2% | 40.5% |
| monthly | 274 | walk | 0.6 | 0.59 | 98.5% | 99.8% |
| monthly | 274 | walk+noise | 0.3 | 0.30 | 94.5% | 90.2% |
| monthly | 274 | walk+noise | 0.6 | 0.59 | 98.5% | 100.0% |
| quarterly | 142 | ar9 | 0.3 | 0.30 | 97.0% | 24.0% |
| quarterly | 142 | ar9 | 0.6 | 0.59 | 98.2% | 81.0% |
| quarterly | 142 | walk | 0.3 | 0.30 | 97.0% | 18.0% |
| quarterly | 142 | walk | 0.6 | 0.60 | 98.0% | 72.0% |
| quarterly | 142 | walk+noise | 0.3 | 0.28 | 94.5% | 29.0% |
| quarterly | 142 | walk+noise | 0.6 | 0.58 | 98.0% | 90.2% |
| yearly | 274 | ar9 | 0.3 | 0.28 | 95.2% | 16.2% |
| yearly | 274 | ar9 | 0.6 | 0.60 | 99.8% | 82.0% |
| yearly | 274 | walk | 0.3 | 0.30 | 96.8% | 20.2% |
| yearly | 274 | walk | 0.6 | 0.59 | 98.5% | 80.2% |
| yearly | 274 | walk+noise | 0.3 | 0.28 | 95.2% | 19.8% |
| yearly | 274 | walk+noise | 0.6 | 0.60 | 99.0% | 84.0% |

## Planted gaps

Two unrelated monthly series with one planted stretch in which the official figure worsens steadily while attention falls steadily, in both forms. Size is the climb per year in units of the series' own usual yearly swing. The table shows how often the gap test gives a small p-value.

| Months of history | Planted months | Size | Background memory | Pairs | Median p | p below 0.05 | Below 0.01 | Below 0.001 |
| --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 83 | 18 | 2 | 0.9 | 40 | 0.0912 | 32.5% | 5.0% | 0.0% |
| 83 | 24 | 3 | 0.9 | 40 | 0.0605 | 40.0% | 7.5% | 2.5% |
| 83 | 36 | 3 | 0.9 | 40 | 0.1179 | 2.5% | 0.0% | 0.0% |
| 142 | 24 | 3 | 0.9 | 40 | 0.0092 | 95.0% | 52.5% | 10.0% |
| 274 | 24 | 3 | 0.9 | 40 | 0.0016 | 100.0% | 100.0% | 42.5% |
| 274 | 36 | 3 | 0.9 | 40 | 0.0010 | 97.5% | 87.5% | 50.0% |
| 274 | 24 | 2 | 0.5 | 40 | 0.0016 | 92.5% | 75.0% | 45.0% |

What this shows: seven years of attention (83 months, about the length of the news series in December 2026) is too short to tell even a large gap from chance. Two unrelated sluggish series move in opposite directions for a year or two quite often. With twelve years a large gap usually gives a p-value under 0.05, and with twenty-two it usually gives one under 0.01. False-discovery control across many pairs asks for smaller p-values still, so a gap is confirmed only with long histories.

## Planted gaps under month-to-month jitter

The same planted stretch, with month-to-month noise added to attention of the kind a monthly count has. Jitter is the noise in one month, in units of the series' usual yearly swing. Both versions of the gap rule read the same series and the same redraws. This table was made before version 2 was run on any city.

| Months of history | Planted months | Size | Jitter | Pairs | Version 1: median p | p below 0.05 | Below 0.01 | Below 0.001 | Version 2: median p | p below 0.05 | Below 0.01 | Below 0.001 |
| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 83 | 24 | 3 | 1 | 100 | 0.0562 | 46.0% | 5.0% | 0.0% | 0.0607 | 36.0% | 2.0% | 0.0% |
| 142 | 24 | 3 | 1 | 100 | 0.0187 | 70.0% | 38.0% | 2.0% | 0.0165 | 88.0% | 35.0% | 2.0% |
| 142 | 24 | 2 | 0.5 | 100 | 0.0465 | 53.0% | 27.0% | 5.0% | 0.0345 | 62.0% | 20.0% | 3.0% |
| 274 | 24 | 3 | 1 | 100 | 0.0037 | 87.0% | 66.0% | 32.0% | 0.0021 | 99.0% | 81.0% | 37.0% |
| 274 | 24 | 2 | 1 | 100 | 0.0642 | 45.0% | 27.0% | 8.0% | 0.0117 | 87.0% | 48.0% | 10.0% |
| 274 | 24 | 2 | 0.5 | 100 | 0.0140 | 69.0% | 46.0% | 13.0% | 0.0097 | 78.0% | 52.0% | 12.0% |
| 274 | 24 | 1 | 1 | 100 | 0.4833 | 8.0% | 3.0% | 1.0% | 0.2096 | 28.0% | 10.0% | 0.0% |
| 274 | 36 | 1 | 1 | 100 | 0.3046 | 12.0% | 3.0% | 1.0% | 0.1082 | 33.0% | 14.0% | 2.0% |
