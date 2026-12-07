# Thread 3: Front door

Model and effort: Opus 5.5, High. A follow-up thread uses the same settings.

Waits for: Cayden's sign-off on the concept from Thread 2's DESIGN.md and first screenshots.

## Before you start

1. Check out branch `v3` of `CaydenAuyang/OurCityHealth` and read `v3/docs/BRIEF.md` in full. Section 2's rules apply to everything you do. The repo `CLAUDE.md` repeats them.
2. Branch from `v3` (or Thread 2's branch; say which). Open one draft pull request into `v3` and never merge it without Cayden's go-ahead. Commit and push work in progress often.
3. Keep every change under `v3/`. CI fails a pull request that touches anything else.

## When you finish

Run `ruff check`, `ruff format --check` and `pytest` in `v3/pipeline`, and `npm run check` and `npm run build` in `v3/site`. Say what ran and what happened. Attach screenshots for any interface work. End with a "For the vault:" section listing decisions and results.

## Task

Build the front door from BRIEF.md section 6: the globe at night with cities as lights, momentum when flicked, the dive into a city (night to day, under 1.5 seconds, skippable), the liquid cursor reveal in the hero, and fallbacks. The globe loads after first paint with a still image as fallback. Every effect has a reduced-motion version and a keyboard path.

Details are in BRIEF.md section 7, row 3.

## Done when

- A frame-rate trace is attached (target 60 FPS on an iPhone 11 class device).
- The page renders with WebGL off.

## Needs Cayden's Mac

None.
