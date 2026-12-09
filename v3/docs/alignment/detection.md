# How often a planted gap is confirmed, by length of history

Written by `python -m och_pipeline alignment detect` from the stored numbers in `v3/pipeline/inputs/alignment/detection.json`. Do not edit by hand. Every series is made up, so the right answer is known.

The rule is version 2 exactly as committed in `v3/pipeline/config/thresholds.yml`: every yearly change averaged over 12 months, 6 months in a row, a mean size of 0.5, up to 100,000 redraws, and false discoveries held to 2.5% across every pair tested. Nothing was changed for this run.

## What was planted

Two unrelated sluggish series, one for the official figure and one for attention, with one stretch in which the official figure worsens steadily while attention falls steadily, in both forms. Size is the climb per year in units of each series' own usual yearly swing: 2 is large, 3 is very large, 4 and 6 are larger than anything expected in a real series. The stretch sits at a random place in the series.

Attention carries month-to-month jitter at two levels, chosen so that the made-up series are as jittery as the real ones. `news` is the level of the monthly news shares of Hong Kong, New York and London (jitter 1). `search` is the level of their search shares (jitter 0.5).

## How to read the columns

- **Placed**: the largest run the rule found overlaps the planted stretch.
- **p below 0.05**: the pair's own p-value is small. This is not a confirmation. The rule confirms nothing on one pair's p-value alone.
- **Confirmed, alone among N**: the planted pair is the only real gap among N pairs tested together, and it is flagged after false-discovery control. 18 pairs is what the three cities have today. About 1,000 is every official indicator against both attention voices.
- **Confirmed, 1 in 10**: one pair in ten has a gap of this size. False-discovery control asks less of each gap when there are many.

## Monthly official figure

400 planted pairs per row.

