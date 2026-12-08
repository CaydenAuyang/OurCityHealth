# Decisions

Cayden's standing rule (7 December 2026): a thread decides technical, design, data and wording questions itself, writes the decision and its reason here, and keeps going. He is told afterwards.

How to add one: put it under your thread's heading, newest last, as one line with the date, the decision and the reason. If a later decision replaces an earlier one, say so in the new line and leave the old one in place. Decisions Cayden made himself are marked "(Cayden)".

## Thread 2: design system and city pages

The full reasoning, with test results, is in `DESIGN.md`. This is the list.

- 2026-12-07 · The concept is the city score: nine staves, three voices on each, drawn against each voice's own average since 2015. Reason: official figures, news shares and search shares have no common unit, and a shared axis in real units would need two scales on one chart, which misleads. Cayden signed off the idea. Later the same day he withdrew the sign-off for how the pages look, and an art direction thread is redrawing the city page and the front door (`DESIGN.md` section 14).
- 2026-12-07 · A card's headline uses the same measure as the line on its chart: a 12-month average beside a 12-month-average line, the latest year beside an annual line, the yearly change beside a price index (Cayden). Reason: one month against one month beside a smoothed line can point the other way and looks like a contradiction.
- 2026-12-07 · The typeface is Overpass, self-hosted, with Newsreader for quoted headlines only. Reason: of the faces tried, its tabular figures were the cleanest at small sizes, and self-hosting keeps every request on our own origin.
- 2026-12-07 · The news voice is `#C27D00` on light pages, not the brief's Sodium `#FFB23F`. By night search is `#5B9BF0` and the gap color is `#F0679A`. Reason: Sodium has 1.66:1 contrast as a line on the Daylight background, and the final trio passes the color-vision checks recorded in `DESIGN.md` section 3.
- 2026-12-07 · Charts are SVG written at build time with HTML labels. City and issue pages use no canvas and no WebGL. Reason: the page stays sharp at every width, works without script, and ships under 3 KB of script against a 150 KB limit.
- 2026-12-07 · The build publishes `v3/data/` unchanged under `/data/` and the playhead reads its values from those files. Reason: the trace test cannot check a number a script writes, and copying the series into each page made a city page four times heavier.
- 2026-12-07 · In preview, a voice that fails a check still under calibration is drawn with a "check still open" note. At launch the gates are frozen and every voice that fails one is hidden, with no site change (Cayden). The step is on the launch checklist in the repo's `CLAUDE.md`.
- 2026-12-07 · A voice that fails a check Cayden has already ruled on is not drawn even in preview: a search area wider than a named metro area, and a share of stories about the city under the rule. Reason: those results will not change with calibration, so showing them as "open" would mislead. The list is `decidedChecks` in `v3/site/src/config/site.ts`.
- 2026-12-07 · Credit lines: an issue page shows the source's own credit wording under the headline figure and under Sources with its terms of use. The city page lists each distinct credit line once under the score. Where a source sets no wording, the line is "Source:" and the publisher's name. Reason: several licenses require an acknowledgement where the figure appears, and eight repeated lines on a city page would bury the figures they credit.
- 2026-12-07 · The site reads data contract 1.1 and 1.2. Reason: pull request 7 changes the license field and adds cities with official figures only, and the pages should not break on the day it merges.
- 2026-12-07 · A rate below one is written with two decimal places, and axis labels take as many places as their step needs. Reason: 0.16 against 0.15 read as "0.2, up from 0.2".
- 2026-12-07 · Browser checks run against a plain static server (`v3/site/tests/serve.mjs`), not `astro preview`. Reason: the preview command detaches from the test runner in CI-like shells, so the runner believed the server had died.
- 2026-12-07 · The site study covers fourteen sites, not twelve, and leaves out three Awwwards winners that could not be opened from the capture network. Reason: two extra sites were captured to make up for them, and the notes say which were skipped.

## Art direction: front door, city page and issue page

The full description is in `DESIGN.md` sections 15 to 25. This is the list. The thread was reviewed round by round by a separate reviewer; its scores are in the pull request.

