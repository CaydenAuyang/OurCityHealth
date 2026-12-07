# Thread 5: News at scale

Model and effort: Opus 5.5, High. A follow-up thread uses the same settings.

Waits for: Thread 1.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (after Thread 1 merges into it). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Build automated outlet panels with the gates from BRIEF.md section 5, GDELT pulls through BigQuery (rule 4: `_PARTITIONTIME` filter, dry run, `maximum_bytes_billed`, cost log), labeling with the model named in config (rule 5), and validation by three coders from different model families plus publishers' own sections where URLs carry them. A category is published in a city only at kappa 0.61 or higher. Stop and ask before any step estimated above $50.

Details are in BRIEF.md section 7, row 5.

## Done when

- The validation report is in the pull request.
- A gates table shows which cities pass.

## Needs Cayden's Mac

BigQuery or model credentials, only if this thread has none. Check `bq ls` first. If they are missing, that part runs in a thread on Cayden's computer.
