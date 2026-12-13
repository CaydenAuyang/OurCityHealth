# The monthly refresh

One maintainer runs this site. The refresh is built so that he never has to start it, never has to notice stale data, and hears about a failure with the fix in hand.

## What happens each month

On the 3rd at 06:17 UTC, `.github/workflows/v3-refresh.yml` runs `python -m och_pipeline refresh run`:

1. **Date.** `as_of` in `v3/pipeline/config/release.yml` moves to the run date and `data_version` steps (`YYYY.MM.N`, N counting runs in the month).
2. **Official.** Checks the data keys, then fetches every adapter (`official fetch`).
3. **News.** Adds the months since the last pull for every labeled city: the same GDELT extract, city filter and seeded sample as the full pull, labeled by the same model through the batch endpoint. Needs the secrets `OCH_GCP_SA_JSON` and `ANTHROPIC_API_KEY`. Every run first proves both keys at no cost, even when no month is due: a dry run on GDELT, a one-row table written, read and dropped in `och_v3_news`, and a lookup of the labeling model. The service account needs BigQuery Job User on the project and BigQuery Data Editor on the dataset `och_v3_news`. Capped at $1 of BigQuery (the free tier normally covers it) and $8 of labeling per run (`config/refresh.yml`). Code: `och_pipeline/refresh/news_monthly.py`.
4. **Search.** Not pulled in Actions: Google Trends refuses cloud addresses and the Trends API is not granted yet. Pulls run on Cayden's Mac in a job of their own (below). This step only checks that they arrive: when search is more than two months behind the run date (last month's pulls never came), it fails and opens an issue, a month before search would hide.
5. **Build.** Rebuilds `v3/data/`, validates it against the contract, and rewrites the coverage and stale tables.
6. **Check.** Draws ten values per source and compares them with the publishers (`official check`). A request the publisher does not answer (network error, 429 or 5xx after retries) is not a mismatch: the next value in the draw takes its place, and a source that stays down is marked unreachable and left to the fetch step.

Then the workflow runs every check CI runs (lint, format, pytest, site type check and build, contract validation, trace test, share pictures, link check, keyboard, reduced-motion and no-WebGL tests, Lighthouse budgets), pushes everything to a branch `refresh/data-<version>-run<run id>-<attempt>` (so a second run that day, or Re-run all jobs, gets a branch of its own), and opens a pull request into the branch it ran on.

## Search on the Mac

An hourly launchd job on Cayden's Mac, `v3/pipeline/tools/trends/monthly.sh` (installed by `install_monthly.sh` beside it), does the search refresh by itself. It works in its own git worktree (`~/Code/och-search`) and logs to `~/Library/Application Support/och-search/monthly.log`.

- From the 3rd of each month it pulls the month before. It moves the plan's range one month forward (`search roll`), then pulls one round of up to 40 requests an hour through Ego Lite: every shared request first, then each term set's own request, two pulls each at least 20 hours apart. It commits and pushes each round to `search/pulls-<month>`.
- The build never averages pulls of different ranges. A city keeps the last range in which all its shared requests have two pulls, and moves to the new one when that range is complete (`search/build.py`, `newest_window`).
- Once every shared request has its two pulls, it rebuilds the search files and `v3/data`, validates them, and opens a pull request into the data branch: `main` once v3 has launched there, `v3` until then. When the pull request's checks pass and it changes only data, it merges it (into `main` only if `auto_merge_main` is true). It merges at most once a day, so the later index pulls arrive in a few pull requests.
- It opens an issue labeled `refresh` when the build fails, when the pull request fails a check, or when the shared pulls are not done by the 12th. If the Mac is off all month the job cannot report, so the Actions run reports it instead (step 4 above).
- A Google block (captcha, 429, error page) stops the round and the job waits three hours.
- Commits are made as Cayden with the noreply address and carry no other credit line.

To stop it: `bash v3/pipeline/tools/trends/install_monthly.sh --remove`. When the Trends API is granted, the pulls can move into Actions; the API covers only five years, so history stays from these pulls.

## Stale data hides itself

A series past its expected update is hidden by rule, on every page, and listed on the Status page. Official series always worked this way; since contract 1.4 news and search do too. The grace is the official block's `stale_grace_months` (1, frozen). Because the date moves every month even when a source is down, a voice whose figures stop arriving disappears by itself on the first refresh past its deadline. It comes back when new figures arrive.

So a missing secret is not an emergency. News without its secrets keeps its last month (November 2026) through February 2027 and hides at the March refresh. Search behaves the same if the Mac stops pulling: November 2026 shows through February 2027 and hides from 1 March.

## Failures open issues

Each step records `updated`, `unchanged`, `skipped` or `failed` in `v3/pipeline/runs/refresh/<version>.json`. A failure never stops the run.

For every failed step the run opens one issue labeled `refresh`, assigned to the maintainer, titled `Monthly refresh: <step> failed`. It says what broke, what it means for the site, the exact steps to fix it (which page, which secret), a prompt to paste into the OurCityHealth project when code has to change, and the last lines of the log with secret values removed. A JSON secret (the service-account key) is masked whole and field by field, each line of the private key on its own, so a log that prints one field shows a placeholder. The fixes are in `och_pipeline/refresh/fixes.py`. A repeat failure comments on the open issue; a step that passes again closes its issue. A skipped step (secrets not stored) opens nothing.

If the run crashes before it can report, a last step opens `Monthly refresh: the run itself failed`.

## When the pull request merges itself

A pull request opened with the workflow's `GITHUB_TOKEN` starts no other workflow, so the repository's CI never runs on a data pull request. The refresh therefore runs the whole CI list itself before it opens one, and those results are its gate. Keep the list in `v3-refresh.yml` in step with `v3.yml`.


When every check passed and every changed file is data (`data_paths` in `config/refresh.yml`), the run squash-merges its own pull request and tags the merge `data-<version>`. A failed fetch does not stop the merge: old figures stay valid, and merging is what lets stale ones hide. A failed build, value check, test or site check does: the pull request waits, with an issue.

Into `main` (after launch) it merges itself only if `auto_merge_main` is true. That is Cayden's launch call. After a merge into `main` the run calls `v3-deploy.yml`, because a merge made with `GITHUB_TOKEN` starts no push workflow (`DEPLOY.md`).

## Data versions

Every refresh has a version, a run record and, once merged, a tag `data-<version>`. `manifest.json` hashes every file. To go back to a month's data, revert that refresh's merge commit.

## Before launch

GitHub runs a schedule only from the default branch, `main`, which stays v2 until launch. Until then a push to a `claude/**` or `v3-*` branch whose commit message carries `[refresh]` runs the same job; its pull request goes into that branch and stays open (it merges itself only into `v3` or `main`). Pushes to `v3` and `main` never start it from a message.

## Secrets

| Secret | For | If missing |
| :-- | :-- | :-- |
| `BLS_API_KEY`, `CENSUS_API_KEY`, `DATA_GOV_API_KEY` | US official sources | Those sources keep their last figures, then hide when stale |
| `OCH_GCP_SA_JSON` | News: GDELT through BigQuery | News is skipped, then hides when stale |
| `ANTHROPIC_API_KEY` | News: labeling the new month | Same |
