# The three study cities: licenses

The fall 2026 study built official series for Hong Kong, New York and London from 30 sources but recorded no license. Thread 4 read each publisher's terms and recorded them per series in `v3/pipeline/config/official/study_licenses.yml`, with the reason each license applies. Where a series' terms do not let this site show it, an open copy of the same figures replaces it when one exists (`study_refetch.yml`); the comparison with the study's values is in each file's revisions record.

| City | Series | What was done |
| :-- | :-- | :-- |
| Hong Kong | Safety (overall and violent reported crime) | The police website's notice reserves republication to written permission. The police publish the same annual counts on DATA.GOV.HK ("Police in Figures / Crimes", 2013 to 2024); every year in both equals the study's. That copy replaces the study's (`config/official/study_refetch.yml`). It has no 2025 yet, so the series is stale until the police add it. |
| Hong Kong | Education main (HKDSE core subjects at 3322 / 332A or better) | HKEAA's notice requires written permission and bans use with AI tools. HKEAA publishes Table 3d on DATA.GOV.HK for 2017 to 2025; all nine years equal the study's. That copy replaces the study's; 2012 to 2016 are left out. 2026 is not on DATA.GOV.HK, so the series is stale. |
| Hong Kong | Education backup (teacher wastage) | Education Bureau: written authorization needed. Not on DATA.GOV.HK. Permission request drafted. |
| Hong Kong | Housing backup (public housing waiting time) | Housing Authority: written authorisation needed, data included. Not on DATA.GOV.HK. Permission request drafted. |
| Hong Kong | Transport backup (MTR delays) | LegCo research paper (non-commercial reuse if a copy is sent to the LegCo Library) and a Transport and Logistics Bureau reply (written authorization needed). Not on DATA.GOV.HK. Permission request drafted. |
| New York | Economy (unemployment) | Refetched from BLS (public domain): all 608 months equal the study's, and BLS adds October 2026. |
| New York | Transport main (MTA, data.ny.gov) | The Open NY terms, read on 2026-12-07, ask only for lawful use. Shown. |
| New York | Education main (InfoHub graduation rates) | InfoHub is on NYC.gov, whose terms reserve all rights. NYC Open Data has the same results only through the class of 2023, so an open copy would be stale. Still hidden. |

Everything else is open (DATA.GOV.HK terms, NYC Open Data law, public domain, Open Government Licence, TfL's licence) or non-commercial with conditions that a free, non-commercial site meets (Hong Kong Observatory, Environmental Protection Department, London Air Quality Network). Conditions and attribution lines travel in each file's `source.license` and `source.attribution`; Hong Kong Observatory material must be shown with the Observatory's disclaimer, which is for Thread 8.

**Permission requests** for the three Hong Kong backups are drafted for Cayden to send himself; nothing has been sent.
