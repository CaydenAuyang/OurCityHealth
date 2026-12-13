# Draw-size test (news method spec A4), 2026-12-13

Rule: `docs/DECISIONS.md`, "News method spec (2026-12-13)", "Draw-size test, rule fixed before it ran", written and committed before the test ran. Free: stored headline labels only, no model call, no BigQuery. Step: `python -m och_pipeline news draw-size`. Full output: `draw_size.json` (summary) and `draw_size_rows.csv` (every city, issue and size).

The readings in `draw_size_rows.csv` are simulation outputs on a random two thirds of each outlet-month, made to choose the draw size. They are not the site's figures, and most of these cities show no news line on the site.

Data: 107 cities with coded validation items and a current panel, nine issues each (963 city-issues), months 2020-01 to 2026-11. A random third of each outlet-month's stored items is removed to stand in for the about-the-city filter.

## Result: 1,000 (no smaller size passes all three checks)

| Draw a city-month | (a) change narrow enough: city-issues lost vs 1,000 | (b) steady-outlets result flips vs 1,000 | (c) readings outside their own interval | Passes |
| --: | --: | --: | --: | :-- |
| 1,000 | 960 of 963 pass (a) | | | |
| 800 | 0 | 70 | 0 | no, (b) |
| 600 | 1 | 121 | 0 | no, (a) and (b) |
| 400 | 83 | 189 | 1 (2.1 expected by chance) | no, all three |

Check (b) is the one that decides. It is not a good measure of draw size. With 20 more seeds, two 1,000 draws that differ only in which third of items is removed give different steady-outlets results on 218 of 963 city-issues on average. That is more flips than the 400 draw shows against 1,000 (189 with the spec seed, 177 on average over the 20 seeds). The check's correlation and same-direction tests sit close to their lines for many city-issues, so small changes in which items are kept flip them. The rule is not changed for this. The finding is reported as an open item, because it applies to any rerun whatever the draw size: when Jev's filter replaces today's, many steady-outlets results can change from item selection alone.

Checks (a) and (c) on their own: 800 loses nothing, 600 loses one city-issue on (a), and 400 loses 83 on (a). Largest move of a 12-month reading against the 1,000 draw: 0.46 points at 800, 0.74 at 600, 1.19 at 400.

## Monthly series used in the alignment test

Share of a monthly news series' variation that is sampling noise (median over the 963 city-issues), and how many city-issues fall below reliability 0.8 and 0.6 (reliability = 1 minus the noise share):

| Draw | Median noise share | Reliability under 0.8 | Under 0.6 |
| --: | --: | --: | --: |
| 1,000 | 10.1% | 202 | 37 |
| 800 | 11.1% | 232 | 46 |
| 600 | 13.8% | 313 | 71 |
| 400 | 20.3% | 490 | 156 |

At 400 about half of all city-issues fall under reliability 0.8.

## Cost and fetch time on today's piles

170 cities in today's pull, every month of the window. Jev at $0.042 per million input tokens (output free) and an estimated 2,800 tokens an article until the pilot measures it. Fetch at the Mac's 11,800 pages an hour and the cloud pilot's 27,000.

| Draw | Articles | Jev | Fetch, cloud | Fetch, Mac |
| --: | --: | --: | --: | --: |
| Every article | 54,025,227 | about $6,350 | 83 days | 191 days |
| 1,000 | 9,662,665 | about $1,140 | 15 days | 34 days |
| 800 | 8,200,585 | about $960 | 13 days | 29 days |
| 600 | 6,545,807 | about $770 | 10 days | 23 days |
| 400 | 4,728,076 | about $560 | 7 days | 17 days |

The "Every article" row is `cost.every_article` in `draw_size.json`: the piles (articles after the city filter) of current panel outlets, summed over the 170 cities. These are estimates on today's piles. Spec A adds non-geotagged articles from local outlets, which makes piles, and therefore draws in cities that run short of the cap, larger. The cloud rate is from the pilot's progress lines and may fall at full scale (some sites block cloud addresses).

## Volume line restated (spec A3)

Median monthly estimated kept articles in the full pile, with the three coders' about-the-city share standing in for Jev's until the pilot measures it: 102 of the 107 cities reach 300, against 107 of 107 under today's count of labeled items in the draw. The five below: Algiers (224), Portland (260), Lima (255), Indianapolis (290) and Havana (298). All five are near the line, so Jev's measured share will decide them.

## Not checked

The random third removed here does not model a filter that keeps some issues more than others; the Jev pilot measures that. The place in line is random, not GDELT's hash order. Fetch losses (unreadable pages) are not simulated.
