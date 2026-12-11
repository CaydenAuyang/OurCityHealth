# About-city diagnosis

Why most scored cities fail the news gate's about-city check (85% or more of sampled items about the city). Written 2026-12-11 from data already collected: no new model calls, no gate or method changed. Counts only; no article text.

## What was measured

- Cities scored: 106 (the 55 cities labeled first and 51 of the 55 labeled on Dec 11; Genoa, Islamabad, Vancouver and Vilnius wait for coder C). Passing the about-city check: 7 (changsha, ciudad-juarez, lviv, saint-petersburg, san-antonio, tunis, tyumen). Failing: 99.
- About the city: the majority answer of the three coders for each sampled item (`about_city`: yes or no). The gate figure in GATES.md weights language groups by their size, so it differs slightly from the raw shares below.
- Outlet scope, from the panel's own figures for each outlet: **local** if 50% or more of the outlet's located items are in the city (`home_share`), **national** if not but 50% or more are in the city's country (`home_country_share`), **international** otherwise.
- Not measured: what the items that are not about the city are about (national affairs, international news or another city). The coders answered yes or no only, so that split needs a new coding pass and was not done.

## Result

| Sampled items in | Failing cities: items (about the city) | Passing cities: items (about the city) |
| :-- | --: | --: |
| Local outlets | 14,776 (68%) | 1,454 (79%) |
| National outlets | 31,701 (62%) | 1,046 (85%) |
| International outlets | 4,428 (63%) | 238 (97%) |

Panels of the failing cities: 1217 outlets, of which 809 national (66%), 344 local (28%) and 64 international.

Reading:

1. **The location match is the main cause.** In failing cities, even local outlets' items are only 68% about the city, far under 85%. An item enters a city's pull when GDELT places any city-level location inside the city's radius (config/news.yml `city_match`); a passing mention is enough, so many items are about something else.
2. **The panel makes it worse.** Most panel outlets and most sampled items in failing cities are national (31,701 of 50,905 items), and national outlets' items are a little less often about the city (62%). Capitals and economic centres (Beijing 19.9% at the gate, Delhi, Moscow, Shanghai) are hit hardest: national outlets there are based in the city, so their national coverage is placed in it.
3. **Some outlets would pass alone.** Of 851 panel outlets in failing cities with 20 or more sampled items, 85 have 85% or more about the city; they are spread over 38 cities. This is a description, not a proposal: choosing outlets by this figure after seeing it would bias the check.

## The 10 largest failing cities

| City | About the city (gate) | Panel: national / local / international | Sampled items from national outlets (about) | from local outlets (about) | from international outlets (about) |
| :-- | --: | :-- | --: | --: | --: |
| Shanghai | 40.6% | 12 / 3 / 0 | 399 (40%) | 83 (39%) | – |
| Beijing | 19.9% | 13 / 2 / 0 | 792 (18%) | 50 (16%) | – |
| Guangzhou | 57.6% | 2 / 1 / 0 | 355 (69%) | 41 (22%) | – |
| Lagos | 54.6% | 13 / 2 / 0 | 256 (61%) | 45 (67%) | – |
| Istanbul | 71.8% | 15 / 0 / 0 | 316 (70%) | – | – |
| Mumbai | 57.7% | 9 / 6 / 0 | 461 (64%) | 333 (51%) | – |
| São Paulo | 47.7% | 14 / 1 / 0 | 281 (51%) | 23 (74%) | – |
| Delhi | 31.9% | 14 / 1 / 0 | 1,076 (42%) | 19 (26%) | – |
| Moscow | 35.6% | 7 / 8 / 0 | 353 (24%) | 138 (50%) | – |
| Dhaka | 63.1% | 7 / 0 / 0 | 525 (68%) | – | – |

## What this does not settle

- Whether the off-city items are national, international or about another city (needs coding).
- Whether a tighter location rule (for example, the city named in the headline or opening) would pass more cities. That is a method change for a later decision, to be fixed before looking at any city's result.

Reproduce: `news score` writes `scores_all.json`; the counts above come from the validation sample, the three coders' `about_city` answers and `work/news/panels.json` (`home_share`, `home_country_share`).
