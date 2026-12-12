# Stricter city match: a free test on stored data

> **2026-12-12:** Rules A and B were withdrawn by Cayden as unrepresentative, and rule E was set aside because the labeler never sees the article. The pilot now tests D1 and D2 only, with the second check in `v3/docs/DECISIONS.md` (News, 2026-12-12). Their results below stay on record only.

Written 2026-12-11. Report only: no BigQuery, labeling or coder spend, no change to `config/news.yml` or any gate, nothing published. Counts only; no article text. The two rules were written into `v3/docs/DECISIONS.md` (News, 2026-12-11) and committed before any result was computed.

## What the stored data allows

Stored per item: city, outlet, month, publication date, address (`url`, `akey`), the address's headline words, language, GDELT tone and up to 40 GDELT themes. GDELT's location fields (V2Locations, V2EnhancedLocations: character offsets, location types, mention counts, order of mention) were used inside the BigQuery city filter and not kept. So rules on the first-named location, mention counts or a country-level place ahead of the city cannot be tested without a new BigQuery pull. The two rules tested use the address words:

- **Rule A:** keep an item only when its address words name the city (gazetteer name, or a part listed in `config/news_city_parts.yml`).
- **Rule B:** as A, but an address with no headline words is kept as now.

Method: the city's validation sample is cut to the items the rule keeps, and the existing scoring code (`validation.score`, raked to the kept pool's category and outlet mix, language groups weighted by kept items) gives the about-city share. With no rule this reproduces every city's published about-city figure exactly (109 of 109). The count checks (3 or more outlets every month since 2020-01, a median of 300 or more items a month) are run on the kept items. Hong Kong, London and New York use the test run's items and sample.

## Result

| | Now | Rule A | Rule B |
| :-- | --: | --: | --: |
| Cities at 85% or more about the city (of 106) | 7 | 85 | 49 |
| …of which on fewer than 100 sampled items | 0 | 78 | 30 |
| Cities passing the count checks on the stored items | 106 | 0 | 20 |
| Cities passing both, on the stored items | 7 | 0 | 2 |
| Cities passing the count checks in a rerun (estimate) | 106 | 25 | 57 |
| Cities passing both in a rerun (estimate) | 7 | 24 | 24 |
| …of which on 100 or more sampled items | 7 | 7 | 15 |
| Stored items kept (106 cities) | 100% | 9% | 31% |
| Items in a rerun, against today (estimate) | 100% | 24% | 50% |

Reading:

1. **Both rules make items far more often about the city**, which confirms the diagnosis: the location match, not the coders, is why most cities fail. Under Rule A, 85 of the 106 cities reach 85%.
2. **On the stored items they leave too little volume.** The stored items are a capped draw per outlet and month, so cutting them drops most cities under the 300-items median: no city passes both checks under Rule A, and two (Changsha, Tyumen) under Rule B.
3. **A rerun would refill the draw.** Applying the rule before the per-outlet monthly draw takes more items from each outlet's full monthly pool. Estimated from the stored monthly counts (items after the city filter, each outlet's pass rate on its stored items, the city's cap), 24 cities would pass both checks under either rule. This is an estimate: pass rates on the stored draw stand in for the full pool.
4. **The samples behind the higher shares are small.** Most cities' kept samples are under 100 items, so their shares are uncertain; a rerun would draw full new samples. The kappa check (each category's agreement) was not part of this test, and a city also needs one category at 0.61 or more to publish.
5. **Non-English coverage is undercounted.** The gazetteer has one name per city, so addresses in other scripts or spellings (Москва, 北京, Sankt-Peterburg) do not match. Rule A drops those outlets almost entirely; Rule B keeps their number-only addresses as they are.

## The test cities

