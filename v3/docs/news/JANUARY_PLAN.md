# News: January update plan

Written 2026-12-12. This is a plan only. Nothing here has been run and nothing has been spent on it.

The launch build does not wait for any of this. Once it runs, the news shown on the site gets updated. The gates stay frozen: no threshold in `config/gates.yml` or `config/news.yml` changes for any step below.

Standing rule (Cayden, 2026-12-12): every method change is piloted on about 10 cities before it runs everywhere. Both parts below follow it. Each pilot's pass line is written in `v3/docs/DECISIONS.md` before any result is computed.

## Part 1. Location rule D1 for the city match

**What changes.** Today an item counts for a city when GDELT places it within the city's radius. Under D1, an item counts only when the first city-level place in GDELT's reading of the full article is inside the city. The rule text is in DECISIONS.md (2026-12-12, rules D1 and D2). D2 is out: it failed the topic-mix check in 24 cities.

**What the stored-data pilot showed** (PR 52, `pilot_d_summary.md`):
- 16 of 109 coded cities pass all three checks under D1, against 8 with no filter.
- The median D1 city keeps 79% of items and 87% of its about-city items.
- Topic-mix distance has a median of 0.038. Only Changsha fails the second check.
- Kappa and the stable-panel check were not measured. A rerun measures both on its own draw.
- Regenerated on the reviewed panels after the rescore (PR 52, 2026-12-13): 15 of 108 coded cities pass all three checks under D1 (was 16 of 109). They are Boston, Chicago, Dallas, London, Lviv, Melbourne, New York, Phoenix, Saint Petersburg, San Antonio, San Diego, Sarajevo, Singapore, Tunis, Tyumen. Ciudad Juárez now fails the outlet count (2 confirmed-metro outlets in some months), and Valencia (Venezuela) has no outlets left. Indianapolis and Portland pass the first two checks but miss the item count. Boston, Chicago, Dallas, Sarajevo and Singapore have not had their panels reviewed by hand yet. Median topic-mix distance under D1 is now 0.041.

**Before the pilot.**
1. Panels for every pilot city are reviewed under Cayden's rule. An outlet stays only if its newsroom is confirmed inside the city's metro area. Only the 16 cities that publish or passed D1 have been reviewed by hand so far.
2. The pass line goes into DECISIONS.md: the same three checks as the stored-data pilot, plus kappa of 0.61 in every deciding language and the stable-panel check, on the rerun's own draw.

**Pilot: 10 cities.** Lviv, London, New York, San Diego, Tunis and Tyumen (the cities that stood on clean panels first), plus Melbourne, Saint Petersburg, San Antonio and Dallas. Dallas replaces Ciudad Juárez, which fails the outlet count on its reviewed panel, so D1 cannot change its result. Dallas's panel needs the hand review in step 1 before it runs.
- BigQuery: the D1 filter reads the stored `extract_all` table, which still has the full location field. No new GDELT scan is needed. The cost is a share of the ~$2.53 all-cities estimate, under $1, inside January's free tier.
- Relabeling: the draw has to be refilled where D1 drops items below the per-outlet cap. That is roughly a tenth of the all-cities estimate, about $4 of Ultra credit.
- Coders: new validation items only, about $0.30 to $0.50 across the three coders.
- Pass for the pilot: each city's result under D1 matches what the stored-data pilot predicted (pass or fail on each check), and no city that publishes today loses a category without a reason we can name.

**Then everywhere.** All 170 cities with outlets. The estimate is about $2.53 BigQuery (free tier), about $40 relabeling on Ultra credit and about $3 for coders. That sits under the $50 line, but it is still a spend step, so the cost goes to Cayden with the pilot result before it runs.

**Timing.** The Ultra grant renews around January 11. The current grant's ~$8.43 expires that day and covers the pilot. BigQuery's free tier resets January 1. The pilot can run in the first week of January, and the full run after the renewal.

**Also tested in the same 10-city pilot (from the number audit, 2026-12-13).** Each is a method change, so each gets its rule written in DECISIONS.md before any result, and none touches the launch.
- *Floor on stories per outlet-month.* Today a month's share averages outlets equally with no minimum, so an outlet with one story can count as 100% (New York Economy, November 2026: 15.1%, about 2.9% without that one story). Test a floor (for example 10 stories) and pooling, and report which published direction words change. At launch three sentences would change their word under one alternative or both (New York Economy, Lviv Safety, Lviv Housing).
- *Sample coverage per outlet.* The about-the-city weighting drops any outlet with no sampled story and reweights over the rest. San Antonio's sample has none from kens5.com (25% of its stories) and Melbourne's none from four outlets (24%). Test a rule that every outlet above a set share of stories has sampled stories, topping up the sample where pages can be read and reporting the uncovered share where they cannot.
- *Outlets with almost no issue stories.* Seven of Melbourne's 14 outlets are music, arts and sports media with 94% to 99% of stories labeled none of the nine issues. Report how each city's shares move with and without such outlets before deciding whether they stay in panels.

## Part 2. Pilot of labeling with Jev on article text

