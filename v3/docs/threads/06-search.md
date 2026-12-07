# Thread 6: Search

Model and effort: Opus 5.5, High. A follow-up thread uses the same settings.

Waits for: Thread 1.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (after Thread 1 merges into it). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Match each city to a search area, build term sets by language, and average repeated pulls. Write `search/{city}.json` per the data contract. Apply the search gate from BRIEF.md section 5 (area matches the city, term set not sparse).

Details are in BRIEF.md section 7, row 6.

## Done when

- Search files exist for every city whose area matches.

## Needs Cayden's Mac

Google Trends exports in a signed-in browser, and the Trends API application. Those run in a thread on Cayden's computer and stop before submitting the application.
