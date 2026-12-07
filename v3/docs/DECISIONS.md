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