**Why.** Today's labeler (claude-haiku-5-5) never sees the article. It reads the headline words in the web address plus GDELT's theme tags. The three coders read the real headline and opening lines. Cayden wants the labels built from the article itself, in any language. Jev (TypeSafe's decision model, through AI/ML API as `typesafe/jev`) returns typed answers with probabilities. One request can carry several questions about the same text, so the article is sent once per item.

**Questions per item (one request).**
- `category`: a `choice` over the 13 codebook labels, each option with its codebook line as the description.
- `tone`: a `choice` over negative, neutral, positive.
- `about_city`: a `choice` over yes, no, unclear, with the same definition the coders use.

Option keys are descriptive phrases ("crime and personal safety", not "safety" or "A"). A 2026 paper on typed decision models found they follow the option name more than its definition. The prompt version gets recorded like every other labeling run (BRIEF rule 5).

**Pilot cities (10), picked for language and for known problems.**

| City | Why |
| :-- | :-- |
| New York | Publishes now; English |
| London | Fails about-city at 83.3%; English |
| Hong Kong | Fails about-city at 81.9%; Chinese and English |
| Lviv | Publishes now; Ukrainian |
| Tunis | Publishes now; French and Arabic, small English group |
| Saint Petersburg | Namesake case: does full text separate Russia from Florida? |
| Ciudad Juárez | Spanish; statewide outlets were removed |
| Beijing | Worst about-city share (19.9%) |
| São Paulo | Portuguese; large volume |
| Tokyo | Japanese; checks how CJK text is counted |

**Where the text comes from.**

1. *Live page, else the Internet Archive.* The coders' fetcher already does this for validation items. Measured on its own files (2026-12-12, counts only):
   - 89,884 pages attempted in the all-cities draws, 57,686 readable (64.2%). The test cities: 2,146 attempted, 1,506 readable (70.2%).
   - Of the readable pages, 90% came from the live site and 10% from the Internet Archive.
   - Speed: about 11,000 to 12,000 pages an hour with 24 workers and at most one request per second to any one site. The Dec 11 run took 3 h 54 min for 46,106 pages.
   - The fetcher keeps only the title, the page's summary line and the first ~90 words. Full text needs a small change to keep up to 1,000 words. That text stays on the Mac and never goes in the repo.

   A third of pages can't be read. The pilot reports that share per city, and compares today's labels on readable and unreadable items, with the same topic-mix test as the D1 second check. If the unreadable third is a skewed slice, labels from full text would be skewed too.
2. *GDELT Web News NGrams 3.0* (`gdelt-bq.gdeltv2.webngrams`, from January 2020). It holds every word of each article GDELT read, with a few words of context on each side, so most of an article can be put back together. It covers pages that have since died. The catch is cost: the table is split by day, and one day costs about 34 GB (about $0.21) whatever is selected. The 83-month window would be about $600. It cannot supply text for scattered validation items, because those sit on a few hundred different days per city. Its use in the pilot is narrower: read 12 sampled days (about $2.60, inside the free tier) and measure how often its rebuilt text agrees with the fetched page, and how much of what the fetcher could not read it would fill.

Recommendation: fetched pages are the source. NGrams is the 12-day check only.

**Items in the pilot.**
- Arm A, same input as the coders: the existing validation items in the 10 cities (about 500 a city, already coded by all three coders). Jev reads the headline and opening lines the coders read. This isolates the model.
- Arm B, full text: the same items, with Jev reading up to the first 1,000 words of the article. This isolates the text.
- Arm C, a fresh random draw of 2,000 labeled items a city. Full text, to measure the about-city share and topic mix against today's labels.

That is about 25,000 pages to fetch in total, about 2 to 3 hours at the measured rate. Arm A needs no fetch.

**Cost.** The price given is $0.042 per million input tokens. The output price is not published on the model page; it goes in the cost log once the first call reports it. Answers are short (the docs' example returned 73 output tokens).
- Per item: about 1,000 tokens of codebook and questions, plus up to about 1,400 tokens of article. That is about 2,400 tokens, or about $0.10 per 1,000 items.
- Pilot: about 30,000 requests, about 65 million input tokens, about $2.75 plus output. The cap is $10 for the whole step.
- Per city at full scale, if Jev replaced today's labeler: today's draw is about 50,000 items a city, so about $5 a city plus output, or about $850 for 170 cities. Fetching is the real limit: about 8.4 million pages, which at the measured rate is about 30 days of continuous fetching on the Mac, with a third unreadable. That is not practical. A smaller draw (fewer items per outlet-month, still above the 300-item median gate) would cut both. For example, 10,000 items a city is about 1.7 million pages, roughly 6 days of fetching. The pilot reports what size keeps the checks stable.

Jev needs an AI/ML API account, a key and prepaid credit. That is a payment step for Cayden, so it waits for his word. Nothing else in this pilot spends money.

**How it is validated against the three coders.**
1. Per-issue agreement with the coders' majority: Cohen's kappa of 0.61 or more, the same line as the gate, in every deciding language group. This is reported separately for Arm A and Arm B.
2. About-city: agreement with the coders' majority, and the share Jev calls "yes" against the coders' share, per city.
3. Calibration: whether Jev's 0.8s are right about 80% of the time against the coders' majority (a reliability table and the Brier score).
4. Where Arm B disagrees with the coders and Arm A does not, the full text changed the answer. A sample of those items is read by the other coders' models on full text, to see whether the coders or Jev were wrong. Nobody is described as a human coder.
5. Topic mix (Arm C) against today's labels in the same city: total distance and the largest issue shift. This is reported, not a gate. A large shift means the published news line would move, and that goes to Cayden.

**What counts as a pass.** Jev on full text clears kappa 0.61 in every deciding language in at least 8 of the 10 cities, and its about-city answers agree with the coders' majority at least as well as the coders agree with each other. If it passes, the next step is a costed proposal to Cayden: which draw size, how long the fetch takes, and what it costs. If it fails, today's labeler stays and the report says why.

**Who does what.** The fetch and all model calls run on Cayden's Mac, where the keys are. They run in short resumable steps (one city at a time, progress saved after each batch) because the Mac runs on battery. The cloud thread writes the code, the pass lines and the report.
