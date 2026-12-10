# Thread 4: Official data at scale

Model and effort: Opus 5.5, High. A follow-up thread uses the same settings.

Waits for: Thread 1.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (after Thread 1 merges into it). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Write a feasibility report per data family first (`v3/docs/feasibility/`): source, coverage, license, update lag, history length. Then build adapters in order: global baseline, United States, United Kingdom, then others. Each adapter writes `official/{city}/{issue}.json` per the data contract, with source link, license, retrieval date, revision history and marked breaks. Apply the official-voice gate from BRIEF.md section 5.

Details are in BRIEF.md section 7, row 4.

## Done when

- A coverage table per city.
- Ten random values per adapter match the source, checked by a test or a logged script.

## Needs Cayden's Mac

None expected.
