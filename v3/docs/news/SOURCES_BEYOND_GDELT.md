# News sources beyond GDELT (free study, 2026-12-13)

Report only. No money spent, no model called, nothing in the pipeline changed. The plan, and every rule added while counting, were committed in `v3/docs/DECISIONS.md` ("News sources beyond GDELT: a free study") before the counts they govern were read. Per-city counts are in [`sources_beyond_gdelt.csv`](sources_beyond_gdelt.csv); the by-name review of outlets is in [`sources_beyond_gdelt_review.csv`](sources_beyond_gdelt_review.csv). Both hold site names and counts only, never article text or titles.

## Result

**More outlets help the count checks, but CC-News is fading and cannot carry recent months.**

- Of the 55 cities with official and search figures, 28 fail a news count check today (3 outlets present every month, median 300 items a month). On the reviewed outlet list, **13 of the 28 would clear both count lines** with GDELT's local outlets and CC-News together, over January 2020 to April 2026. GDELT alone gets 5 of them, once it counts the local outlets today's panel rule leaves out. CC-News alone gets 1 (Milwaukee). On the rule as written, without the review, the figures are 15, 6 and 6.
- **CC-News is losing the outlets that matter.** Of the 374 outlets on today's panels in these cities, 309 appear in CC-News in 2020, 290 in 2023, 205 in 2024, 178 in 2025 and 118 in January to March 2026. Large publishers drop out after 2023: the New York Times' New York section, BBC London, the South China Morning Post's Hong Kong section, the Austin American-Statesman, the Milwaukee Journal Sentinel and the Hamburger Abendblatt have no articles from October 2024 on, apart from one Statesman article in January 2025. The corpus as a whole fell from 208.6 million articles in 2022 to 120.1 million in 2025 and about 8 million a month in 2026.
- So CC-News mostly fills 2020 to 2023. **In 4 of the 13 lifted cities (Albuquerque, Austin, Nashville, Oklahoma City) the median is still under 300 items a month from January 2025 to April 2026**, even with both sources. The window passes only because its median sits in the earlier, fuller years.
- **Text already held.** CC-News holds the page for 38% of 37,471 sampled panel items in the 27 cities that have coded items (14,404 matched by address). Weighted to each city's mix of issues, the median city is 37%, from 18% (Hong Kong) to 72% (Dallas). By year it falls from 44% to 50% in 2020 to 2023, to 25% in 2024, 20% in 2025 and 13% in 2026. Of the pages our own fetch could not read, CC-News holds 2,509 of 5,680 (44%). 99% of the matched pages have at least 500 characters of text.
- **Media Cloud** could not be counted: its API answers 401 without an account, and an account needs Cayden's password and email.
- **Sitemaps** of 46 local outlets in 26 thin cities: 7 have dated archives covering 2020 to 2026, five Gannett papers answer our agent with HTTP 402 (Payment Required), and six refuse cloud requests with 403.

Reading for the rebuild: CC-News is worth using as free full text for 2020 to 2023 items (it cuts fetching and recovers almost half the unreadable pages), and as a way to find more local outlets. It is not a way to keep thin cities alive from 2024 on. Five of the 13 lifted cities pass on GDELT outlets we already have but the panel rule drops, which needs no new source at all.

## Thin cities, side by side

Reviewed outlet list (line B). Each cell is outlets counted · fewest outlets present in a month · median items a month, over the 76 months from January 2020 to April 2026. "Today" is the published panel on the same window. Items are capped per outlet as the pipeline's draw caps them; CC-News articles count as articles × the share of that outlet's articles naming the city. The last column is the combined median from January 2025 to April 2026.