- 2026-12-07 · The front door is the Earth at night, at `/` (Cayden). The two other directions built beside it, one sentence per city and a score that plays, are removed. Reason: he chose it after seeing all three.
- 2026-12-07 · One big moment per page, nothing else moves unless the visitor causes it, no two effects at once, and a first screen holds at most five things (Cayden). Where his list of effects and this budget pull apart, the budget wins.
- 2026-12-07 · How each effect he asked for fits that budget. Liquid pointer reveal: front door, caused by the pointer, pointer devices only. 3D fly-through: the front door's one moment, the fall into a city's light. Drag momentum: front door, caused by the drag. Particle disintegration: the city page's one moment, joined to the fall so they read as one. 3D flip: issue page, caused by a press. Clip path reveals: tied to the scroll position on city and issue pages, never to a clock. A page that assembles itself: not built, because there is no Methods page yet and no other page has room for a second moment.
- 2026-12-07 · The 3D flip is on the issue page, and it is the reading's own text that turns to "How we know", with no box, radius or shadow. Reason: the city page has no cards by Cayden's reset, so a flipping card there would bring back what he removed. He was told.
- 2026-12-07 · City and issue pages are day pages in a cool daylight (`#f3f6fa`), and the film grain is gone (Cayden asked for the cool paper). The front door is night. Reason: falling from night into the page reads as dawn, and warm cream paper with a high-contrast serif is the most common look of generated pages.
- 2026-12-07 · The arrival is one moment with the fall: the fall ends in the city's light, the city page opens on the same light, and the light breaks into points that settle onto the head's lines. The lines are shown once. Reason: the reviewer found the earlier arrival drew the lines twice and passed through a dark frame.
- 2026-12-08 · WebGL starts only after first paint, on the front door and for the arrival. Reason: the repaired test showed both asked for a context a few milliseconds before first paint.
- 2026-12-07 · A closed stave draws one line, the official figure, with gap months as small ticks; the stave being read is drawn large with every voice (Cayden asked for the first half; the large open stave is how it was met). Reason: three thin lines and rose bands on nine rows were a tangle.
- 2026-12-07 · The display serif is kept for a city's name, statements and the key to the score. Figures, sentences, labels and in-page headings are in the sans with tabular figures (Cayden's note 6). The city index keeps its serif names because he asked for the index to stay as it was.
- 2026-12-07 · The city page's first screen is the name, the lead issue's lines, one caption that doubles as the legend, and "Read the score". Country, coordinates and the voice labels came off it. Reason: the count of five.
- 2026-12-07 · The lead issue on a city page, and any sentence about a finding, come from one rule in `src/lib/finding.ts` (the longest gap, ties to the most recent). Reason: nothing on the site is chosen by hand or by a model.
- 2026-12-07 · The front door reads the browser's time zone to choose which region to open on. It is read locally and sent nowhere. Without one the view is Europe to Asia (Cayden asked for the visitor's continent where the time zone gives it).
- 2026-12-07 · Search on the front door names the nearest city with a page only when one is near, and otherwise says there is none nearby. Reason: offering a page on another continent as "nearest" misleads.
- 2026-12-08 · The issue page's head is the breadcrumb, the measure's name, its official line and the figure sentence ending in "How we know". The separate "How we know" section is gone; each voice's reading turns over instead. The back of the official reading runs across the page under the line so the head keeps its height. Reason: the count of five, and one place for each voice's method.
- 2026-12-08 · On the issue page a section's rule and its chart's lines are drawn as far as the page has been scrolled. Headings are not clipped. Reason: a half-shown heading reads as a fault in a still.
- 2026-12-08 · The story's last step shows the city's other staves as one line each, names in a left column, and closes the stave that was read to its official line. Reason: it now matches what a city page looks like.
- 2026-12-08 · On a phone, closing the city index returns focus to the Menu button. Reason: the link that opened it is back inside the folded menu.
- 2026-12-08 · A city page's first screen is exactly one window high at any height; the 70rem cap is gone. Reason: on a tablet held upright and on a tall desktop the score showed under the head, which put seven things on the first screen.
- 2026-12-08 · At rest the front door asks the browser for no frames and draws nothing. The loop stops after the picture has held still for most of a second and starts again on any input or change of window. Reason: the reviewer's count tool showed the globe being redrawn every frame at rest, which costs battery for nothing.
- 2026-12-08 · Springs are stepped in short sub-steps (4 ms). Reason: one step per frame made the drop's stiffest spring grow without end on any machine slower than about 33 frames a second, which also caused the redrawing above.
- 2026-12-08 · The first-screen count is tested at the reviewer's sizes (1920 by 1080, 1280 by 720, 820 by 1180) and a tall desktop, as well as the desktop and phone profiles.
- 2026-12-08 · On the front door the three lines and the city's label arrive with the lights, in the second half of the same second and a half. Reason: before, the label stood on a dark Earth pointing at nothing until the picture had loaded.
- 2026-12-08 · Held for Cayden: he suggested door B's real finding in large type as the story's first section, and his design notes a few minutes later said to keep the scroll story exactly as it is and to take things away. It is not built. If he wants it, the smallest form is the story's opening line, with no new section.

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
