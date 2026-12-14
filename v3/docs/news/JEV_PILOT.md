# Jev pilot: results

Report only. Nothing here is published and no gate moved. Method and pass lines: DECISIONS.md, News, 2026-12-12 (Jev pilot) and 2026-12-13 (Jev pilot changes from Cayden), written before any result. Files: `jev_pilot.json`, `jev_projection.json`.

Cities passing the pilot's line: 0 of 10 (none). Pilot passes at 8: False. Not finished: none.

## Pass line per city (full text, every coded item; D1-kept figures beside it)

| City | Coded | Readable | Passes | Passes on D1-kept only | Robots refused |
| :-- | --: | --: | :-- | :-- | --: |
| new-york | 298 | 239 | fail | fail | 0 |
| london | 583 | 524 | fail | pass | 54 |
| hong-kong | 590 | 470 | fail | fail | 38 |
| lviv | 378 | 223 | fail | fail | 0 |
| tunis | 518 | 296 | fail | fail | 205 |
| saint-petersburg | 294 | 233 | fail | fail | 2 |
| ciudad-juarez | 184 | 138 | fail | fail | 45 |
| beijing | 842 | 722 | fail | fail | 43 |
| sao-paulo | 304 | 282 | fail | fail | 1 |
| tokyo | 589 | 560 | fail | fail | 0 |

## Arms D and R: share Jev calls mainly about the city

| City | D (D1 drops): answered | D: mainly about city | R (not geotagged, local outlets): drawn | R: answered | R: mainly about city |
| :-- | --: | --: | --: | --: | --: |
| new-york | 233 | 85.0% | 500 | 208 | 88.5% |
| london | 440 | 54.5% | 500 | 161 | 41.0% |
| hong-kong | 227 | 41.9% | 500 | 330 | 18.8% |
| lviv | 376 | 29.8% | 500 | 237 | 18.1% |
| tunis | 224 | 21.4% | 500 | 0 | n/a |
| saint-petersburg | 377 | 57.0% | 500 | 368 | 20.1% |
| ciudad-juarez | 277 | 56.3% | 500 | 470 | 44.0% |
| beijing | 328 | 6.4% | 500 | 440 | 2.3% |
| sao-paulo | 449 | 29.2% | 500 | 500 | 3.0% |
| tokyo | 228 | 13.6% | 0 | 0 | n/a |

## Two pipelines side by side

Kept share: of the city's labeled pool, among pages Jev could read (and, after the slash, of all pages). Checks: `news pilot`'s, on coded items read in full text, with the coders' majority (who read about 90 words) as the reference.

| City | Pipeline | Kept share | 85% check | Dropped about-city share | Topic mix (TVD, max issue) | Outlets every month | Median items a month | Count checks |
| :-- | :-- | --: | :-- | --: | :-- | --: | --: | :-- |
| new-york | jev_alone | 91.7% / 40.5% | pass (98.7%) | 68.3% | pass (0.007, 0.002) | 4 | 263.0 | fail |
| new-york | d1_then_jev | 68.0% / 30.0% | pass (100.0%) | 94.2% | fail (0.164, 0.114) | 4 | 195.0 | fail |
| london | jev_alone | 64.7% / 56.8% | pass (100.0%) | 58.6% | fail (0.084, 0.053) | 7 | 318.0 | pass |
| london | d1_then_jev | 50.5% / 44.3% | pass (100.0%) | 70.0% | pass (0.065, 0.033) | 7 | 282.0 | fail |
| hong-kong | jev_alone | 74.2% / 30.3% | pass (99.1%) | 35.8% | pass (0.049, 0.026) | 7 | 415.0 | pass |
| hong-kong | d1_then_jev | 68.6% / 28.1% | pass (99.0%) | 46.2% | pass (0.063, 0.039) | 7 | 407.0 | pass |
| lviv | jev_alone | 78.5% / 55.8% | pass (91.4%) | 47.1% | pass (0.022, 0.015) | 2 | 620.0 | fail |
| lviv | d1_then_jev | 75.2% / 53.5% | pass (92.2%) | 51.8% | pass (0.039, 0.026) | 2 | 614.0 | fail |
| tunis | jev_alone | 46.2% / 29.8% | pass (97.7%) | 71.5% | fail (0.140, 0.086) | 4 | 234.0 | fail |
| tunis | d1_then_jev | 44.1% / 28.4% | pass (97.7%) | 71.9% | fail (0.146, 0.086) | 4 | 227.0 | fail |
| saint-petersburg | jev_alone | 82.1% / 63.0% | pass (96.6%) | 52.7% | pass (0.026, 0.015) | 4 | 600.0 | pass |
| saint-petersburg | d1_then_jev | 74.7% / 57.3% | pass (99.4%) | 57.2% | pass (0.044, 0.024) | 4 | 600.0 | pass |
| ciudad-juarez | jev_alone | 74.5% / 43.1% | pass (100.0%) | 55.7% | pass (0.041, 0.027) | 1 | 304.0 | fail |
| ciudad-juarez | d1_then_jev | 68.5% / 39.6% | pass (100.0%) | 71.8% | fail (0.101, 0.055) | 1 | 294.0 | fail |
| beijing | jev_alone | 21.0% / 14.6% | pass (88.2%) | 7.9% | fail (0.113, 0.084) | 11 | 775.0 | pass |
| beijing | d1_then_jev | 18.9% / 13.2% | pass (87.1%) | 9.3% | fail (0.106, 0.083) | 11 | 768.0 | pass |
| sao-paulo | jev_alone | 41.0% / 36.6% | fail (77.1%) | 20.1% | pass (0.064, 0.025) | 7 | 784.0 | pass |
| sao-paulo | d1_then_jev | 32.4% / 29.0% | fail (79.1%) | 23.0% | pass (0.069, 0.037) | 7 | 769.0 | pass |
| tokyo | jev_alone | 21.8% / 11.2% | fail (74.7%) | 28.4% | fail (0.143, 0.106) | 9 | 475.0 | pass |
| tokyo | d1_then_jev | 18.0% / 9.2% | pass (86.2%) | 29.6% | fail (0.211, 0.148) | 9 | 431.0 | pass |