| City | Today (panel) | GDELT local | CC-News | Together | Passes | 2025-01 to 2026-04 median |
| :-- | --: | --: | --: | --: | :-: | --: |
| Albuquerque | 0 · 0 · 0 | 6 · 3 · 211 | 4 · 0 · 315 | 6 · 4 · 382 | yes | 94 |
| Austin | 3 · 2 · 161 | 7 · 4 · 184 | 6 · 0 · 309 | 7 · 5 · 322 | yes | 141 |
| Baltimore | 0 · 0 · 0 | 7 · 4 · 382 | 9 · 1 · 386 | 9 · 6 · 552 | yes | 470 |
| Charlotte | 0 · 0 · 0 | 5 · 2 · 102 | 6 · 1 · 605 | 7 · 4 · 572 | yes | 319 |
| Columbus | 3 · 2 · 364 | 10 · 4 · 355 | 9 · 1 · 418 | 10 · 5 · 468 | yes | 392 |
| Hamburg | 0 · 0 · 0 | 4 · 2 · 511 | 5 · 1 · 639 | 6 · 4 · 551 | yes | 372 |
| Las Vegas | 4 · 1 · 118 | 9 · 4 · 146 | 9 · 1 · 560 | 10 · 5 · 573 | yes | 412 |
| Milwaukee | 5 · 4 · 258 | 15 · 8 · 366 | 11 · 5 · 639 | 15 · 10 · 628 | yes | 559 |
| Nashville | 3 · 2 · 114 | 8 · 4 · 224 | 9 · 1 · 472 | 9 · 4 · 612 | yes | 252 |
| Oklahoma City | 4 · 2 · 316 | 12 · 6 · 329 | 11 · 0 · 344 | 12 · 6 · 478 | yes | 298 |
| Seattle | 5 · 3 · 193 | 15 · 8 · 329 | 12 · 2 · 366 | 15 · 8 · 460 | yes | 413 |
| Tucson | 0 · 0 · 0 | 4 · 3 · 176 | 4 · 1 · 516 | 4 · 3 · 522 | yes | 340 |
| İzmir | 3 · 1 · 632 | 3 · 1 · 632 | 2 · 0 · 644 | 3 · 3 · 738 | yes | 754 |
| Ankara | 0 · 0 · 0 | 1 · 0 · 258 | 0 · 0 · 0 | 1 · 0 · 258 | rule only | 492 |
| Jacksonville | 0 · 0 · 0 | 4 · 2 · 158 | 4 · 0 · 433 | 4 · 2 · 499 | rule only | 55 |
| Adana | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | no | 0 |
| Antalya | 0 · 0 · 0 | 1 · 0 · 194 | 1 · 0 · 0 | 1 · 0 · 194 | no | 202 |
| Bursa | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | no | 0 |
| Diyarbakır | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | 0 · 0 · 0 | no | 0 |
| El Paso | 0 · 0 · 0 | 4 · 1 · 98 | 4 · 0 · 453 | 5 · 1 · 426 | no | 30 |
| Erzurum | 0 · 0 · 0 | 1 · 1 · 220 | 0 · 0 · 0 | 1 · 1 · 220 | no | 238 |
| Fort Worth | 0 · 0 · 0 | 3 · 1 · 40 | 3 · 0 · 44 | 3 · 2 · 59 | no | 58 |
| Fresno | 0 · 0 · 0 | 1 · 0 · 40 | 1 · 0 · 274 | 1 · 1 · 274 | no | 58 |
| Kayseri | 0 · 0 · 0 | 1 · 0 · 218 | 1 · 0 · 572 | 2 · 1 · 686 | no | 797 |
| Konya | 3 · 1 · 998 | 4 · 1 · 750 | 3 · 0 · 26 | 5 · 2 · 601 | no | 606 |
| Memphis | 0 · 0 · 0 | 4 · 1 · 59 | 4 · 0 · 500 | 4 · 1 · 500 | no | 28 |
| Oslo | 3 · 2 · 80 | 4 · 2 · 106 | 2 · 0 · 39 | 4 · 2 · 116 | no | 89 |
| San Jose | 0 · 0 · 0 | 2 · 1 · 10 | 2 · 0 · 20 | 2 · 1 · 26 | no | 18 |

The GDELT-only lift (Baltimore, Columbus, Milwaukee, Oklahoma City, Seattle) comes from outlets the panel's volume rule leaves out today (at least 20 located items in at least half the months). For those outlets the counts are GDELT's located counts before the pipeline's own filter, so they are upper bounds. Ankara and Jacksonville pass only on the rule as written: the review took out Ankara's national titles, wire agency and aggregators, and a namesake site in Jacksonville, Illinois.

## What each source is, and what we could reach

**CC-News, through the Infini-News corpus.** Common Crawl's news crawl, extracted by the University of Graz into one row per article with body text, publish date and language. Release v2 on Hugging Face (`ruggsea/infini-news-corpus`, commit `7f8fe13b`) holds 1,372,589,195 articles from about 135,000 sites, in parquet files partitioned by *crawl* month, August 2016 to April 2026. We read it without a key, column by column (site, address, publish date, text length), at about 0.1 seconds a file. All 41,821 files for 2020-01 to 2026-04 (1,073,228,618 rows) were read for the counts; 152 of them (two a month) were read in full text to find local outlets and to estimate how often each outlet names its city.

**The Infini-News search API** (`infini-news.uni-graz.at/api/v2`). Its robots.txt disallows `/api/` for every agent, and its `llms.txt` sends automated clients to that file, so we sent it no requests. Nothing here needs it: the corpus files hold the same articles.

**Media Cloud.** Its directory and search API answer HTTP 401 without an account, and its terms require one. From its public pages: the search index holds "200 million+ stories" gathered from RSS feeds and Google News sitemaps; each source records a country and, optionally, a state or province, but no city; each source shows a first-story date and stories per week; the free tier allows about 4,000 API requests a week; story text is never released. It could list candidate outlets by state and give story addresses and counts from whenever it started reading each one. Whether that reaches back to January 2020 for a given outlet can only be seen with an account.

