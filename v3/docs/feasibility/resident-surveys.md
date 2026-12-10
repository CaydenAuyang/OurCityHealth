# Resident surveys as a fourth voice: feasibility

Written 2026-12-09. Feasibility only: nothing here is built, and no data from these surveys is in `v3/data/`. City counts are against `v3/data/cities.json` on `v3` (107 cities: 73 in Europe, 33 in the US, Hong Kong).

## Short answer

- The EU's Quality of Life in European Cities survey (2023 edition, 83 cities) covers **42 of our 107 cities**. One of them is a study city (London). Hong Kong and New York are not covered.
- Every one of our nine issues has at least one matching question.
- License: **CC BY 4.0, commercial reuse allowed**, with credit and a note of changes. The same figures are on Eurostat (table `urb_percep`) under Eurostat's free re-use terms, which we already use (`eurostat-reuse` in `config/official/licenses.yml`).
- There is **no US equivalent**. No public survey asks residents of many US cities the same questions about their own city. The nearest sources are listed at the end. Each covers one or two issues, or is a model rather than residents' answers.

## The EU survey

**What it is.** The survey is run by DG REGIO (the Commission's regional policy department), with fieldwork by Ipsos. The 2023 report calls itself the sixth survey. Eurostat's table holds seven waves: 2004, 2006, 2009, 2012, 2015, 2019 and 2023. The gap between waves is three or four years. I found no announcement of the next edition as of this writing.

**2023 fieldwork.** It ran from 10 January to 29 April 2023, with about 835 target interviews per city. The aggregated file shows 839 to 892 per city. For a simple random sample that would put the margin of error near ±3.4 points on a 50% answer. The answers are weighted, and the evaluation report's design effects for our 42 cities run from 1.02 (Rotterdam) to 1.86 (Palermo) (table 5), which widens it to about ±3.4 to ±4.6 points.

**Area.** The survey uses the Urban Audit "city" or "greater city", defined as a set of local administrative units (LAUs). These are the same city codes our Eurostat official series use (`config/official/eurostat.yml`). For London that means Greater London.

**Breaks a build would have to handle.**

- In 2023 the method moved from telephone only to telephone plus online interviews (evaluation report, section 2.2).
- The 2023 report's list of cities marks 2019 and 2023 as not comparable where LAUs were added or removed. Among our cities that applies to Paris (42 LAUs added, 2 removed, per the evaluation report), Athens, Madrid, Istanbul and Glasgow. The evaluation report also lists LAU changes for Marseille (3 added), Naples (43 removed, 23 added) and Stockholm (1 added), which the city list does not mark; the report allows that where the units are very small.
- Question wording also changed between waves. Earlier waves asked "air pollution is a big problem" (agree/disagree). 2023 asks satisfaction with "the quality of the air".

### Our cities in the 2023 survey (42)

| Country | Cities |
| :-- | :-- |
| Austria | Vienna |
| Belgium | Antwerp, Brussels |
| Bulgaria | Sofia |
| Croatia | Zagreb |
| Czechia | Prague |
| Denmark | Copenhagen |
| Finland | Helsinki |
| France | Marseille, Paris |
| Germany | Berlin, Dortmund, Essen, Hamburg, Leipzig, Munich |
| Greece | Athens |
| Hungary | Budapest |
| Ireland | Dublin |
| Italy | Naples, Palermo, Rome, Turin |
| Latvia | Riga |
| Lithuania | Vilnius |
| Netherlands | Amsterdam, Rotterdam |
| Norway | Oslo |
| Poland | Kraków, Warsaw |
| Portugal | Lisbon |
| Romania | Bucharest |
| Spain | Barcelona, Madrid, Málaga |
| Sweden | Stockholm |
| Türkiye | Ankara, Antalya, Diyarbakır, Istanbul |
| United Kingdom | Glasgow, London |

Most of these have five to seven waves in Eurostat's table. Amsterdam and Rotterdam have two (2019, 2023) under their current codes. London has four (2012 on).

**Six more German cities** are in Eurostat's table but not among the 83: Stuttgart (2015, 2019, 2023), Cologne (2019), and Frankfurt, Dresden, Düsseldorf and Nuremberg (2015, 2019). Stuttgart's 2023 row has the full set of answers. The metadata page I read doesn't say where these rows come from. German cities run a coordinated quality-of-life survey of their own, which is the likely source, but I have not confirmed it.

**Not covered at all (25 of our 73 European cities):** Adana, Birmingham, Bremen, Bursa, Erzurum, Gaziantep, Genoa, Gothenburg, Hanover, İzmir, Kayseri, Konya, Leeds, Liverpool, Łódź, Lyon, Malatya, Milan, Poznań, Seville, Sheffield, Valencia, Van, Wrocław, Zaragoza.

## Questions mapped to our issues (2023 questionnaire)

| Our issue | Survey questions |
| :-- | :-- |
| Safety | Q2_3 feel safe walking alone at night in the city; Q2_4 same, in my neighbourhood; Q8 money or property stolen in the last 12 months; Q9 assaulted or mugged in the last 12 months; Q6_2 public transport is safe |
| Economy | Q2_2 easy to find a good job in my city; Q4_2 satisfaction with my personal job situation |
| Housing | Q2_5 easy to find good housing at a reasonable price |
| Transport | Q1a_1 satisfaction with public transport; Q6_1 to Q6_5 public transport is affordable, safe, easy to get, frequent, reliable; Q5 transport modes used |
| Environment | Q1b_1 quality of the air; Q1b_2 noise level; Q1b_3 cleanliness; Q1a_5 green spaces |
| Health | Q1a_2 satisfaction with health care services, doctors and hospitals; Q15 self-rated health; Q16 and Q17 loneliness |
| Education | Q1a_7 satisfaction with schools and other educational facilities |
| Cost of Living | Q10 difficulty paying bills at the end of the month; Q4_3 satisfaction with household finances; Q6_1 public transport is affordable |
| Governance | Q13_1 to Q13_5 local administration: time to solve a request, clear procedures, reasonable fees, online access, corruption; Q7 confidence in the local police; Q2_6 most people in my city can be trusted |

All nine issues match. Safety, Transport, Environment, Health, Cost of Living and Governance have three or more questions each. Economy has two. Housing and Education have one each.

## What this means for the site (no decision taken)

- **It can't pass the alignment gate as written.** That gate needs 48 matched months and 8 periods (`config/thresholds.yml`). The survey has at most seven points over 19 years, and the 2023 mode change cuts the usable run further. A survey voice could be shown as a level, compared across cities in the same wave. It could not be tested for alignment the way news and search are.
- **The freshness rule would hide it.** The rule (`gates.yml`) counts a series as late one period after its latest value plus the release lag, and the code knows only monthly, quarterly and yearly periods. Read as a yearly series, the 2023 answers (almost four years old now) are already late. A survey voice would need its own period, one wave of three or four years. That is a new reading of a frozen gate, so it is Cayden's call.
- **It would be a Europe-only voice.** It covers 42 of 107 cities, and only one of the three study cities.

## US: nothing equivalent, nearest sources

| Source | What residents are asked | Coverage of our 33 US cities | License |
| :-- | :-- | :-- | :-- |
| American Housing Survey (Census Bureau for HUD) | Core: rating of the home and the neighbourhood, 1 to 10. Crime, schools and public transport were asked only in rotating modules (Neighborhood Quality and Features 2013; Public Transportation 2011 and 2013) | Metro areas (2013 CBSA), not cities. 13 of our cities sit in the 15 metros surveyed every two years, 2015 to 2023 (Boston, Chicago, Dallas, Fort Worth, Detroit, Houston, Los Angeles, New York, Philadelphia, Phoenix, San Francisco, Seattle, Washington). 9 more were surveyed every four years (Denver, Memphis, Milwaukee, Portland, Baltimore, Las Vegas, Oklahoma City, San Antonio, San Jose); Memphis and Portland were cut from the 2023 round for budget reasons. The 2025 round is delayed to 2026 or later | US government work, public domain |
| CDC PLACES | Health and, since the 2024 release, social needs: food and housing insecurity, utility shutoff threats, lack of reliable transport, loneliness | Every Census place, so all 33 cities. But the figures are model estimates built from BRFSS and ACS, not the answers of people in that city. The social-needs measures exist only where the state ran the optional module | Public domain (data.cdc.gov lists the 500 Cities dataset as Public Domain; I did not check each PLACES dataset) |
| National Crime Victimization Survey (BJS) | Whether you were a victim of crime | Pooled 3-year estimates for the 22 largest states, some metros inside them, and modelled metro estimates. A 2015 to 2016 field test (Local-Area Crime Survey) in the 40 largest metros also asked about safety and police, but it was a one-off | Public domain |
| Gallup crime poll | Whether 16 named cities are safe to live in or visit | Asks a national sample about other cities, not residents about their own | Copyright Gallup |

Single-city resident surveys also exist, such as San Francisco's City Survey on data.gov. They differ in questions and timing, so they can't be compared across cities.

## Sources

- DG REGIO, Quality of life in European cities (data, microdata, reports): https://ec.europa.eu/regional_policy/information-sources/maps/quality-of-life_en
- 2023 report (city list, comparability notes, CC BY 4.0 notice on the back of the title page): https://ec.europa.eu/regional_policy/sources/reports/qol2023/2023_quality_life_european_cities_en.pdf
- Aggregated results by city (revised September 2024; the city list and interview counts above): https://ec.europa.eu/regional_policy/sources/reports/qol2023/quality_of_life_european_cities_2023_aggregated_data.xlsx
- Questionnaire: https://ec.europa.eu/regional_policy/sources/reports/qol2023/master_questionnaire_en.pdf
- Evaluation report (fieldwork dates, mode change, LAU changes, design effects in table 5): https://ec.europa.eu/regional_policy/sources/reports/qol2023/evaluation_report.pdf
- Commission legal notice (CC BY 4.0 under Decision 2011/833/EU): https://commission.europa.eu/legal-notice_en
- Eurostat table `urb_percep` (waves per city above): https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/urb_percep
- AHS metro histories 2015 to 2023: https://www.census.gov/content/dam/Census/programs-surveys/ahs/tech-documentation/2015/Metro%20Area%20Histories%202015%20and%20Beyond.pdf
- AHS methodology (2025 delay): https://www.census.gov/programs-surveys/ahs/about/methodology.html
- AHS topical modules 2009 to 2019: https://www.census.gov/content/dam/Census/programs-surveys/ahs/tech-documentation/Topical_Module_History_Report_2009-2019.pdf
- CDC PLACES social-needs measures: https://www.cdc.gov/places/measure-definitions/Health-Related-Social-Needs.html
- BJS subnational estimates: https://bjs.ojp.gov/subnational-estimates-program
- Gallup crime poll topline, October 2026: https://news.gallup.com/file/poll/716861/20261116CitySafety.pdf
