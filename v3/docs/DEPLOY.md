# Deploying v3

Launch blocker B3 (browser audit): nothing published v3. The v2 workflow `deploy-frontend.yml` runs on every push to `main` and publishes `v2_engine/frontend_v2/dist`, so merging v3 into `main` would have published v2 again. The v3 site was also built for the root of a domain, while GitHub Pages serves this repository at `/OurCityHealth/`, so its links would have broken there.

## What is in place

- **`.github/workflows/v3-deploy.yml`** builds `v3/site` under the Pages base, runs the same gates as CI on it (contract validation, trace test, share pictures, link check under the base), and publishes it with `actions/deploy-pages`. It runs on a push to `main` that changes `v3/site/` or `v3/data/`, by hand (workflow_dispatch), and when the monthly refresh calls it.
- **It is inert until launch.** The file lives on `v3`, so no push to `main` can start it before launch. Even on `main`, its job runs only when the repository variable `OCH_V3_LIVE` is `true`.
- **Where the site is served** comes from two repository variables: `OCH_SITE_URL` (default `https://caydenauyang.github.io`) and `OCH_BASE` (default `/OurCityHealth/`). With a custom domain, set `OCH_SITE_URL` to it and `OCH_BASE` to `/`. `astro.config.mjs` reads both, and so do the share-picture tool, the test server and the link check.
- **The monthly refresh deploys what it merges.** A data pull request merged with the workflow's `GITHUB_TOKEN` starts no push workflow, so `v3-refresh.yml` calls `v3-deploy.yml` itself after a merge into `main`. The same switch applies.
- **CI checks the base on every pull request**: after the usual checks, `v3.yml` rebuilds the site under `/OurCityHealth/`, takes the share pictures and runs the link check under that base. A root link that skips the base fails it (a build without the base shows 193,133 broken links; the real build shows none). The refresh runs the same steps.

## The launch switch (Cayden's call)

In one sitting, after v3 is merged into `main`:

1. Turn off the v2 deploy: Actions > "Deploy Frontend to GitHub Pages" > ··· > Disable workflow. Both workflows publish the same Pages site, so with both on, the last push wins.
2. Set the repository variable `OCH_V3_LIVE` to `true` (Settings > Secrets and variables > Actions > Variables). With a custom domain, also set `OCH_SITE_URL` and `OCH_BASE`.
3. Run "v3 deploy" once by hand (Actions > v3 deploy > Run workflow on `main`), or push any change under `v3/`.
4. Decide `auto_merge_main` in `v3/pipeline/config/refresh.yml` (see `REFRESH.md`).

To roll back to v2: set `OCH_V3_LIVE` to `false`, enable the v2 workflow and run it.
