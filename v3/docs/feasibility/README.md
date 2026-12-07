# Official data: feasibility by data family

Thread 4 (official data at scale). Written 2026-12-07. For each family of sources: what it is, which cities it covers, its license, how late it arrives and how much history it has. Each family has its own page; the table below is the summary.

How this was checked: every candidate source was asked one question from GitHub Actions (the cloud sandboxes cannot reach statistics sites). The answers are in [`v3/pipeline/runs/official/probe.json`](../../pipeline/runs/official/probe.json) (status, size and the first characters of each answer; config in `v3/pipeline/config/official/probe.yml`). Licenses were read on each publisher's own terms page; the registry with the clause relied on is [`v3/pipeline/config/official/licenses.yml`](../../pipeline/config/official/licenses.yml).

| Family | Page | Adapter | Cities | Issues | License | Usual lag | History used |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| Global baseline (World Bank WDI) | [global.md](global.md) | built | every country in the gazetteer that WDI covers (134 of 135; not Taiwan) | 7 of 8 (no housing) | CC BY 4.0, read per indicator from WDI metadata | 6 to 36 months | 1990 on |
| United States (BLS, EPA, Census) | [united-states.md](united-states.md) | built | 36 of the 38 US entries beyond New York | economy, cost of living, housing, environment | public domain | 1 to 5 months | 2000 or 2005 on |
| United Kingdom (ONS via Nomis, OHID) | [united-kingdom.md](united-kingdom.md) | built | 5 cities beyond London | economy, health | Open Government Licence | 1 to 12 months | 2004 or 2010 on |
| Europe (Eurostat city statistics) | [europe.md](europe.md) | built | 71 cities (EU, EFTA, UK, Turkey) | economy, safety, housing, transport, environment, education | Eurostat free re-use | about 24 months | as far back as 1989, with gaps |
| The three study cities | [study-cities.md](study-cities.md) | from the study | Hong Kong, New York, London | all 8 | read per publisher; 7 series need permission or unreadable terms | varies | varies |
| Other national offices | [other-countries.md](other-countries.md) | not built | China, India, Japan, Brazil, Mexico and others | none yet | varies | varies | varies |

What the numbers in that table rest on: the coverage table [coverage.md](coverage.md) is written from `v3/data/` by `python -m och_pipeline official coverage`, and a test fails if it drifts from the data.

## What needs a key or a Mac

- **Census Bureau API** (American Community Survey: rents, health insurance, commuting for every US city): answers "Missing Key" without one. The key is free; adding it is a GitHub Actions secret, which BRIEF.md section 8 puts on Cayden's Mac (Thread 9).
- **FBI Crime Data Explorer** (US Safety): works with the public `DEMO_KEY`, which allows about 30 requests an hour. A free api.data.gov key lifts that; same route as the Census key.
- **Japan e-Stat, Korea KOSIS, India data.gov.in**: need a registered key. India refused the connection from GitHub Actions.
- **China NBS, Statistics Canada**: answered 403 (a bot check) from GitHub Actions.

Nothing here needs money.

## Gate

The official gate (BRIEF.md section 5) is calibrated and frozen in `v3/pipeline/config/gates.yml`. One value moved: `stale_grace_months` from 0 to 1, because the data are refreshed monthly and a release that lands just after a refresh cannot appear until the next one. That reason holds whichever cities pass; its effect on the test cities is in the pull request.
