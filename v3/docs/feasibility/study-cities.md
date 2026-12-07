# The three study cities: licenses

The fall 2026 study built official series for Hong Kong, New York and London from 30 sources but recorded no license. Thread 4 read each publisher's terms and recorded them per series in `v3/pipeline/config/official/study_licenses.yml`, with the reason each license applies. The series themselves are unchanged.

| City | Series that fail the license check | Why |
| :-- | :-- | :-- |
| Hong Kong | Safety (reported crime, violent crime) | The Hong Kong Police Force's notice reserves republication to written permission. |
| Hong Kong | Education (HKDSE results; primary schools backup) | HKEAA's terms could not be read; the Education Bureau's notice reserves making material public to written authorization. |
| Hong Kong | Housing backup (public housing waiting time) | The Housing Authority's notice allows only personal or non-commercial download. |
| Hong Kong | Transport backup (MTR delays) | From Legislative Council papers; the terms could not be read. |
| New York | Economy (unemployment, data.ny.gov) and Transport (MTA, data.ny.gov) | The Open NY terms page could not be read. The same unemployment figures are published by BLS in the public domain, so a refetch from BLS would clear this. |
| New York | Education (graduation rates from InfoHub) | InfoHub is on NYC.gov, whose terms reserve all rights. The backup, on NYC Open Data, is open. |

Everything else is open (DATA.GOV.HK terms, NYC Open Data law, public domain, Open Government Licence, TfL's licence) or non-commercial with conditions that a free, non-commercial site meets (Hong Kong Observatory, Environmental Protection Department, London Air Quality Network). Conditions and attribution lines travel in each file's `source.license` and `source.attribution`; Hong Kong Observatory material must be shown with the Observatory's disclaimer, which is for Thread 8.

**Ways to clear them.** Ask the Hong Kong Police Force, Education Bureau and Housing Authority for written permission (Cayden's decision; nothing was sent). Refetch New York unemployment from BLS (Thread 9's refresh can do it).
