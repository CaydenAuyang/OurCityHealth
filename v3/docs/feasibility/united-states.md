# United States

**Cities.** 39 gazetteer entries are in the US. New York City is a study city. Of the other 38, 36 have official series: 32 Census places matched by name and nearest point (within 75 km; San Francisco's Census point is offshore, which is why the radius is that wide), and the four boroughs of New York City (Brooklyn, Queens, Manhattan, the Bronx), which are counties with the same boundary and are matched in config. Two entries, South Boston and New South Memphis, are neighborhoods and get no city series.

| Issue | Series | Source and route | Area | Frequency | License | Lag used | History used |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| Economy | Unemployment rate, not seasonally adjusted | BLS Local Area Unemployment Statistics, BLS API v2 | the city (Census place) or the borough's county | monthly | public domain | 2 months | 2005 on |
| Cost of living | CPI-U all items less shelter | BLS Consumer Price Index, BLS API v2 | the metro area | monthly or every other month | public domain | 1 or 2 months | 2005 on |
| Housing | CPI-U rent of primary residence | same | the metro area | monthly or every other month | public domain | 1 or 2 months | 2005 on |
| Environment | Median daily Air Quality Index | EPA AirData annual AQI by CBSA files | the metro area | annual | public domain | 5 months | 2000 on |

**Coverage.** Unemployment for 35 cities: BLS publishes no city series for Nashville ("Series does not exist"), so Nashville has only air quality. Prices and rents for the 19 cities that lie in one of the 23 metro areas BLS prices (the others have no metro CPI). Air quality for 36. All of them pass the gate.

**Routes that did not work.** FRED's download link answered 404 for every local series it was asked for (it does answer for national ones). BLS's bulk files (`download.bls.gov`) answered 403 to an automated request. The BLS API answers without a key, up to 25 series and 10 years a request; the adapter splits its 81 series into batches and windows (12 requests).

**Needs a key (not built yet).**
- Safety: the FBI Crime Data Explorer has monthly crime rates by police agency since 2015 and answered with the public demo key. Its limit is about 30 requests an hour, so a key is the sound route. The 2021 values are low wherever an agency had not yet moved to the FBI's new reporting system (NIBRS); that is a break to mark.
- Housing (beyond the CPI metros), Health and Transport: the American Community Survey has median rent, the share without health insurance and commute times for every large city each year since 2005, except 2020. The Census API now refuses requests without a key.

**Breaks marked.** CPI areas were redrawn from January 2018 (BLS continued the series). LAUS figures are re-benchmarked every year; older months change between vintages, which the revisions record keeps.

**Limits.** Metro-area series cover suburbs too, and each card says so. October 2025 has no LAUS or CPI value: BLS did not collect it during the federal shutdown, so October 2026 has no change from a year earlier.
