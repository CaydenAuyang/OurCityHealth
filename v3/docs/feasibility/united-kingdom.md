# United Kingdom

**Cities.** Six gazetteer entries: London (a study city), Birmingham, Liverpool, Glasgow, Sheffield and Leeds. Each is matched by name to one local authority in Nomis's own list (Glasgow is "Glasgow City").

| Issue | Series | Source and route | Area | Frequency | License | Lag used | History used |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| Economy (main) | Unemployment rate, aged 16 to 64 | ONS Annual Population Survey, Nomis API dataset NM_17_5 variable 84 | the local authority | quarterly, each a 12-month average | Open Government Licence v3 | 4 months | 2004 on |
| Economy (backup) | Claimant count rate | ONS Claimant Count, Nomis API NM_162_1 | the local authority | monthly | OGL v3 | 1 month | 2010 on |
| Health | Life expectancy at birth, men and women | OHID Fingertips indicator 90366, single years | the local authority | annual | OGL | 12 months | 2001 on |

**Coverage.** Economy for all five. Health for the four English cities; Fingertips covers England only, so Glasgow has none (Scotland's equivalent is from National Records of Scotland, not built).

**Breaks marked.** The Labour Force Survey's response fell from 2020 and ONS reweighted it; marked from March 2020. Universal Credit widened the claimant count between 2013 and 2018; marked.

**Not built yet, all open and keyless.** Police recorded crime by Community Safety Partnership (ONS, quarterly, spreadsheets). Road casualties by local authority (DfT; the collision file is 98 MB). Private rents by local authority (ONS price index of private rents, from 2015). School results by local authority (DfE's Explore Education Statistics API answered). Each is OGL v3.

**Limits.** A local authority is the city's administrative area; Leeds and Sheffield authorities include towns around the core. Survey estimates for one authority have wide margins.
