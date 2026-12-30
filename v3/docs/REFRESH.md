# The monthly refresh

One maintainer runs this site. The refresh is built so that he never has to start it, never has to notice stale data, and hears about a failure with the fix in hand.

## What happens each month

On the 3rd at 06:17 UTC, `.github/workflows/v3-refresh.yml` runs `python -m och_pipeline refresh run`:

1. **Date.** `as_of` in `v3/pipeline/config/release.yml` moves to the run date and `data_version` steps (`YYYY.MM.N`, N counting runs in the month).
2. **Official.** Checks the data keys, then fetches every adapter (`official fetch`). The key check says `works`, `REFUSED` (the site answered and did not take the key: the issue says how to replace it) or `NO ANSWER` (a time-out, a 429 or a server error, which says nothing about the key and fails nothing by itself). The fetch asks the FBI for months up to the one before the run, and skips the newest Census year while it is not published: no download of it held, the run not past 30 September of the year after, and the year's own address answering 404.
3. **News.** Adds the months since the last pull for every labeled city: the same GDELT extract, city filter and seeded sample as the full pull, labeled by the same model through the batch endpoint. Needs the secrets `OCH_GCP_SA_JSON` and `ANTHROPIC_API_KEY`. Every run first proves both keys at no cost, even when no month is due: a dry run on GDELT, a one-row table written, read and dropped in `och_v3_news`, and a lookup of the labeling model. The service account needs BigQuery Job User on the project and BigQuery Data Editor on the dataset `och_v3_news`. Capped at $1 of BigQuery (the free tier normally covers it) and $8 of labeling per run (`config/refresh.yml`). Code: `och_pipeline/refresh/news_monthly.py`.
4. **Search.** Not pulled in Actions. Google Trends refuses cloud addresses and the Trends API is not granted yet, so a job on Cayden's Mac pulls it and opens its own data pull requests ("Search on the Mac", below). This step only looks at what has arrived: it fails, and opens an issue, when the newest month of search in `v3/pipeline/staged/search/` is more than two months before the run date, or when nothing is staged. One month behind is normal on the 3rd, because the Mac starts that month's pulls the same day.
5. **Build.** Rebuilds `v3/data/`, validates it against the contract, and rewrites the coverage, stale and jump tables and the search pull plan (`inputs/search/plan.json`), which follows the official figures that are published. Then the `jumps` step looks at the jump table: a series that a flagged move with no verdict holds back, and that was not held back before, fails the step. That opens an issue naming the series and what to do, and holds nothing back: the series hides as the screen is meant to, and everything else merges. The series held back already are kept in `state/refresh.json` (`jumps_known`), by file and role.
6. **Check.** Draws ten values per source and compares them with the publishers (`official check`). A request the publisher does not answer (network error, 429 or 5xx after retries) is not a mismatch: the next value in the draw takes its place, and a source that stays down is marked unreachable and left to the fetch step.

Then the workflow runs every check CI runs (lint, format, pytest, site type check and build, contract validation, trace test, share pictures, link check, keyboard, reduced-motion and no-WebGL tests, Lighthouse budgets), pushes everything to a branch `refresh/data-<version>-run<run id>-<attempt>` (so a second run that day, or Re-run all jobs, gets a branch of its own), and opens a pull request into the branch it ran on.