| City | Now: about the city, items | Rule A: about (sample), stored kept, rerun count checks | Rule B: about (sample), stored kept, rerun count checks |
| :-- | :-- | :-- | :-- |
| Hong Kong | 81.9%, 64,220 | 99.3% (81), 6%, fail (median 98) | 77.2% (405), 74%, pass (median 791) |
| London | 83.3%, 38,300 | 98.4% (76), 26%, fail (median 225) | 98.0% (95), 29%, fail (median 249) |
| New York City | 94.0%, 42,286 | 100.0% (49), 15%, fail (median 112) | 100.0% (54), 16%, fail (median 117) |

## What a full rerun would cost

A rerun applies the rule in the BigQuery city filter (the address words are already computed there), redraws the sample, labels the new items and validates the cities that pass the count checks. Rates are today's logged ones: BigQuery as billed on 2026-12-08; labeling at cycle 2's $0.0000311 an item; coder A $0.00111, coder B $0.000122 and coder C $0.000499 an item (coder C's logged $0.000430 plus the 16% OpenAI charges above the log).

- **BigQuery.** If the 172-city extract table from 2026-12-08 is still in the dataset, only the city filter, the draw and the monthly counts run again: 0.45 TB, $2.54 at list price, which fits in a month's 1 TB free tier (December's was used on 2026-12-08, so this would be January or later). If the extract has to be pulled again, add 1.43 TB ($8.14): $10.68 at list in all, as on 2026-12-08, of which about 0.88 TB would be over a fresh month's free tier. A rule on GDELT's location offsets or mention counts would need a new extract with V2EnhancedLocations, which is larger; it was not priced.
- **Rule A.** About 1.6 million items in the 109 cities, of which 0.6 million are already labeled: labeling 1.0 million new items, about $31. Validation for the 25 cities expected to pass the count checks, about 10,318 new sample items: coder A $11, coder B $1, coder C $5. Ultra credit needed (labeling and coder A): about $42.
- **Rule B.** About 3.3 million items in the 109 cities, of which 2.1 million are already labeled: labeling 1.2 million new items, about $38. Validation for the 58 cities expected to pass the count checks, about 15,740 new sample items: coder A $17, coder B $2, coder C $8. Ultra credit needed (labeling and coder A): about $56.

Either rule fits in one Ultra cycle: the next $200 grant (expected 2027-01-11) covers about $56 with the $10 margin to spare. This cycle's grant has $8.43 left, which is not enough. Coder C would need about $8 of OpenAI credit and coder B about $2 on Gemini's paid tier.

## Every scored city

About = share of sampled items about the city (sampled items behind it). Kept = share of the city's stored items the rule keeps. Counts = the count checks: on the stored items / in a rerun (estimate).