**Outlets' own sitemaps.** Read live with the pipeline's robots.txt reader and agent, one request a second per site, at most 40 sitemap files per outlet, for up to two reviewed local outlets in each thin city.

- Archive covering 2020 to 2026 in what we read: 7. Four have dated sitemap files reaching back to 2010 (Austin American-Statesman, News 9 Oklahoma City, Yeni Asır and Haber Ekspres in İzmir); three list articles across the whole window in the files read (KROD El Paso, Urban Milwaukee, NM Political Report). Fox 13 Seattle starts in June 2020.
- Dated entries for only part of the window in the files we read, mostly recent: 22 (one, Fort Worth Business Press, only 2013 to 2014). Reading more files per outlet might reach further back.
- Refused our agent: 11. HTTP 402 Payment Required from five Gannett papers (Columbus Dispatch, Florida Times-Union, Commercial Appeal, Milwaukee Journal Sentinel, Tennessean); HTTP 403 on the sitemap from the El Paso Times, Kayseri Gündem, Yeni Meram and the Journal Record; HTTP 403 on robots.txt itself from the Jacksonville Daily Record and Pusula Haber, so nothing else was asked.
- Other: no sitemap at the usual addresses (Erzurum Gazetesi, The Chronicle in Centralia); a 100-second crawl delay, over our 30-second limit (Eye on Annapolis); addresses without dates (Las Vegas Review-Journal); and robots.txt answering 404 at Fort Worth Weekly, where our checker stopped, which is a limit of the checker, not a refusal.

A sitemap gives an outlet's article addresses by month. It does not say which articles are about the city, and the text still has to be fetched, so it only helps an outlet already known to be local.

**Raw CC-NEWS WARC files.** Common Crawl keeps publishing them after the corpus ends: the file lists for April, August and December 2026 exist (about 1 GB per file). Months after April 2026 would have to be extracted by us.

## Terms

- **CC-News / Infini-News.** The derived columns (language, topic, provenance) are CC BY 4.0; the article text stays the publishers' and is redistributed by the Graz team under research exceptions, with users responsible for copyright where they are. Common Crawl's terms of use grant a limited licence and ask users to respect third parties' rights. Publishing addresses, counts and labels, never text, sits inside both. A publisher can ask the Graz team to drop its site from future releases.
- **Media Cloud.** Account required; built for academic, nonprofit and journalistic research, not commercial use; counts and other "Platform Outputs" may be used freely, with attribution recommended; story text is not licensed.
- **Sitemaps.** Public files meant for crawlers; reading them under robots.txt is the normal use. The refusals above are recorded as refusals.

## Limits

- **Crawl date against publish date.** The corpus is filed by crawl month; counts here are by publish month. Of 124,653,594 distinct articles from the target outlets, 94% were published in the month they were crawled, 3.7% earlier, 2.4% have a publish date after the crawl or outside the window, and 22,904 have none. 4.2% of rows were copies of the same address and were counted once.
- **The corpus ends in April 2026, and April is partial** (about 1.8 million rows against about 8 million in other 2026 months). The tables include April; leaving it out changes no city's result.
- **Finding local outlets by naming.** An outlet counts as local when it names the city in at least 25% of sampled articles and names no other city of its country more often. That lets in namesakes (Austin, Minnesota), national and finance sites that name big cities often (New York's rule-line count is inflated this way), and outlets that name a city without being about it. Line B is a by-name review of the 28 thin cities (135 kept, 118 out), done under the 2026-12-12 rule before the CC-News counts for those cities were looked at. It is a judgment; another reviewer could differ on some sites.
- **Naming is not the about-city check.** CC-News articles are counted at each outlet's naming share. The pipeline's own checks (85% about the city, agreement between coders) were not run on any of this and still apply. Passing the count lines does not mean news would publish in a city.
- **Address matching.** Panel items were matched to CC-News by normalized address within the item's publish month and the two crawl months after. Outlets that changed address formats undercount.
- **Not checked:** Media Cloud's coverage; whether CC-News text is the same text our fetch reads for a page; labels on CC-News text; each publisher's own terms.

## Measures added after counting

Two figures were added after the counts were read, to check the result rather than to change it: the combined median from January 2025 to April 2026 (and months under 300 in that span), and the panel-text share by year. Both are reported above as they came out.

## Cost

$0. Hugging Face and Common Crawl reads need no key or account. About 0.4 GB was read from the project's private bucket (panels, coded-item lists and page-fetch status), inside the free egress tier; not checked against billing. No BigQuery query and no model call. Scripts are kept outside the repo so this change stays docs-only, and can be added if the method is adopted.
