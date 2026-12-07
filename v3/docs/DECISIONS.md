# Decisions

Cayden's standing rule (7 December 2026): a thread decides technical, design, data and wording questions itself, writes the decision and its reason here, and keeps going. He is told afterwards.

How to add one: put it under your thread's heading, newest last, as one line with the date, the decision and the reason. If a later decision replaces an earlier one, say so in the new line and leave the old one in place. Decisions Cayden made himself are marked "(Cayden)".

## Thread 4: official data at scale

The method and evidence are in `v3/docs/feasibility/`. This is the list.

- 2026-12-07 · Downloads run in GitHub Actions, triggered by a tag in a commit message (Cayden). Reason: the cloud sandboxes cannot reach statistics sites.
- 2026-12-07 · Adapters in the brief's order: World Bank baseline, United States (BLS, EPA), United Kingdom (ONS through Nomis, OHID), then Eurostat. Reason: the brief's order, and each answered without a key.
- 2026-12-07 · US cities are matched to Census places by name and nearest point within 75 km. Reason: San Francisco's Census interior point is 54 km offshore; 75 km clears it without matching any other city wrongly (tests check the matches).
- 2026-12-07 · Metro-area series (CPI, air quality) are labeled with scope "wider". Reason: they cover suburbs too, and a page must say so.
- 2026-12-07 · Eurostat's release lag is 24 months. Reason: values for 2024 were in the November 2026 release.
- 2026-12-07 · A source counts as licensed only if its terms let a free, non-commercial site show the figures (reuse "open" or "non_commercial"). Reason: the brief's license check, read against what this site is.
- 2026-12-07 · Official gate: `stale_grace_months` 0 to 1, then frozen; kept at 1 (Cayden). Reason: data are refreshed monthly, so a release that lands just after a refresh cannot appear until the next one.
- 2026-12-07 · New York unemployment comes from BLS (series LASCT365100000000003), not data.ny.gov (Cayden). All 608 months the study had are equal; BLS adds October 2026.
- 2026-12-07 · A failing Hong Kong study series is replaced by its DATA.GOV.HK copy where one exists, used under DATA.GOV.HK's terms (Cayden). Where none exists, a permission request is drafted for Cayden to send himself.
- 2026-12-07 · Strings with commas in adapter config are quoted, and a test checks the keys. Reason: an unquoted comma cut "per 10,000" to "per 10" on 56 city pages.
- 2026-12-07 · `baseline.json` cities carry the GeoNames population from the v2 gazetteer, for sizing the globe's lights only. Reason: the front door asked for it; the figure is never printed.
- 2026-12-07 · A refetched study series replaces the study's values only in the official files; the study reproduction keeps reading the study's own rows. Reason: the reproduction tests prove the published study, which must not change.
- 2026-12-07 · Hong Kong crime uses the police's "Police in Figures" data on DATA.GOV.HK (2013 to 2024) and HKDSE uses HKEAA's Table 3d on DATA.GOV.HK (2017 to 2025); both lose their latest year and are hidden as stale until the open copies catch up. Reason: Cayden's rule to use the open copy where one exists; every overlapping year equals the study's.
- 2026-12-07 · New York Education stays on InfoHub (hidden on license). Reason: the NYC Open Data copy stops at the class of 2023, so it would only swap "license" for "stale".
- 2026-12-07 · Downloads now run from the cloud directly (Cayden turned on full network access); the Actions job stays as a backup. A BLS answer saying its daily limit is reached no longer overwrites a stored good answer.