| City | Now | Rule A: about (n) | A kept | A counts | Rule B: about (n) | B kept | B counts |
| :-- | --: | --: | --: | :-- | --: | --: | :-- |
| Abuja | 53.9% | 93.9% (20) | 5% | fail / fail | 93.9% (20) | 6% | fail / fail |
| Accra | 70.7% | 72.9% (17) | 5% | fail / fail | 70.3% (21) | 15% | fail / fail |
| Algiers | 54.9% | 100.0% (14) | 1% | fail / fail | 70.7% (283) | 18% | fail / fail |
| Almaty | 61.2% | 99.8% (72) | 17% | fail / fail | 79.1% (319) | 34% | fail / pass |
| Amsterdam | 48.0% | 100.0% (69) | 7% | fail / fail | 71.4% (125) | 30% | fail / pass |
| Athens | 65.9% | 58.4% (19) | 0% | fail / fail | 68.2% (41) | 7% | fail / fail |
| Baghdad | 62.1% | – (0) | 0% | fail / fail | 61.8% (298) | 99% | pass / pass |
| Baku | 69.4% | 100.0% (12) | 3% | fail / fail | 73.0% (753) | 55% | pass / pass |
| Bamako | 69.3% | 83.1% (45) | 11% | fail / fail | 80.3% (46) | 12% | fail / fail |
| Barcelona | 78.2% | 92.1% (94) | 17% | fail / pass | 92.4% (113) | 20% | fail / pass |
| Beijing | 19.9% | 57.1% (4) | 0% | fail / fail | 21.1% (769) | 94% | pass / pass |
| Belgrade | 72.2% | 100.0% (1) | 0% | fail / fail | 65.8% (26) | 5% | fail / fail |
| Bengaluru | 70.8% | 99.0% (63) | 7% | fail / fail | 79.1% (94) | 25% | fail / fail |
| Berlin | 75.9% | 98.8% (111) | 26% | fail / pass | 94.3% (162) | 33% | fail / pass |
| Bishkek | 73.2% | 98.9% (50) | 10% | fail / fail | 72.9% (166) | 47% | fail / pass |
| Bogotá | 63.0% | 99.8% (85) | 25% | fail / pass | 93.4% (100) | 29% | fail / pass |
| Boston | 71.2% | 100.0% (48) | 16% | fail / pass | 95.7% (55) | 19% | fail / pass |
| Brasília | 42.4% | 100.0% (12) | 4% | fail / fail | 98.6% (14) | 5% | fail / fail |
| Brussels | 58.0% | 84.9% (63) | 5% | fail / fail | 72.2% (395) | 22% | fail / fail |
| Bucharest | 61.9% | 95.4% (11) | 0% | fail / fail | 32.1% (14) | 8% | fail / fail |
| Budapest | 68.4% | 89.1% (94) | 9% | fail / fail | 86.4% (105) | 11% | fail / fail |
| Cairo | 46.9% | 100.0% (44) | 2% | fail / fail | 44.8% (352) | 94% | pass / pass |
| Caracas | 66.2% | 89.6% (58) | 13% | fail / fail | 79.3% (83) | 21% | fail / pass |
| Changsha | 90.6% | – (0) | 0% | fail / fail | 90.6% (315) | 100% | pass / pass |
| Chennai | 75.4% | 99.5% (96) | 10% | fail / fail | 85.7% (191) | 38% | fail / pass |
| Chicago | 77.7% | 89.2% (91) | 24% | fail / pass | 90.9% (103) | 27% | fail / pass |
| Chisinau | 77.9% | 97.9% (66) | 9% | fail / fail | 55.0% (271) | 34% | fail / pass |
| Ciudad Juárez | 87.1% | 100.0% (38) | 10% | fail / fail | 89.7% (43) | 12% | fail / fail |
| Colombo | 74.2% | 100.0% (26) | 4% | fail / fail | 89.5% (549) | 38% | fail / fail |
| Conakry | 76.1% | 100.0% (73) | 21% | fail / fail | 100.0% (79) | 22% | fail / fail |
| Copenhagen | 66.0% | 100.0% (38) | 1% | fail / fail | 67.1% (50) | 3% | fail / fail |
| Dakar | 78.0% | 97.0% (50) | 14% | fail / fail | 97.4% (57) | 15% | fail / fail |
| Dallas | 74.3% | 89.3% (163) | 34% | fail / pass | 84.6% (179) | 37% | fail / pass |
| Delhi | 31.9% | 85.1% (258) | 15% | fail / pass | 43.3% (415) | 32% | fail / pass |
| Denver | 62.5% | 75.4% (55) | 20% | fail / fail | 74.1% (66) | 21% | fail / fail |
| Detroit | 77.7% | 94.5% (69) | 22% | fail / fail | 94.4% (70) | 22% | fail / fail |
| Dhaka | 63.1% | 81.1% (22) | 7% | fail / fail | 64.5% (268) | 31% | fail / fail |
| Dublin | 66.6% | 100.0% (26) | 13% | fail / pass | 72.4% (87) | 28% | fail / pass |
| Guangzhou | 57.6% | – (0) | 0% | fail / fail | 57.6% (396) | 100% | pass / pass |
| Guayaquil | 72.5% | 100.0% (79) | 26% | fail / pass | 100.0% (82) | 27% | fail / pass |
| Hanoi | 58.3% | 98.7% (37) | 1% | fail / fail | 89.2% (40) | 1% | fail / fail |
| Harare | 56.0% | 93.5% (12) | 4% | fail / fail | 82.4% (12) | 7% | fail / fail |
| Havana | 73.2% | 100.0% (38) | 2% | fail / fail | 81.8% (197) | 21% | fail / fail |
| Helsinki | 56.6% | 96.1% (10) | 0% | fail / fail | 64.8% (443) | 80% | pass / pass |
| Hong Kong | 81.9% | 99.3% (81) | 6% | fail / fail | 77.2% (405) | 74% | pass / pass |
| Houston | 71.1% | 90.4% (92) | 29% | fail / pass | 89.8% (97) | 30% | fail / pass |
| Indianapolis | 84.0% | 100.0% (36) | 13% | fail / fail | 100.0% (38) | 13% | fail / fail |
| Istanbul | 71.8% | 90.6% (27) | 7% | fail / pass | 83.9% (45) | 11% | fail / pass |
| Jakarta | 48.5% | 100.0% (35) | 5% | fail / pass | 100.0% (35) | 5% | fail / pass |
| Jerusalem | 52.8% | 77.8% (29) | 2% | fail / fail | 60.7% (653) | 74% | pass / pass |
| Johannesburg | 63.3% | 100.0% (5) | 3% | fail / fail | 85.8% (41) | 11% | fail / fail |
| Kharkiv | 80.2% | – (0) | 1% | fail / fail | 87.3% (152) | 28% | fail / pass |
| Kuala Lumpur | 68.8% | 100.0% (1) | 0% | fail / fail | 57.8% (221) | 41% | fail / pass |
| Kyiv | 45.9% | 100.0% (2) | 0% | fail / fail | 33.6% (86) | 20% | fail / fail |
| La Paz | 64.1% | 100.0% (33) | 10% | fail / fail | 75.0% (101) | 31% | fail / fail |
| Lagos | 54.6% | 90.3% (64) | 16% | fail / pass | 88.6% (64) | 17% | fail / pass |
| Lima | 67.5% | 95.5% (87) | 15% | fail / fail | 92.2% (95) | 16% | fail / fail |
| Lisbon | 56.8% | 100.0% (47) | 1% | fail / fail | 41.3% (52) | 3% | fail / fail |
| London | 83.3% | 98.4% (76) | 26% | fail / fail | 98.0% (95) | 29% | fail / fail |
| Los Angeles | 42.7% | 100.0% (38) | 4% | fail / fail | 60.1% (59) | 7% | fail / fail |
| Lviv | 85.8% | 100.0% (7) | 3% | fail / fail | 97.9% (92) | 4% | fail / fail |
| Madrid | 47.8% | 84.9% (215) | 22% | fail / pass | 79.5% (271) | 31% | fail / pass |
| Manila | 41.7% | 100.0% (12) | 4% | fail / fail | 94.3% (13) | 14% | fail / fail |
| Melbourne | 83.6% | 100.0% (46) | 10% | fail / fail | 98.0% (73) | 15% | fail / fail |
| Milan | 59.1% | 100.0% (7) | 6% | fail / fail | 76.8% (27) | 13% | fail / pass |
| Montréal | 64.1% | 93.4% (79) | 12% | fail / fail | 91.9% (93) | 14% | fail / pass |
| Moscow | 35.6% | 100.0% (2) | 0% | fail / fail | 36.0% (261) | 72% | pass / pass |
| Mumbai | 57.7% | 93.7% (136) | 17% | fail / pass | 93.4% (139) | 18% | fail / pass |
| Munich | 45.4% | 0.0% (1) | 0% | fail / fail | 22.7% (37) | 6% | fail / fail |
| Nairobi | 74.4% | 93.1% (39) | 9% | fail / fail | 93.6% (41) | 9% | fail / fail |
| New York City | 94.0% | 100.0% (49) | 15% | fail / fail | 100.0% (54) | 16% | fail / fail |
| Palermo | 69.1% | 89.9% (97) | 28% | fail / pass | 90.0% (98) | 29% | fail / pass |
| Paris | 39.0% | 66.8% (63) | 8% | fail / fail | 61.2% (80) | 9% | fail / fail |
| Philadelphia | 75.6% | 91.9% (66) | 21% | fail / pass | 83.1% (76) | 22% | fail / pass |
| Phoenix | 76.5% | 98.7% (85) | 30% | fail / pass | 78.1% (361) | 42% | pass / pass |
| Portland | 74.2% | 96.6% (73) | 21% | fail / fail | 96.6% (74) | 21% | fail / fail |
| Prague | 63.5% | 91.6% (73) | 1% | fail / fail | 95.0% (81) | 12% | fail / fail |
| Puebla | 66.7% | 90.5% (104) | 34% | fail / pass | 90.5% (109) | 35% | fail / pass |
| Riga | 82.8% | 95.6% (70) | 9% | fail / fail | 94.5% (78) | 11% | fail / fail |
| Riyadh | 55.6% | – (0) | 0% | fail / fail | 55.6% (481) | 99% | pass / pass |
| Rome | 37.3% | 93.1% (9) | 0% | fail / fail | 54.8% (10) | 1% | fail / fail |
| Saint Petersburg | 90.2% | – (0) | 0% | fail / fail | 91.5% (345) | 36% | fail / pass |
| Salvador | 60.6% | 100.0% (45) | 16% | fail / fail | 98.9% (50) | 17% | fail / fail |
| San Antonio | 88.6% | 93.7% (139) | 40% | fail / pass | 89.0% (147) | 43% | fail / pass |
| San Diego | 83.7% | 94.2% (102) | 24% | fail / pass | 94.5% (118) | 28% | fail / pass |
| San Francisco | 71.0% | 100.0% (30) | 10% | fail / fail | 85.4% (67) | 18% | fail / fail |
| Sarajevo | 71.9% | 94.9% (48) | 7% | fail / fail | 57.9% (54) | 16% | fail / pass |
| Seoul | 60.7% | 100.0% (8) | 0% | fail / fail | 60.4% (539) | 98% | pass / pass |
| Shanghai | 40.6% | 45.4% (40) | 2% | fail / fail | 41.5% (337) | 94% | pass / pass |
| Sharjah | 26.2% | 93.3% (4) | 1% | fail / fail | 36.0% (326) | 37% | pass / pass |
| Singapore | 80.1% | 90.4% (94) | 13% | fail / pass | 85.9% (536) | 31% | fail / pass |
| Sofia | 70.4% | 100.0% (4) | 1% | fail / fail | 85.2% (16) | 10% | fail / fail |
| Stockholm | 61.2% | 96.7% (54) | 5% | fail / fail | 52.2% (109) | 18% | fail / fail |
| Sydney | 38.1% | 100.0% (19) | 10% | fail / pass | 86.4% (27) | 15% | fail / pass |
| São Paulo | 47.7% | 100.0% (19) | 7% | fail / pass | 91.1% (21) | 8% | fail / pass |
| Taipei | 62.9% | – (0) | 0% | fail / fail | 62.9% (780) | 100% | pass / pass |
| Tehran | 34.8% | 62.1% (23) | 2% | fail / fail | 51.8% (295) | 58% | pass / pass |
| Thiruvananthapuram | 75.9% | 97.5% (17) | 3% | fail / fail | 75.7% (75) | 18% | fail / fail |
| Tokyo | 45.2% | 38.6% (24) | 1% | fail / fail | 44.6% (428) | 93% | pass / pass |
| Toronto | 59.2% | 85.7% (98) | 22% | fail / pass | 88.5% (381) | 29% | fail / pass |
| Tunis | 86.1% | 95.9% (49) | 11% | fail / fail | 86.4% (164) | 21% | fail / fail |
| Tyumen | 88.0% | 100.0% (2) | 1% | fail / fail | 91.6% (131) | 55% | pass / pass |
| Valencia | 82.5% | 99.0% (98) | 15% | fail / fail | 98.0% (133) | 17% | fail / fail |
| Vienna | 63.3% | 88.7% (84) | 1% | fail / fail | 45.1% (117) | 10% | fail / fail |
| Warsaw | 54.9% | 100.0% (1) | 0% | fail / fail | 90.0% (26) | 2% | fail / fail |
| Washington | 19.7% | 98.3% (7) | 1% | fail / fail | 52.2% (87) | 24% | fail / pass |
| Yekaterinburg | 72.1% | 100.0% (1) | 0% | fail / fail | 62.8% (209) | 70% | pass / pass |
| Yerevan | 69.0% | 100.0% (6) | 0% | fail / fail | 72.3% (886) | 92% | pass / pass |
| Zagreb | 64.9% | 100.0% (15) | 4% | fail / fail | 79.3% (18) | 4% | fail / fail |