## Scale: every coded city, once

Inputs: 8400 pages an hour from the cloud (source: typed by hand in fetch_timing.json; no stored record; measured on this run, 96 workers, one request a second per site plus robots.txt crawl delays: 30,825 pages requested in about 3.7 hours of fetching (whole run, slow sites at the end included); 44,100 an hour over 9.5 minutes while about 300 sites were open. The Mac's validation fetch, without robots.txt, ran about 11,800 an hour.), readable share 68.2% of pages whose robots.txt could be read (65.1% of all pages asked), 2596 input tokens a full-text answer at $0.042 a million.

| Pipeline | Cities | Pages to fetch | Fetch days (whole-run rate) | Fetch days (rate while many sites were open) | Readable pages | Jev dollars |
| :-- | --: | --: | --: | --: | --: | --: |
| jev_alone | 107 | 6,182,202 | 30.67 | 5.84 | 4,216,225 | 459.75 |
| d1_then_jev | 107 | 4,831,369 | 23.97 | 4.56 | 3,294,965 | 359.3 |

## Readable against unreadable pages

Pages of arms B, C and D whose site's robots.txt could be read (pages refused by robots.txt count as unreadable): 28,556, readable 68.2%. Outlet mix distance between readable and unreadable pages: 0.811916; topic mix distance (headline labels): 0.079338. Outlets that read nothing (10 or more pages asked): 032-ua, agara-co-jp, baidu-com, brooklyneagle-com, cityam-com, diario-mx, galinfo-com-ua, hket-com, inmediahk-net, mingpao-com, nytimes-nyregion, silive-com, sohu-com, takungpao-com-hk.

| City | Readable share (robots.txt could be read) | Outlet mix distance | Topic mix distance |
| :-- | --: | --: | --: |
| new-york | 48.0% | 0.918688 | 0.089357 |
| london | 89.0% | 0.92284 | 0.246648 |
| hong-kong | 48.3% | 0.826428 | 0.103601 |
| lviv | 69.5% | 0.964733 | 0.128246 |
| tunis | 68.4% | 0.769726 | 0.181457 |
| saint-petersburg | 77.0% | 0.623681 | 0.145699 |
| ciudad-juarez | 59.0% | 0.869108 | 0.068235 |
| beijing | 73.8% | 0.632702 | 0.08578 |
| sao-paulo | 89.8% | 0.682412 | 0.127464 |
| tokyo | 60.2% | 0.696706 | 0.11971 |

## Cloud fetch against the Mac's

Cloud (robots.txt honored, no Internet Archive): 34,080 pages asked, 65.1% readable; 68.2% of the pages whose robots.txt could be read; 72.0% of the pages actually requested (1,731 refused by robots.txt, 1,524 with robots.txt unreachable).

Mac (validation fetch, no robots.txt, Internet Archive copies): 91,872 pages, 64.4% readable, 58.0% from the live site (5,917 Archive copies). Different pages from the cloud's.

Same items, fetched by both: 4,719. Mac 97.2% (80.8% live only), cloud 78.4%. These items were drawn from pages the Mac had read, so the Mac's share here is high by construction.

## How many cities could show news

- jev_alone: 0 to 101 of 107 coded cities could show news (kept share low/mid/high [0.112, 0.3855, 0.6303]; count checks pass at those shares: [50, 93, 101], refilled to the cap per outlet-month as in the city projection; low end times the pilot's pass share 0.0). All three voices: 0 to 20, capped by 40 cities with official and search figures (22 of them coded).
- d1_then_jev: 0 to 100 of 107 coded cities could show news (kept share low/mid/high [0.0922, 0.2948, 0.5732]; count checks pass at those shares: [39, 84, 100], refilled to the cap per outlet-month as in the city projection; low end times the pilot's pass share 0.0). All three voices: 0 to 20, capped by 40 cities with official and search figures (22 of them coded).

## Limits

- The coders read about 90 words, so they are a weak reference for whether a whole article is about the city. No human labels exist yet.
- The count checks are projected from keep rates measured on samples, refilled to the cap as `news pilot` does; they are an estimate, not a draw. The city range applies one kept share to every outlet of a city, so outlets the cloud cannot read at all (New York's main outlet) make it optimistic; the city table above does not have that problem.
- Pages the cloud could not read include sites that refuse cloud addresses; the Mac reads some of them, and the Internet Archive cannot be reached from the cloud.
- Fetch days assume this run's measured rate holds for a larger set of sites; sites with long crawl delays bound the time from below whatever the rate.
