# Thread 1: Data spine

Model and effort: Fable 5.2, High. A follow-up thread uses the same settings.

Waits for: Thread 0's draft pull request is open.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3`. Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Port the study pipeline from `CaydenAuyang/measuring-what-matters` (`src/`) into `v3/pipeline/`. Write the data contract in `v3/docs/DATA_CONTRACT.md` from BRIEF.md section 4, with a schema per file and a validator in the pipeline. Build Hong Kong, New York and London into `v3/data/` from the study's published data (`data/public/`). Make no new API calls and no model calls.

Add the trace test the site build depends on: every number a page renders must trace back to a value in a `v3/data/` file. Thread 2 wires it into the site; you provide the data side and the test harness.

Details are in BRIEF.md section 7, row 1.

## Done when

- Tests reproduce the study's published slopes and counts exactly (compare against `data/public/results.json`).
- The trace test is in place and runs in CI.

## Needs Cayden's Mac

None.
