# Thread 2: Design system and city page

Model and effort: Fable 5.2, High. A follow-up thread uses the same settings.

Waits for: Thread 0's draft pull request is open. The design study and DESIGN.md can start at once. The three city pages need Thread 1's data files.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (or Thread 1's branch once its data files exist; say which in the pull request). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Study at least twelve sites with screenshots: recent Awwwards Sites of the Day, plus Searching for Birds, Market Map, Our World in Data, The Pudding, Reuters Graphics and City Health Dashboard. Write `v3/docs/DESIGN.md` with the concept, tokens (test contrast and color-blind safety for the starting palette in BRIEF.md section 6), type scale and wireframes. Send Cayden DESIGN.md and first screenshots for sign-off on the concept.

Then build tokens, chart components and the three city pages (Hong Kong, New York, London) on real data from `v3/data/`. Follow BRIEF.md sections 3 and 6: city page structure, issue view, budgets, motion rules and the avoid list.

Details are in BRIEF.md section 7, row 2.

## Done when

- Budgets from BRIEF.md section 6 pass in CI (Lighthouse: largest paint, script size, layout shift).
- Screenshots of the city pages at three widths are attached to the pull request.
- Reduced-motion and keyboard checks pass.

## Needs Cayden's Mac

None.
