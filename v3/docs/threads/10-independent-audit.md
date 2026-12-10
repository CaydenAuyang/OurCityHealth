# Thread 10: Independent audit

Model and effort: Fable 5.2, Very high. A follow-up thread uses the same settings.

Waits for: Every other thread. Run this in a fresh thread that did none of the other work.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3`. Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Check every number on the site against the data files. Run accessibility and performance audits on every page type. Read all copy against BRIEF.md section 2 rule 8 (honest wording) and the claims rule in `CLAUDE.md`. Fix what you can in your own pull request and list the rest.

Details are in BRIEF.md section 7, row 10.

## Done when

- A written report in `v3/docs/AUDIT.md` with every finding fixed or listed.

## Needs Cayden's Mac

None.