| Jitter like | Planted months | Size | Months of history | Placed | p below 0.05 | Below 0.001 | Confirmed, alone among 18 | Among 200 | Among 1,000 | Confirmed, 1 in 10: of 200 | Of 1,000 |
| :-- | --: | --: | :-- | --: | --: | --: | --: | --: | --: | --: | --: |
| news | 24 | 2 | 83 (news today) | 100% | 24% | 0% | 1% | 0% | 0% | 0% | 0% |
| news | 24 | 2 | 142 (news from 2015) | 100% | 65% | 0% | 1% | 0% | 0% | 0% | 0% |
| news | 24 | 2 | 274 (search from 2004) | 100% | 82% | 11% | 15% | 0% | 0% | 2% | 0% |
| news | 24 | 3 | 83 (news today) | 100% | 32% | 0% | 0% | 0% | 0% | 0% | 0% |
| news | 24 | 3 | 142 (news from 2015) | 100% | 86% | 2% | 4% | 0% | 0% | 0% | 0% |
| news | 24 | 3 | 274 (search from 2004) | 100% | 100% | 36% | 45% | 10% | 4% | 38% | 31% |
| news | 36 | 2 | 83 (news today) | 100% | 26% | 0% | 0% | 0% | 0% | 0% | 0% |
| news | 36 | 2 | 142 (news from 2015) | 100% | 65% | 0% | 1% | 0% | 0% | 0% | 0% |
| news | 36 | 2 | 274 (search from 2004) | 100% | 93% | 13% | 15% | 2% | 1% | 3% | 1% |
| news | 36 | 3 | 83 (news today) | 100% | 29% | 0% | 0% | 0% | 0% | 0% | 0% |
| news | 36 | 3 | 142 (news from 2015) | 100% | 78% | 1% | 1% | 0% | 0% | 0% | 0% |
| news | 36 | 3 | 274 (search from 2004) | 100% | 100% | 28% | 35% | 5% | 0% | 22% | 15% |
| news | 36 | 4 | 83 (news today) | 100% | 33% | 0% | 1% | 0% | 0% | 0% | 0% |
| news | 36 | 4 | 142 (news from 2015) | 100% | 85% | 0% | 1% | 0% | 0% | 0% | 0% |
| news | 36 | 4 | 274 (search from 2004) | 100% | 100% | 44% | 53% | 9% | 4% | 52% | 50% |
| news | 36 | 6 | 83 (news today) | 100% | 40% | 0% | 0% | 0% | 0% | 0% | 0% |
| news | 36 | 6 | 142 (news from 2015) | 100% | 95% | 1% | 2% | 0% | 0% | 0% | 0% |
| news | 36 | 6 | 274 (search from 2004) | 100% | 100% | 62% | 69% | 15% | 11% | 78% | 78% |
| search | 24 | 2 | 83 (news today) | 100% | 26% | 0% | 0% | 0% | 0% | 0% | 0% |
| search | 24 | 2 | 142 (news from 2015) | 100% | 63% | 2% | 2% | 0% | 0% | 0% | 0% |
| search | 24 | 2 | 274 (search from 2004) | 100% | 84% | 9% | 12% | 1% | 0% | 2% | 1% |
| search | 24 | 3 | 83 (news today) | 100% | 35% | 0% | 0% | 0% | 0% | 0% | 0% |
| search | 24 | 3 | 142 (news from 2015) | 100% | 85% | 2% | 2% | 0% | 0% | 0% | 0% |
| search | 24 | 3 | 274 (search from 2004) | 100% | 99% | 34% | 46% | 14% | 6% | 37% | 30% |
| search | 36 | 2 | 83 (news today) | 100% | 24% | 0% | 0% | 0% | 0% | 0% | 0% |
| search | 36 | 2 | 142 (news from 2015) | 100% | 62% | 1% | 1% | 0% | 0% | 0% | 0% |
| search | 36 | 2 | 274 (search from 2004) | 100% | 94% | 14% | 17% | 2% | 0% | 6% | 1% |
| search | 36 | 3 | 83 (news today) | 100% | 27% | 0% | 1% | 1% | 0% | 0% | 0% |
| search | 36 | 3 | 142 (news from 2015) | 100% | 74% | 1% | 2% | 0% | 0% | 0% | 0% |
| search | 36 | 3 | 274 (search from 2004) | 100% | 100% | 31% | 41% | 8% | 4% | 30% | 23% |
| search | 36 | 4 | 83 (news today) | 100% | 36% | 0% | 0% | 0% | 0% | 0% | 0% |
| search | 36 | 4 | 142 (news from 2015) | 100% | 84% | 1% | 1% | 0% | 0% | 0% | 0% |
| search | 36 | 4 | 274 (search from 2004) | 100% | 100% | 46% | 56% | 12% | 6% | 56% | 55% |
| search | 36 | 6 | 83 (news today) | 100% | 43% | 0% | 0% | 0% | 0% | 0% | 0% |
| search | 36 | 6 | 142 (news from 2015) | 100% | 94% | 1% | 2% | 0% | 0% | 0% | 0% |
| search | 36 | 6 | 274 (search from 2004) | 100% | 100% | 62% | 75% | 19% | 6% | 86% | 86% |

## Yearly official figure

400 planted pairs per row. A yearly figure has five periods against 83 months of attention and fails the alignment gate, so that length is not shown.

| Jitter like | Planted months | Size | Months of history | Placed | p below 0.05 | Below 0.001 | Confirmed, alone among 18 | Among 200 | Among 1,000 | Confirmed, 1 in 10: of 200 | Of 1,000 |
| :-- | --: | --: | :-- | --: | --: | --: | --: | --: | --: | --: | --: |
| news | 36 | 2 | 142 (news from 2015) | 98% | 53% | 1% | 2% | 0% | 0% | 0% | 0% |
| news | 36 | 2 | 274 (search from 2004) | 99% | 82% | 4% | 6% | 1% | 0% | 1% | 1% |
| news | 36 | 3 | 142 (news from 2015) | 100% | 66% | 2% | 4% | 0% | 0% | 1% | 0% |
| news | 36 | 3 | 274 (search from 2004) | 100% | 99% | 21% | 25% | 4% | 1% | 11% | 5% |
| news | 36 | 6 | 142 (news from 2015) | 100% | 88% | 2% | 2% | 0% | 0% | 0% | 0% |
| news | 36 | 6 | 274 (search from 2004) | 100% | 100% | 50% | 56% | 13% | 4% | 61% | 60% |
| search | 36 | 2 | 142 (news from 2015) | 98% | 48% | 2% | 3% | 0% | 0% | 0% | 0% |
| search | 36 | 2 | 274 (search from 2004) | 100% | 87% | 6% | 9% | 1% | 0% | 2% | 0% |
| search | 36 | 3 | 142 (news from 2015) | 100% | 64% | 2% | 2% | 0% | 0% | 0% | 0% |
| search | 36 | 3 | 274 (search from 2004) | 100% | 99% | 15% | 22% | 5% | 1% | 6% | 3% |
| search | 36 | 6 | 142 (news from 2015) | 100% | 86% | 2% | 3% | 0% | 0% | 0% | 0% |
| search | 36 | 6 | 274 (search from 2004) | 100% | 100% | 44% | 55% | 11% | 0% | 55% | 53% |

