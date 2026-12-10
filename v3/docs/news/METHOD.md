# News at scale: method

How v3 measures local news coverage for any city, written for Thread 5. Code is in
`v3/pipeline/src/och_pipeline/news/`, settings in `v3/pipeline/config/news.yml`,
`models.yml`, `news_sections.yml`, `news_section_outlets.yml` and `news_exclude_hosts.txt`.
Gate thresholds are in `gates.yml`.

## 1. Outlet panels, chosen by rule

One BigQuery scan of GDELT's Global Knowledge Graph (January 2020 to the last full month)
reads each item's source and the places GDELT found in it. Each city-level place is matched
to the nearest gazetteer city within that city's radius (10 km plus 8 km per square root of
a million residents, between 15 and 40 km), and counts only if it lies in the city's own
first-level area (GDELT's code for a state or province, such as New York State), so Newark
does not count as New York and Shenzhen does not count as Hong Kong. Three adjustments came
from the first run on 2026-12-07, which found no rule outlets for New York or Hong Kong and
put a Polish and a Spanish paper at the top of London's list:

- Boroughs and districts that the gazetteer lists as cities (Brooklyn, Manhattan, Kowloon)
  are matched as the city they are part of (`news_city_parts.yml`). They get no news of
  their own.
- For city-states (Hong Kong, Singapore, Macau) GDELT often places the name as a country,
  so that entry counts for the city too.
- An outlet is a registrable domain, so `orientaldaily.on.cc` and `hk.on.cc` are one outlet.

That gives, for every outlet, how many of its items name each city and each country.

An outlet joins a city's panel when:

- the city is the outlet's most covered city,
- at least 25% of the outlet's city-tagged items name the city (35% at first; the New York
  Daily News, at 26%, showed that a very large city's own daily also covers its nation),
- at least 30% of its items that name any place name a place in the city's country,
- a site with a country-code address (.pl, .nl, .com.br) is in the city's country,
- it has 20 or more such items in at least half of the window's months (90% at first;
  GDELT stops reading some sites for long runs, and at 90% every strongest local outlet in
  the three test cities was out). A month in which an outlet is not read is missing, not
  zero, and the publishing gate still needs three outlets present in every month,
- it is not an aggregator, wire, press-release, market-data or listings site
  (`news_exclude_hosts.txt`), and
- no larger outlet of the same publisher is already in. Titles of one publisher that share
  a content system carry the same stories, so they count once. The publisher comes from
  the outlet's own home page, which names it in the footer (`news publishers`, results in
  `publishers_detected.csv`), or from a hand list (`news_publishers.yml`).

A panel chosen this way reflects who GDELT reads, not a balanced sample of a city's press.
Hong Kong's rule outlets, for example, include three papers aligned with Beijing
(Hong Kong China News Agency, Hong Kong Commercial Daily, Wen Wei Po) alongside on.cc and
the hand-listed South China Morning Post. Each city's page lists its outlets.

The 15 largest eligible hosts form the panel. Outlets that are one section of a national site
(the New York Times N.Y. region section, BBC London) cannot be seen at host level, so a few
are hand-listed in `news_section_outlets.yml`, seeded from the fall study's outlet list, and
marked as hand-listed in the data.

`panel_candidates.csv` (written by `news panels`) lists every plausible host per city, what
was measured and why it is in or out.

## 2. Items

For the panel outlets: every item in the window, kept when GDELT places it within the city's
radius and inside its first-level area (or names the city-state), dropped when its address is not an article (tag, author and section pages), and
counted once per address. A seeded draw then takes up to 1,000 items per city per month,
split equally across outlets, so one large outlet cannot drown the rest.

Months in which the set of outlets changes are marked in the data. Before a category is
shown, its share is compared with one built only from outlets present in 90% of months; the
category is hidden where the two disagree (`gates.yml`, news.stable_panel).

## 3. Labels

The labeler reads each item's headline words (from its web address) and GDELT's topic tags
and gives one of 13 labels: the nine v3 issues, culture, technology, community (dropped from
the site but kept as labels so the denominator matches the fall study) or not_civic. The
prompt is the fall study's revised prompt, unchanged, and the labeler is the same model, so a
fresh pull can be bridged to the study. Every output line records the model version the API
reported. A model only labels; code counts.

## 4. Validation

Per city and language (languages with fewer than 3,000 labeled items are pooled as "other"):

- A stratified sample of about 300 labeled items, at least 20 per label, spread across
  outlets and years.
- The real headline and opening lines are read from the live page, or the Internet Archive's
  copy. Unreadable pages are replaced by the next candidate with the same label.
- Three coders from three model families label each article blind. The reference label is
  the one at least two gave.
- Kappa, precision and recall compare the labeler with the reference, weighted back to the
  full labeled sample. The coders' agreement with each other is reported as a check on the
  reference.
- A category is shown in a city only at kappa 0.61 or higher in every language there.
- About the city: the share of sampled items that at least two coders did not call "not
  about the city". The gate needs 85%.
- Publishers' own sections: where an address names a section (crime, business, property,
  transport, health, education, environment), the share of those items the labeler put in the
  matching category, over the whole labeled sample.

The public audit sample (`v3/pipeline/inputs/news/audit_sample.csv`) lists up to 100 checked
items per city with their address and every label, so anyone can open the article and flag a
wrong label.

## 5. Gates

`GATES.md` lists every city tried with each news check: three or more outlets present every
month since January 2020, a median of 300 or more labeled items a month, 85% or more of
sampled items about the city, and which categories pass validation.

Until `gates.yml` is frozen, the paid steps run only for Hong Kong, New York and London. The
gates are not moved to let a test city pass; any calibration is written in `gates.yml` with
its reason.

## 6. Running it

Paid steps run on Cayden's Mac, where BigQuery and model keys are set up. Every BigQuery
query gets a dry run, a byte cap of 1.2 times the estimate and a line in
`v3/pipeline/logs/bigquery_costs.csv`. Labeling stops before its budget and refuses to start
without an approved amount. Labeling goes through the batch endpoint at half price; when the
approved amount does not cover every city, whole cities are submitted largest first and the
rest wait for the next run.

```sh
cd v3/pipeline && pip install -e '.[dev,pull]'
python -m och_pipeline news discover
python -m och_pipeline news panels
python -m och_pipeline news extract
python -m och_pipeline news estimate        # stop here and bring the estimate to Cayden
python -m och_pipeline news label --approved-usd N   # submits batch requests
python -m och_pipeline news collect                   # rerun until every batch has ended
python -m och_pipeline news draw
python -m och_pipeline news fetch           # run again until every label has its pages
python -m och_pipeline news code --role coder_a   # then coder_b, coder_c
python -m och_pipeline news score
python -m och_pipeline news build           # aggregates, GATES.md, VALIDATION.md
```

Article-level working files stay in `v3/pipeline/work/news/`, which git ignores.
