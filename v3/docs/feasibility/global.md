# Global baseline: World Development Indicators

**Use.** The globe's baseline layer (`v3/data/baseline.json`), so every city holds a real number. Each value covers the whole country and is labeled that way. It is not a city's official voice.

**Source.** World Bank, World Development Indicators, through its API (`api.worldbank.org/v2`). One request per indicator returns every country and year; a second returns the indicator's metadata, including its license. Answers without a key (probe `worldbank_wdi`, `worldbank_metadata`: 200).

| Issue | Indicator | WDI code | Original source | Countries with values | Latest year (US) |
| :-- | :-- | :-- | :-- | --: | :-- |
| Economy | Unemployment rate (modeled ILO estimate) | SL.UEM.TOTL.ZS | ILO | 133 | 2025 |
| Cost of living | Consumer price inflation | FP.CPI.TOTL.ZG | IMF | 129 | 2024 |
| Safety | Intentional homicides per 100,000 | VC.IHR.PSRC.P5 | UNODC | 121 | 2023 |
| Transport | Road traffic deaths per 100,000 | SH.STA.TRAF.P5 | WHO | 131 | 2019 |
| Environment | PM2.5 mean annual exposure | EN.ATM.PM25.MC.M3 | IHME/WHO | 131 | 2023 |
| Health | Life expectancy at birth | SP.DYN.LE00.IN | UN Population Division and national sources | 134 | 2024 |
| Education | Secondary school enrollment (gross) | SE.SEC.ENRR | UNESCO UIS | 131 | 2022 |
| Housing | none | | | | |

**Coverage.** 134 of the 135 countries in the gazetteer. Taiwan is not in WDI, so its five cities have no baseline value.

**License.** CC BY 4.0. The adapter reads `License_Type` from each indicator's metadata and records it; an indicator whose metadata names any other license is not marked republishable. All seven name CC BY 4.0. Attribution: "The World Bank: World Development Indicators".

**Update lag.** WDI is refreshed a few times a year. Values for a year appear 6 months (unemployment, inflation) to 2 or 3 years (homicides, road deaths, air pollution) later. The lag per indicator is in `v3/pipeline/config/official/worldbank.yml`.

**History.** From 1990 (the API goes back to 1960; earlier years add nothing the globe needs).

**What the gate does with it.** Road traffic deaths fail for every country: WHO's latest estimates are years old. Homicide rates fail for about half the countries for the same reason. Housing has no harmonized country series, so the baseline has none.

**Limits.** National values hide large differences between a capital and the rest of a country. Several series are modeled or imputed (the unemployment rate for countries without a recent survey); the caveat travels with each indicator.