## Unrelated pairs

2,000 unrelated pairs of each kind, the pool the families above draw from. A p-value below 0.05 should come up about 5% of the time or less.

| Official figure | Jitter like | Months of history | p below 0.05 | Below 0.01 | Below 0.001 | Below 0.0001 |
| :-- | :-- | :-- | --: | --: | --: | --: |
| Monthly | search | 83 (news today) | 4.0% | 0.90% | 0.05% | 0.00% |
| Monthly | news | 83 (news today) | 3.4% | 0.35% | 0.10% | 0.00% |
| Monthly | search | 142 (news from 2015) | 4.8% | 0.65% | 0.00% | 0.00% |
| Monthly | news | 142 (news from 2015) | 5.5% | 1.00% | 0.15% | 0.05% |
| Monthly | search | 274 (search from 2004) | 4.7% | 1.35% | 0.30% | 0.05% |
| Monthly | news | 274 (search from 2004) | 4.7% | 1.05% | 0.05% | 0.05% |
| Yearly | search | 142 (news from 2015) | 5.9% | 1.00% | 0.00% | 0.00% |
| Yearly | news | 142 (news from 2015) | 6.0% | 1.30% | 0.10% | 0.05% |
| Yearly | search | 274 (search from 2004) | 5.1% | 1.00% | 0.15% | 0.00% |
| Yearly | news | 274 (search from 2004) | 4.7% | 1.10% | 0.10% | 0.05% |

False-discovery control rests on one thing: an unrelated pair's p-value falls at or below a bar no more often than the bar itself. The bar a lone gap must clear is the rule's 2.5% divided by the number of pairs tested. Across all 20,000 unrelated pairs above:

| Pairs tested together | Bar a lone gap must clear | Unrelated pairs at or below it | An exact test would give |
| --: | --: | --: | --: |
| 18 | 0.001389 | 25 | 27.78 |
| 200 | 0.000125 | 5 | 2.5 |
| 1,000 | 0.000025 | 1 | 0.5 |

The first row can be checked: its count should be close to what an exact test would give. The two smaller bars cannot be checked closely with 20,000 pairs. An exact test would put only a few pairs at or below them, and a count twice as large, or of none, would not be surprising. So this run cannot rule out a test that is a few times too generous at those bars. A p-value that small in a large family should have its redraws looked at before it is believed.

One thing follows for the tables above. Each made-up family draws its unrelated pairs from the 2,000 of one kind, so a single very small p-value among them turns up in many of the large families. Where it does, false-discovery control asks a little less of the planted pair. The columns for 200 and 1,000 pairs are, if anything, slightly high.

## How steep the planted sizes are beside real official series

A size both can be measured in: a series' steepest stretch is the largest mean of 24 yearly changes in a row, in either direction, in units of the series' own standard deviation. The table gives the median for the made-up official series.

| Planted | 142 months of history | 274 months of history |
| :-- | --: | --: |
| Nothing | 0.90 | 1.05 |
| Size 2 for 24 months | 1.55 | 1.65 |
| Size 3 for 24 months | 1.91 | 2.15 |
| Size 2 for 36 months | 1.72 | 1.87 |
| Size 3 for 36 months | 1.99 | 2.27 |
| Size 4 for 36 months | 2.16 | 2.52 |
| Size 6 for 36 months | 2.29 | 2.80 |

The real ones: 73 published monthly official series in 35 cities have 120 or more months in a row since 2005-01 with no break and no missing value (`v3/data` version 2026.12.0). Their steepest stretch runs from 0.58 to 1.99, with a median of 1.32 and three quarters at or below 1.51. 19 are at or above 1.5, 7 are at or above 1.75, 0 are at or above 2. The steepest are London cost of living 1.99, New York safety 1.93, Chicago housing 1.84.

A gap also needs attention to move the other way by as much over the same months, which this comparison does not count.
