# Europe and Turkey: Eurostat city statistics

**Source.** Eurostat's city statistics (the Urban Audit), reported by national statistical offices and harmonized by Eurostat. Five datasets are downloaded whole through Eurostat's API: `urb_clma` (labour market), `urb_clivcon` (living conditions), `urb_cenv` (environment), `urb_ctran` (transport), `urb_ceduc` (education). No key.

**Cities.** 71 gazetteer cities matched (London uses the study series instead): by name within the same country, or through 14 aliases in config where Eurostat uses the local name (Roma, Wien, München and so on). Eurostat covers EU and EFTA cities, UK cities up to 2020, and some Turkish cities. Two gazetteer entries near Leipzig are neighborhoods and are skipped. Where Eurostat reports a "greater city" (Paris, Madrid, Wien and others), the area is labeled that way and its scope is "wider".

| Issue | Indicator | Code |
| :-- | :-- | :-- |
| Economy | Unemployment rate | EC1020I |
| Safety | Number of murders and violent deaths | SA3005V |
| Housing | Average annual rent per square meter | SA1049V |
| Transport | People killed in road accidents per 10,000 | TT1060I |
| Environment | Annual average NO2 (backup: PM10) | EN2026V, EN2027V |
| Education | Early leavers from education and training | TE1039V |

**License.** Eurostat's copyright notice: free re-use with Eurostat named as the source, and modifications stated.

**Update lag.** Values for a year usually arrive within two years (values for 2024 were in the November 2026 release). The lag used is 24 months.

**History.** As far back as 1989 for some cities, with years missing: cities report in different years. Eurostat's own break flags are carried into each series.

**What the gate does with it.** About two thirds of the economy, safety and transport series pass. Every environment series is stale (the newest air quality values are years old), and most education series are too. Health and cost of living have no city series here.

**Limits.** Murders and violent deaths are counts, not rates, and small cities see large swings. Collection differs between countries even where definitions are shared.
