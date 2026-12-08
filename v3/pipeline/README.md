# v3 pipeline

Python package `och_pipeline`. It reads stored inputs, computes every figure, and writes the files under `v3/data/` described in `v3/docs/DATA_CONTRACT.md`. No language model writes a number.

```sh
cd v3/pipeline
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
ruff check . && ruff format --check . && pytest

python -m och_pipeline build                        # write v3/data/
python -m och_pipeline validate                     # check v3/data/ against the contract
python -m och_pipeline trace --site ../site/dist    # every number on the site traces to data
```

`pytest` takes about two minutes. One test (lead and lag) takes about a minute by itself; `pytest -m "not slow"` skips it.

## Layout

| Path | What it holds |
| :-- | :-- |
| `config/issues.yml` | The issue list. |
| `config/gates.yml` | Gate thresholds. Starting values, not frozen. |
| `config/release.yml` | Data version, contract version and the date the stale rule is judged on. |
| `config/cities.yml` | Cities the pipeline builds, with id, names and coordinates. |
| `config/study_official.yml`, `config/study_attention.yml` | Names, areas and publishers for the study's series. Words only. No measurements. |
| `config/trace.yml` | Exemption reasons and operations the trace test accepts. |
| `inputs/study/` | The study's published files, copied unchanged, with a manifest of hashes. |
| `src/och_pipeline/` | The code (below). |
| `tests/` | pytest. |

## Modules

| Module | What it does | Ported from the study's `src/` |
| :-- | :-- | :-- |
| `stats.py` | Yearly change, pooled regression with one intercept per pair, block bootstrap, pair correlation, lead and lag, opposite-direction share and runs, Benjamini-Hochberg. | `stats_lib.py` |
| `pairs.py` | Matches an official series with an attention series: windows, matched outlet panel, breaks, standardizing. | `pairs.py` |
| `news_shares.py` | Share, rate per outlet and log-ratio from labeled items. | `shares()` in `build_index.py`. The rate and log-ratio are new. |
| `search_shares.py` | Ratios to a reference term set, shares, sparse rule. | The math in `trends/build_trends.py` |
| `agreement.py` | Weighted kappa and raking weights for validation samples. | `wkappa`, `rake_weights` in `validation_lib.py` |
| `bq.py` | Guarded BigQuery runs: dry run, byte cap, money limits, cost log. Takes the client as an argument. | `bq_util.py` |
| `gates.py` | Evaluates the gates and records what was measured. | New |
| `facts.py` | Latest values and changes for sentences. | New |
| `contract.py` | Schemas for every data file and the validator. | New |
| `trace.py` | The trace test harness. | New |
| `jsonio.py` | Canonical JSON writing and JSON pointers. | New |
| `gazetteer.py` | The 1,000 candidate cities (v2 gazetteer) and the shared id rule. | New |
| `search/` | Search areas, term sets, the Trends pull plan, CSV reading, averaging into search files. See `v3/docs/SEARCH.md`. | `trends/build_trends.py` (parsing) |
| `alignment/` | Alignment and gaps, computed from the built voice files: surrogate intervals, reliability, bands, ranks, the gap test, and made-up series with known answers. Thresholds in `config/thresholds.yml`. See `v3/docs/ALIGNMENT.md`. | New. Replaces the study's pair-level intervals, which were too narrow. |
| `study/load.py` | Reads the study's published files. | |
| `study/pairs.py` | Rebuilds the study's matched pairs from its level series. | `pairs.py` |
| `study/reproduce.py` | Recomputes the study's results for comparison with its `results.json`. | `analysis.py` |
| `study/build.py` | Builds `v3/data/` for Hong Kong, New York and London. | |

## What reproduces

`tests/test_study_reproduction.py` compares the ported code's output with the study's published `results.json`, equal after the study's own rounding to six decimals, with no tolerance:

- the four main tests (pooled H1 and H2 for news and for search): estimates, intervals, p-values and counts
- slopes by category and by city
- the pair table: all 48 pairs
- opposite-direction shares, Safety's rank, and all runs of six months or more
- lead and lag, by pair, by category, and news against search
- the ranking and the attention-only summaries
- the counts
- the checks that can be rerun from published data: without 2020 to 2022, without all break months, Hong Kong before and from 2021, 24-month blocks, and for search the backup indicators and release-date alignment

It also reruns the study's test on made-up series through the ported code and gets the study's published numbers, including 7 of 40 intervals that wrongly exclude zero.

Not reproduced, because they need article-level or outlet-level data the study did not publish: the checks that rebuild the news series (all listed outlets, negative tone, without one outlet, other label sets), the Hong Kong by-outlet table, and the count of all labeled items.

## Not ported yet

These parts of the study pull data or call a model, so they belong to the threads that do that. The study's code is the starting point for each.

| Study code | Goes to | Why not here |
| :-- | :-- | :-- |
| `gdelt_extract.py`, `gdelt_build.py`, `outlets.py` | Thread 5 (news at scale) | They query BigQuery. Outlet panels become automated. |
| `labeler.py`, `labeler_claude.py`, `coder2_gemini.py`, `codebook.py`, prompts | Thread 5 | They call models. v3 code must read the model from config and name no provider. |
| `validation_draw.py`, `validation_prepare.py`, `validation_score.py`, `fetch_pages.py`, `headline_check.py` | Thread 5 | Validation needs fetched pages and three coders. `agreement.py` has the scoring math. |
| `official/hk.py`, `official/nyc.py`, `official/london.py` | Thread 4 (official data at scale) | They fetch from 30 sources. Thread 4 writes adapters and records licenses. |
| `trends/download_round.*` | Ported by Thread 6 to `tools/trends/` | Runs on Cayden's Mac through Ego Lite. |
| Paper, poster and document builders | Not needed | |
