# Thread 7: Alignment and gaps

Model and effort: Fable 5.2, Very high. A follow-up thread uses the same settings.

Waits for: Threads 4, 5 and 6.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (after Threads 4, 5 and 6 merge into it). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Commit the gap thresholds file before computing any flag on new data. Then build the alignment matrix (city by issue, with intervals; bands by default, ranks only where intervals separate), reliability, and gap flags per BRIEF.md section 5: six or more consecutive months, a minimum size, agreement between at least two forms of the attention measure, and false-discovery control across all pairs. Alignment needs 48 or more matched periods. Write `alignment.json` and `gaps/{city}.json`.

Details are in BRIEF.md section 7, row 7.

## Done when

- Tests on made-up series with known answers pass.
- Results exist for all published cities.

## Needs Cayden's Mac

None.
