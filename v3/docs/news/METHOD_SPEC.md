# News method spec

The target design for how news articles are selected, labeled, checked and turned into a city's
news line. Cayden wrote it on 2026-12-13 after reviewing `METHOD.md`, both prompts, `news.yml`
and both pilots (1:24 PM ET), and changed it the same day: section D at 1:31 PM ET (no human coding), the draw Jev reads at 1:37 PM, and the rule for choosing the draw's size at 1:40 PM.
It was committed before any result of the new design existed. The decisions that apply it, and
the lines fixed before any result, are in `v3/docs/DECISIONS.md` under "News method spec
(2026-12-13)" and in `v3/pipeline/config/news_spec.yml`.

`METHOD.md` describes the method as it runs today and stays true for the launch: the launch
pages describe today's method. Nothing in this spec changes a published figure until the new
method is run for every city and Cayden says so.

The spec below is the 1:24 PM text with Cayden's later changes applied. Where the change
replaced words, the replaced words are listed under "Changes from the first text", and the first
text is kept whole at the end.

## Findings

1. No human ever checks a label. The reference is the majority of three AI coders. Published work on AI annotation says this is the first thing a reviewer attacks (Pangakis et al. 2023; Egami et al., NeurIPS 2023; "LLM hacking", arXiv 2509.08825, found ~31% wrong conclusions with uncorrected AI labels, and ~100 human labels cut false positives to ~10%).
2. The coders read ~90 words (headline, summary, opening), not the article, so they can't be Jev's reference for about-the-city.
3. Selection is by GDELT mention. Precision is the known problem; recall (city articles GDELT never geotagged) is unmeasured.
4. D1 drops ~13% of coder-confirmed city articles. It is a comparison only, never a hard filter.
5. Published shares come straight from AI labels, with no error correction and no interval.
6. Unreadable pages (~27%) are dropped without checking whether they skew.
7. Live pages may differ from what was published.

## Target design

**A Selection.** Local outlets (50%+ of located items in the city) contribute every article, geotagged or not; national outlets contribute articles GDELT places anywhere in the city; dedupe per URL and per near-identical headline within a publisher-week. Panel rules unchanged.