What the check in step 6 counts as no answer, since the pass on the January fixes (2026-12-30): a network error, a 429 or 5xx after retries, a 401 or 403 (a key missing or lapsed), the BLS saying its daily limit is reached, and an answer that is not in the source's format, such as an error page. The run's summary then names every source the check could not read, in place of "ten random values per source match". A value the source answers without (a blank cell, no row, a 404) is a mismatch. A check that stops with an error is reported as that, not as values that changed. A value that differs on a stored download the last fetch could not get again is set aside, not failed (the copy is last month's and the publisher has revised it since): the record lists it under `behind`, the summary counts it, and the fetch step reports the download. This holds where one download holds the value (FBI, Census, EPA). Nothing of an unreadable answer's body is written to the check's record, and a key that was sent is taken out of any error text first.

## Stale data hides itself

A series past its expected update is hidden by rule, on every page, and listed on the Status page. Official series always worked this way; since contract 1.4 news and search do too. The grace is the official block's `stale_grace_months` (1, frozen). Because the date moves every month even when a source is down, a voice whose figures stop arriving disappears by itself on the first refresh past its deadline. It comes back when new figures arrive.

So a missing secret is not an emergency. News without its secrets keeps its last month (November 2026) through February 2027 and hides at the March refresh. Search behaves the same if the Mac stops pulling: November 2026 stays through February 2027 and hides at the March refresh, and the February refresh opens an issue a month before that. Hong Kong's and New York's search is the study's, which ends in October 2026, so it hides a month earlier, at the February refresh, unless the study's requests join the monthly plan (`DECISIONS.md`).

## Failures open issues

Each step records `updated`, `unchanged`, `skipped` or `failed` in `v3/pipeline/runs/refresh/<version>.json`. A failure never stops the run.

For every failed step the run opens one issue labeled `refresh`, assigned to the maintainer, titled `Monthly refresh: <step> failed`. It says what broke, what it means for the site, the exact steps to fix it (which page, which secret), a prompt to paste into the OurCityHealth project when code has to change, and the last lines of the log with secret values removed. A JSON secret (the service-account key) is masked whole and field by field, each line of the private key on its own, so a log that prints one field shows a placeholder. The fixes are in `och_pipeline/refresh/fixes.py`. A repeat failure comments on the open issue; a step that passes again closes its issue. A skipped step (secrets not stored) opens nothing.

If the run crashes before it can report, a last step opens `Monthly refresh: the run itself failed`.

## When the pull request merges itself

A pull request opened with the workflow's `GITHUB_TOKEN` starts no other workflow, so the repository's CI never runs on a data pull request. The refresh therefore runs the whole CI list itself before it opens one, and those results are its gate. Keep the list in `v3-refresh.yml` in step with `v3.yml`.


When every check passed and every changed file is data (`data_paths` in `config/refresh.yml`), the run squash-merges its own pull request and tags the merge `data-<version>`. A failed fetch does not stop the merge: old figures stay valid, and merging is what lets stale ones hide. A failed build, value check, test or site check does: the pull request waits, with an issue.

Into `main` (after launch) it merges itself only if `auto_merge_main` is true. That is Cayden's launch call. After a merge into `main` the run calls `v3-deploy.yml`, because a merge made with `GITHUB_TOKEN` starts no push workflow (`DEPLOY.md`).

## Search on the Mac

`v3/pipeline/tools/trends/monthly.sh`, started every hour by launchd on Cayden's Mac. It works in a git worktree of its own (`~/Code/och-search`), never in the checkout he works in, and keeps its log and state in `~/Library/Application Support/och-search`. Each run does at most one round of 40 downloads through Ego Lite and then decides what comes next, so a Mac that sleeps, a Google block or a lost network only delays it.

Every date in the job is UTC, because the Mac moves between time zones: the month to pull, "from the 3rd", the 12th. From the 3rd at 00:00 UTC (08:00 on the 3rd in Hong Kong, 19:00 on the 2nd in New York in winter) it pulls last month.

1. **Plan.** On branch `search/pulls-<month>`, made from the data branch (`main`), `search roll --through <month>` moves the plan's range to end with last month.
2. **Rounds.** Requests A and B of every area first, with the fall study's three requests (A, B and C) for Hong Kong and for New York, then the own request of each term set a page reads, two downloads each at least 20 hours apart. A page reads a set's own index only where the set has a published official figure to stand beside, so only those are asked for (`index_requests_for: paired` in `pulls.yml`; 464 requests today, of 1,333 in the plan). The others stay in the plan marked `asked: false` and are never due. Each round is committed and pushed. A Google block, or any round that brings nothing, backs the job off for three hours. One run at a time: the job's lock names its run, and a run is stopped after four hours.
3. **Build.** Once every shared request is settled (two downloads, or two "not enough data" answers), or from the 12th with what is complete: `search stage`, `build`, `validate`, and a pull request into the data branch. Its description lists every start month that moved and every city that gains or loses search (`search compare`). A city whose search the month's downloads take away is also said in an issue, once, and the pull request is not held for it: hiding is the rule working as written. The job looks again just before it merges, because after the merge the comparison finds nothing; an issue GitHub does not take then is kept in the state folder (`owed/`) and sent by the next run that can. The description also says, for Hong Kong and for New York, whether the search file is built from the month's downloads or is still the study's table (`search study`). The build takes the downloads only when all three requests are complete and the shares computed from them agree with the study's published shares. A city left on the study's table is said in an issue, once for each reason, because that table is not refreshed and goes stale; the job asks that again before the merge too, and keeps what GitHub does not take the same way.
4. **Merge.** When the pull request's checks pass and it changes nothing but data, downloads, the plan, and the range and staging point in `pulls.yml`, the job squash-merges it, into `main` only while `auto_merge_main` is true. Downloads are only ever added: a pull request that changes or removes one the data branch holds, takes a row out of the manifest, adds a link or moves a file into a data folder waits for a person. So does one that changes an official figure (`v3/data/official/`): the job's build writes those as the data branch has them, and they say which one-set requests are asked for. To take a download out, change the data branch. The same test decides what the Mac takes in from GitHub's copy of its branch, with one more: a line of `pulls.yml` other than the range and the staging point, or a branch that shares no commit with the data branch, is left alone and said in an issue. The job runs the script and pipeline of the data branch, and code and settings reach the Mac through the data branch and no other way. At most one merge a day. A check that fails is run once more before anything is said; checks that cannot be read are not failed checks.
5. **Issues**, labeled `refresh`: the month's downloads hide a city (nothing to do but read it), the job cannot tell whether they do, the month's downloads leave Hong Kong or New York on the study's table, the job cannot tell which data those two are built from, the build failed, the checks failed twice on one commit or could not be read for six hours, the plan cannot be read or rolled, the requests due cannot be counted, the Ego Lite Space step is missing or has failed for six hours, pushes or commits have failed for six hours, a day of rounds brought no download, a run did not end, the Python environment cannot be made, the branch holds changes that are not data, a merge conflict needs a person, or the shared pulls are not done by the 12th. Issues go through `gh`: with `gh` signed out on the Mac the job can only say so in its log and in the dry run.

Which rule a download enters under is in `DECISIONS.md` ("Search refreshes itself monthly on the Mac"): read only once staged, counted for the start month from then, averaged only with downloads of the same range. Which requests are made, the issue for a hidden city, and how Hong Kong and New York are pulled and checked against the study, are in the entries of 2026-12-30 (the last is the break and security pass on those two cities).

**Install, on the Mac** (a thread on his computer does this, on Cayden's word, after the break and security passes; the job runs the code of `main`, so this has to be on `main` first):

```sh
cd <the checkout the old loop ran in>      # its tools/trends/local/ holds the Space step
git fetch origin
git show origin/main:v3/pipeline/tools/trends/install_monthly.sh > /tmp/install_monthly.sh
bash /tmp/install_monthly.sh --repo "$PWD" --dry-run    # writes nothing; prints every step
bash /tmp/install_monthly.sh --repo "$PWD"
```

The installer checks the tools and the GitHub sign-in on the PATH launchd will give the job (not the shell's), checks that the Python found there is 3.11 or newer and writes its path into the launchd file (set `OCH_PYTHON` to the full path of another one), refuses while the old loop is running, takes the Ego Lite Space step from the old loop (`tools/trends/local/space.sh` if there is one, else the Space function of `loop.sh`, which it reads and never runs; `--space-from FILE` names another file), makes the worktree, writes the Space step into the worktree's git-ignored `tools/trends/local/`, and loads the launchd job, which starts a first run at once. Read the Space step the dry run prints before installing: it is the one part that exists on the Mac only.

- What a run would do now, changing nothing: `bash ~/Code/och-search/v3/pipeline/tools/trends/monthly.sh --dry-run`
- The log: `~/Library/Application Support/och-search/monthly.log`
- Remove it: `bash ~/Code/och-search/v3/pipeline/tools/trends/uninstall_monthly.sh` (add `--dry-run` to see what it would remove). It unloads the job and removes the launchd file, the worktree, the job's local branches, its state and its log, and checks that nothing is left. It refuses while downloads are on the Mac only (not committed, or not pushed) or a run is going on; `--discard` ends the run and removes them anyway. It does not touch the Ego Lite Space, the old loop's folder or anything on GitHub.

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
