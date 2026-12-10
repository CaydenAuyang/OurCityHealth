# United States

**Cities.** 39 gazetteer entries are in the US. New York City is a study city. Four more (Brooklyn, Queens, Manhattan, the Bronx) are boroughs of New York and are treated as parts of it, not cities (`config/news_city_parts.yml`; until 2026-12-08 they had county series of their own). Of the other 34, 32 are Census places matched by name and nearest point (within 75 km; San Francisco's Census point is offshore, which is why the radius is that wide). Two entries, South Boston and New South Memphis, are neighborhoods and get no city series.

| Issue | Series | Source and route | Area | Frequency | License | Lag used | History used |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| Economy | Unemployment rate, not seasonally adjusted | BLS Local Area Unemployment Statistics, BLS API v2 | the city (Census place) or the borough's county | monthly | public domain | 2 months | 2005 on |
| Cost of living | CPI-U all items less shelter | BLS Consumer Price Index, BLS API v2 | the metro area | monthly or every other month | public domain | 1 or 2 months | 2005 on |
| Housing | CPI-U rent of primary residence | same | the metro area | monthly or every other month | public domain | 1 or 2 months | 2005 on |
| Environment | Median daily Air Quality Index | EPA AirData annual AQI by CBSA files | the metro area | annual | public domain | 5 months | 2000 on |
| Safety | Violent offenses reported in the month | FBI Crime Data Explorer API (api.data.gov key) | the city's police agency (wider for Charlotte and Las Vegas) | monthly | public domain | 2 months | 2015 on |
| Housing | Median gross rent | American Community Survey 1-year, Census API (key) | the city (Census place) or the borough's county | annual, no 2020 | public domain | 9 months | 2005 on |
| Transport | Average one-way commute, minutes (aggregate travel time / workers who commute) | same | same | annual, no 2020 | public domain | 9 months | 2006 on |
| Health | Share of people without health insurance | same | same | annual, no 2020 | public domain | 9 months | 2009 on |

**Coverage.** Unemployment for 31 cities: BLS publishes no city series for Nashville ("Series does not exist"), so Nashville has only air quality. Prices and rents for the 15 cities that lie in one of the 23 metro areas BLS prices (the others have no metro CPI). Air quality for 32. Rent, commuting and health insurance for all 32: rent is the main housing series for the 17 cities outside the CPI metros and the backup for the other 15. Crime for the 32 cities. All of these pass the gate except crime in Chicago, Indianapolis and San Francisco, whose police stopped sending monthly figures to the FBI in 2026 (last months March, February and December 2025), so they fail freshness.

**Routes that did not work.** FRED's download link answered 404 for every local series it was asked for (it does answer for national ones). BLS's bulk files (`download.bls.gov`) answered 403 to an automated request. The BLS API answers without a key, up to 25 series and 10 years a request; the adapter splits its 81 series into batches and windows (12 requests).

**Keys.** The Census API and the FBI Crime Data Explorer (through api.data.gov) need free keys, now issued. The code reads them from `CENSUS_API_KEY`, `DATA_GOV_API_KEY` and `BLS_API_KEY`; they are sent with each request and never stored in a snapshot or a check log (a test looks).

**Police agency rule.** A city's crime series is the FBI's City agency named "<city> Police Department". Four cities are set in config because the name rule misses or misleads: Jacksonville (sheriff's office, consolidated city), Nashville (Metropolitan Police), Charlotte (Charlotte-Mecklenburg, covers more than the city) and Las Vegas (Metropolitan Police, covers more than the city). Months an agency did not report (no value or zero) are left out, never shown as zero.

**Breaks marked.** CPI areas were redrawn from January 2018 (BLS continued the series). Each police agency's move to incident-based reporting (NIBRS) is marked from the month the FBI gives for it (23 of 32 agencies moved after January 2015). The survey's commute questions changed in 2021, when far more people worked from home; that is marked from 2021. LAUS figures are re-benchmarked every year; older months change between vintages, which the revisions record keeps.

**Limits.** Metro-area series cover suburbs too, and each card says so. October 2025 has no LAUS or CPI value: BLS did not collect it during the federal shutdown, so October 2026 has no change from a year earlier.