**A2 The draw Jev reads (added 1:37 PM).** The full rebuild should not have Jev read every article. A seeded random draw of up to 400 articles per city per month, split evenly across the outlets present that month (today's draw is up to 1,000). Jev reads the draw; the panel sample is drawn from it. The size is fixed by the draw-size test below, not assumed.

**A3 The volume gate, restated (1:37 PM).** The volume gate (median 300 items a month) is counted in estimated kept articles in the full pile (counts × Jev's kept share), not in the size of the draw.

**A4 Choosing the draw size (1:40 PM).** On today's stored labels, after removing about a third of items to stand in for the about-the-city filter, pick the smallest draw per city-month (from 1,000, 800, 600, 400) that passes all three:
(a) Year-over-year change: the 95% interval on the change in a 12-month share is narrow enough that a 1-point change in a 5% issue would be called a change. Reported per city-issue, not only on average.
(b) Steady-outlets check: no city-issue flips its pass or fail against the 1,000 draw.
(c) No published 12-month reading moves by more than its own interval against the 1,000 draw.
Also report what each size does to the monthly news series used in the alignment test (how much of the monthly variation is sampling noise), and give the recommended size, Jev's cost and the fetch days at that size. The rule was fixed in DECISIONS.md before the test ran.

**B Text.** Live page if its date matches publication, else the Archive snapshot nearest publication; record which; robots.txt and crawl delays; text stays in the private bucket, never published; log readability by outlet, month and headline category.

**C Jev.** Up to 1,000 words; about the city (mainly / partly / not), category (13, codebook unchanged), tone, with probabilities. Only "mainly" builds the line; "partly" is a sensitivity check.

**D Reference labels from a three-company model panel (changed 1:31 PM; no human coding).**

1. Reference ("gold") labels come from a panel of the strongest available model from each of three companies, each reading the full article (up to 1,000 words): Fable 5.2 at Extra, the strongest Gemini model available, and the strongest OpenAI model available. Check which are on our keys and what they cost; Cayden named Astra 6.3 and Gemini Neon. The reference is the majority; items with no majority get "unclear" and are reported, not forced.
2. Jev is scored against that panel, and so are the headline labeler and the old 90-word coders. Bias-corrected shares (section E) use the panel as the reference.
3. Add the one non-AI check we already have: publishers' own section paths (crime, metro/local, business, property, transport, health, education, environment). For items whose address names a section, report how often the panel and Jev agree with the section, for category and for about-the-city (metro/local sections). This is the external anchor, so report it per city-language.
4. Measure how often the three panel models agree with each other per field. Where two models from different companies disagree often on a field, that field is not trusted in that city-language.
5. The Limits and Methods pages must say plainly that the checks are done by three AI models from three companies reading the full articles, checked against publishers' own sections, and not by people.
6. Price the panel for the 10 pilot cities (about 300 items per city-language) and tell Cayden the cost and which credit it comes from before spending.

**E Estimation.** Bias-corrected monthly shares (prediction-powered inference or DSL) using Jev on every article in the draw plus the panel's reference sample, with confidence intervals; a line shows only where the interval is narrow enough, threshold fixed in gates.yml before results.

**F Checks.** About-the-city = Jev precision and recall vs the panel's reference, both 0.85+, per city-language (replaces "85% of the pile"); dropped-items check vs the panel's reference plus the topic-mix line (0.10 total, 5 points per issue); count checks on kept items (the volume gate counted as in A3); category kappa 0.61+ vs the panel's reference; unreadable pages reweighted within outlet-month, and the city doesn't publish if the shift exceeds a line fixed in advance.

**G Robustness.** A second model on 2,000 items per pilot city; report cities whose reading changes; every configuration tried is reported; public audit sample gains the panel's labels.

## Do now

1. Running Jev pilot: keep D1 as comparison only; add a recall arm (up to 500 non-geotagged articles per city from local outlets: how many does Jev call mainly about the city). Stay within the $4.50 approved.
2. Price the model panel for the 10 pilot cities (about 300 items per city-language), with the models our keys reach, the cost and which credit pays. Spend nothing until Cayden says go. (Replaces the human coding tool, which is not built.)
3. Re-score the pilot against the panel's reference once it exists, with bias-corrected shares and intervals.
4. (1:37 and 1:40 PM) Run the free draw-size test of A4 on today's stored headline labels, no model calls, and restate the volume gate as in A3.

Launch work stays first and is not affected.

## Page wording, drafted now, used when this method publishes

Point 5 of section D. The launch pages describe today's method and are not changed by this spec.
When the new method replaces it, the Limits and Methods pages carry these lines (or plainer ones
that say the same):

- **Limits.** "No person checked these labels. Each article in the check sample was read in full
  (up to 1,000 words) by three AI models from three different companies, and the label they
  agreed on is the reference. Where two of them often disagree on a question in a city and
  language, that question is not used there. Where an article's web address names a section
  (crime, local news, business, property, transport, health, education, environment), we also
  compare the labels with the section the publisher filed it under. That is the only check that
  does not come from a model."
- **Methods.** "How we check the labels: three AI models from three companies (named, with
  versions, in the technical methods) each read the full article and answer three questions: is
  it mainly about the city, partly, or not; which of 13 problems it describes; and its tone. The
  answer at least two of them give is the reference; an article where all three differ is marked
  unclear and counted, not forced. The labeler that reads every article is scored against that
  reference, and the shares on the site are corrected for its measured errors, with an interval.
  A line is drawn only where the interval is narrow enough. The checks are done by AI models
  and publishers' own sections, not by people."

## Changes from the first text

- Section D was replaced. It read: "D Human gold (new, required): two humans per item,
  adjudicated, full article; stratified random sample per city-language, at least 100 items in the
  pilot; report Krippendorff's alpha per field; score Jev, the headline labeler and the three AI
  coders against it."
- E: "plus the gold sample" now reads "plus the panel's reference sample".
- F: "vs human gold" (three times) now reads "vs the panel's reference".
- G: "gains the human labels" now reads "gains the panel's labels".
- Do now 2 (the human coding tool) was replaced by pricing the panel. Do now 3: "against human
  gold" now reads "against the panel's reference".
- 1:37 PM: A2 (the draw Jev reads) and A3 (the volume gate in kept articles) were added; E's "Jev on every article" now reads "Jev on every article in the draw"; F's count checks point to A3; Do now 4 was added.
- 1:40 PM: A4 (how the draw size is chosen) replaced the first draw-size test Cayden described at 1:37 PM (draws of 1,000, 600, 400 and 200, interval width, fails and the largest shift), before that test was run.
- Finding 1 is unchanged. It is still true: no person checks a label. The panel reads the full
  article with stronger models than the 90-word coders, and publishers' sections are the
  external anchor, but neither is a person, and the pages say so (D5).

## First text (1:24 PM), kept for the record

FINDINGS
1. No human ever checks a label. The reference is the majority of three AI coders. Published work on AI annotation says this is the first thing a reviewer attacks (Pangakis et al. 2023; Egami et al., NeurIPS 2023; "LLM hacking", arXiv 2509.08825, found ~31% wrong conclusions with uncorrected AI labels, and ~100 human labels cut false positives to ~10%).
2. The coders read ~90 words (headline, summary, opening), not the article, so they can't be Jev's reference for about-the-city.
3. Selection is by GDELT mention. Precision is the known problem; recall (city articles GDELT never geotagged) is unmeasured.
4. D1 drops ~13% of coder-confirmed city articles. It is a comparison only, never a hard filter.
5. Published shares come straight from AI labels, with no error correction and no interval.
6. Unreadable pages (~27%) are dropped without checking whether they skew.
7. Live pages may differ from what was published.

TARGET DESIGN
A Selection: local outlets (50%+ of located items in the city) contribute every article, geotagged or not; national outlets contribute articles GDELT places anywhere in the city; dedupe per URL and per near-identical headline within a publisher-week. Panel rules unchanged.
B Text: live page if its date matches publication, else the Archive snapshot nearest publication; record which; robots.txt and crawl delays; text stays in the private bucket, never published; log readability by outlet, month and headline category.
C Jev: up to 1,000 words; about the city (mainly / partly / not), category (13, codebook unchanged), tone, with probabilities. Only "mainly" builds the line; "partly" is a sensitivity check.
D Human gold (new, required): two humans per item, adjudicated, full article; stratified random sample per city-language, at least 100 items in the pilot; report Krippendorff's alpha per field; score Jev, the headline labeler and the three AI coders against it.
E Estimation: bias-corrected monthly shares (prediction-powered inference or DSL) using Jev on every article plus the gold sample, with confidence intervals; a line shows only where the interval is narrow enough, threshold fixed in gates.yml before results.
F Checks: about-the-city = Jev precision and recall vs human gold, both 0.85+, per city-language (replaces "85% of the pile"); dropped-items check vs gold plus the topic-mix line (0.10 total, 5 points per issue); count checks on kept items; category kappa 0.61+ vs human gold; unreadable pages reweighted within outlet-month, and the city doesn't publish if the shift exceeds a line fixed in advance.
G Robustness: a second model on 2,000 items per pilot city; report cities whose reading changes; every configuration tried is reported; public audit sample gains the human labels.

DO NOW
1. Running Jev pilot: keep D1 as comparison only; add a recall arm (up to 500 non-geotagged articles per city from local outlets: how many does Jev call mainly about the city). Stay within the $4.50 approved.
2. Build the human coding tool, ready but not sent to anyone: a private page or sheet listing article links with three fields and a short guide from the codebook, two coders per item, blind to each other and to AI labels; the sample draw for the 10 pilot cities, English first.
3. Re-score the pilot against human gold once it exists, with bias-corrected shares and intervals.
Who codes is Cayden's call; I'm asking him now.