## Prices for rules D1, D2 and E (2026-12-12, dry runs only, nothing run)

The rules are in `v3/docs/DECISIONS.md` (News, 2026-12-12), written before these prices. BigQuery figures are dry-run bytes at the list price in `config/news.yml` ($6.25 per TiB). December's free terabyte is already used. Model figures come from `logs/model_costs.csv`: the labeler cost $31.05 per million items (395 input and 45 output tokens per item); coders A, B and C together cost $1.64 per thousand items.

**D1 and D2 (where and how often GDELT finds the city).** `och_v3_news.extract_all`, the 8 December extract, still exists and keeps each item's enhanced locations, with an offset per mention. No new GDELT scan is needed.

| Step | Bytes | List USD |
| :-- | --: | --: |
| Test: first place and mention counts for all 8,783,703 sampled items (join `sample_all` to `extract_all`), then compared with the coders' answers on the validation sample | 115.9 GB | 0.66 |
| Rerun: filter and dedupe over `extract_all` | 399.8 GB | 2.27 |
| Rerun: draw from the new articles table (upper bound: today's 38.3 GB) | ≤ 38.3 GB | ≤ 0.22 |
| Rerun: monthly counts | 6.8 GB | 0.04 |

Relabeling for D depends on how many drawn items are new, which only the test shows. If it is like rules A and B (1.0M to 1.2M new items), that's about $31 to $38. Validation for a newly passing city costs about $0.67 (about 410 items).

**E (the labeler asks whether an item is mainly about the city).** The labeler would see the headline words in the address, GDELT's themes in order, the city's name, and the place names GDELT found in the item, in order of first mention with counts. It would not see the article text. Place names are not stored locally, so they come from the same join as the D test.

- Asking only the about-city question of the 8.78M items already labeled: about 400 input and 5 output tokens per item, about $21 per million, so about $185 in all. Per city that's a median of $1.13 (53,701 items), with a range of $0.18 to $1.72. Category labels are kept.
- Each city keeps only its yes items, so volume falls to its yes share. Drawing more items to refill each outlet-month would cost about $1.20 more for the median city, about $200 in all.
- Validation: the 110 cities already coded reuse their three coders' answers on the kept items, so the check costs nothing new there. The 62 uncoded cities cost about $0.67 each, about $42.

**Pilot (revised 2026-12-12: D1 and D2 only).** Run the D test join on the all-cities sample ($0.66) and on the test-city sample ($0.01, 1.8 GB). For each of the 113 coded cities, that gives the 85% check, the second check (dropped about-city share, recall, topic-mix distance) and the volume kept under D1 and D2. No model calls. Total about $0.67 of BigQuery.

**Storage.** `extract_all` is 402.7 GB logical (82.5 GB compressed). Keeping it for a January rerun costs about $8 a month at the logical storage list price. Deleting it would mean re-pulling for $10.68.
