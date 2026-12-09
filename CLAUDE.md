# OurCityHealth: rules for Claude Code

This repo holds three generations of OurCityHealth. v1 is in `archive/`, v2 is in `v2_engine/` and runs the live demo from `main`. v3 is being built under `v3/` on the `v3` branch. The full v3 brief is `v3/docs/BRIEF.md`. Read it before any v3 work.

## v3 rules (from BRIEF.md section 2; they do not bend)

1. **No number on the site is written by a language model.** Code computes every figure from a stored series. Models may label headlines, summarize what coverage was about, and draft text that is marked as drafted. A build test fails if any rendered number cannot be traced to a data file.
2. **v1 and v2 stay untouched.** Everything new lives under `v3/`. Do not edit `archive/`, `v2_engine/`, the root `README.md`, `docs/` or the live demo. `main` changes only when Cayden says launch. CI fails a pull request into `v3` that touches files outside `v3/`, `.github/workflows/v3*.yml` and this file.
3. **Branches.** `v3` is the integration branch. Each thread branches from `v3` (or from the open branch it depends on, stated in the pull request), opens one draft pull request into `v3`, and never merges without Cayden's go-ahead. Commit and push work in progress often. The pull request `v3` into `main` stays a draft until launch.
4. **BigQuery.** Filter on `_PARTITIONTIME`, run a dry run first, set `maximum_bytes_billed`, and log bytes and cost for every query. The pattern is `src/gdelt_extract.py` in `CaydenAuyang/measuring-what-matters`.
5. **Models.** Code reads the model from config and names no provider. The methods data records the exact model and version behind every labeling run. A model change needs a relabeled bridge sample and a reported agreement figure.
6. **Public repo.** No secrets. Nothing copied from Cayden's private notes (the one exception is `v3/docs/BRIEF.md`, copied at his request). No application material, private notes or audits of earlier versions.
7. **Money.** Stop and ask before any step estimated above $50. Keep a running cost log in the pull request.
8. **Honest wording.** Say "checked by three independent models and against publishers' own sections". Do not say a person coded anything. Say "free and non-commercial", not "nonprofit". Describe gaps and never assign blame.
9. **Finish properly.** Before calling a thread done, run the tests and the build, state what ran and what happened, attach screenshots for any interface work, and end with a "For the vault:" section listing decisions and results.
10. **No manual steps for Cayden.** If a step needs his Mac (BRIEF.md section 8), it runs in a thread on his computer. Those threads stop before any submit, purchase or send.

Public claims must be checkable. Do not state more cities or more scale than the code and data in this repo support.

## v3 layout

| Path | What it holds |
| :-- | :-- |
| `v3/docs/BRIEF.md` | The build brief. Do not edit it. |
| `v3/docs/threads/` | One self-contained prompt per build thread (01 to 10). |
| `v3/docs/DECISIONS.md` | Decisions threads made themselves, each with its reason. Add yours under your thread's heading. |
| `v3/pipeline/` | Python package `och_pipeline`: computes every figure and writes `v3/data/`. Config (issue list, gates, thresholds, model names) in `v3/pipeline/config/`. |
| `v3/data/` | Versioned data files, written only by the pipeline (contract in BRIEF.md section 4). |
| `v3/site/` | Astro static site. Reads `v3/data/`. No WebGL outside the front door. |

## Checks

CI is `.github/workflows/v3.yml`. Run the same checks locally before calling work done:

```sh
cd v3/pipeline && pip install -e '.[dev]' && ruff check . && ruff format --check . && pytest
cd v3/site && npm ci && npm run check && npm run build
cd v3/pipeline && python -m och_pipeline validate && python -m och_pipeline trace --site ../site/dist
cd v3/site && npx playwright install chromium && npm test && npx @lhci/cli@0.16.1 autorun
```

## Maintainer

- Cayden is the only maintainer (decided 2026-12-09). The monthly refresh is built for one person: it runs itself, stale voices hide themselves, and a failure opens an issue labeled `refresh` with the fix. See `v3/docs/REFRESH.md`.

## Launch checklist

- Publish v3, not v2 (launch blocker B3, `v3/docs/DEPLOY.md`): after the merge into `main`, disable the v2 workflow "Deploy Frontend to GitHub Pages", set the repository variable `OCH_V3_LIVE` to `true` (plus `OCH_SITE_URL` and `OCH_BASE` for a custom domain), and run "v3 deploy" once. Until the variable is set, `v3-deploy.yml` does nothing.

- The monthly refresh's schedule starts firing once v3 is on `main` (GitHub runs schedules only from the default branch). Decide `auto_merge_main` in `v3/pipeline/config/refresh.yml`: with it off, each month's data pull request into `main` waits for a merge, and stale voices stay on the live site until then. Recommended: on.

- Freeze the gates: set `frozen: true` in `v3/pipeline/config/gates.yml` and rebuild `v3/data/`. In preview a voice that fails a check still under calibration is drawn with a "check still open" note. Once `gates_frozen` is true in the data, the site hides every voice that fails a gate, with no site change (Cayden, 2026-12-07). Check that no page says "check still open" or "Preview" afterwards.

## Settled decisions

- Design concept (2026-12-07): the idea is signed off, three voices drawn as a score, as described in `v3/docs/DESIGN.md`. How the pages look is not: Cayden reset the visual design the same day and an art direction thread is redrawing the city page and the front door (see DESIGN.md section 14). A card's headline always uses the same measure as the line on its chart (12-month averages where the line shows them).
- Alignment and gaps (2026-12-08): the method is `v3/docs/ALIGNMENT.md`. The thresholds in `v3/pipeline/config/thresholds.yml` were committed before any result existed. Never change one to make a city's result appear or disappear. A change needs its reason written beside the value and in `v3/docs/DECISIONS.md`, then a rebuild of every city. A run listed under `tests` in a gaps file is not a gap; only `gaps` are. Version 2 of the gap rule (`gaps_v2`, 12-month averages, 2.5%) is the one in force; version 1 stays in the file, on record. No third version without Cayden: it would be a third look at the same cities.
- Issue list (final, 2026-12-07): Safety, Economy, Housing, Transport, Environment, Health, Education and Cost of Living, plus Governance as attention only. Culture, Community and Technology are dropped. Education was in the fall study (corrected 2026-12-07). It goes through the same gates and validation as the others, with no exceptions. Source of truth: `v3/pipeline/config/issues.yml`.
