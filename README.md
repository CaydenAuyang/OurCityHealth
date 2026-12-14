# OurCityHealth

[![Tests](https://github.com/CaydenAuyang/OurCityHealth/actions/workflows/tests.yml/badge.svg)](https://github.com/CaydenAuyang/OurCityHealth/actions/workflows/tests.yml)
[![v3](https://github.com/CaydenAuyang/OurCityHealth/actions/workflows/v3.yml/badge.svg?branch=v3)](https://github.com/CaydenAuyang/OurCityHealth/actions/workflows/v3.yml)

A free, non-commercial site where anyone can look up a city and see, issue by issue, what official statistics say, what local news covers and what people search for, side by side.

**Live site:** [caydenauyang.github.io/OurCityHealth](https://caydenauyang.github.io/OurCityHealth/)

![OurCityHealth: find your city on the night side of the Earth](https://caydenauyang.github.io/OurCityHealth/share/site.png)

## What it shows

A city page covers up to nine issues: safety, economy, housing, transport, environment, health, education, cost of living, and governance (attention only). For each issue it can show three voices:

- **Official figures.** What a statistics office or another public publisher measures, every value as published, with its source and terms of use.
- **Local news.** The share of stories from a fixed panel of local outlets that are about the issue.
- **Search.** The share of a fixed set of local-language searches that are about the issue, in an area that matches the city.

Each line is drawn against its own average, so lines in different units can share one chart. The site marks stretches where the official figure and attention moved in opposite directions, but only after a test against chance. It never says why they parted and never blames anyone for it.

As of data version 2026.12.0 (figures to 7 December 2026):

| | Cities |
| :-- | --: |
| With a page | 125 |
| Official figures for at least one issue | 87 |
| Search | 74 |
| Local news | 7 |
| All three voices | 2 (New York and San Antonio) |

The seven news cities are New York, San Antonio, Lviv, Melbourne, Saint Petersburg, Tunis and Tyumen. Most cities show one or two voices, because a voice only appears where it passes its checks.

## Rules it keeps

- **No number is written by a language model.** Code computes every figure from a public data file, and a test fails the build if any number on a page cannot be traced back to one.
- **A voice is shown only where it passes its checks.** The checks are public and the same for every city. They were set on three test cities (Hong Kong, New York and London) before any other city was run, and every change since is recorded with its reason in [DECISIONS.md](v3/docs/DECISIONS.md). Where a voice is missing, the page says why.
- **No overall score.** A city is never summed up in one number. Cities are put in order on one measure at a time, and only where one source measures them all the same way.
- **Old data hides itself.** A series past its expected update is hidden and listed on the [status page](https://caydenauyang.github.io/OurCityHealth/status/).

The checks, in short:

| Voice | Shown for a city when |
| :-- | :-- |
| Official | At least 5 years of figures, updated on the publisher's schedule (1 month of grace), source and terms recorded, breaks in the series marked |
| News | At least 3 local outlets present every month since January 2020, a median of at least 300 stories a month, at least 85% of stories about the city itself, and agreement of at least 0.61 on each issue's labels, checked by three independent models and against publishers' own sections |
| Search | The search area is the city or its metro area, and the searches are not too sparse |

The full methods are on the site: [How it works](https://caydenauyang.github.io/OurCityHealth/methods/) and [What it cannot tell you](https://caydenauyang.github.io/OurCityHealth/limits/).

## Where it came from

The first two versions scored cities from news coverage: 12 dimensions, 0 to 100, on a 3D globe. My fall 2026 independent study, [Measuring What Matters](https://github.com/CaydenAuyang/measuring-what-matters), tested that idea against official statistics in Hong Kong, New York and London, with the plan pre-registered before any outcome data were collected. It found that news and searches move with the official figures only loosely, so a score built from news alone cannot say how a city is doing.

This version is the rebuild that followed. It went live on 13 December 2026 at the same address as the old demo. It keeps the official figures at the centre and shows attention beside them rather than in their place. The v2 code stays in [`v2_engine/`](v2_engine/) and v1 in [`archive/`](archive/) for reference.

## How it works

```
Official statistics publishers ─┐
GDELT news record (BigQuery) ───┼─▶ v3/pipeline ─▶ v3/data ─▶ v3/site ─▶ GitHub Pages
Google Trends ──────────────────┘    (Python)      (JSON)     (Astro)
```

- **Pipeline** (`v3/pipeline`): fetches official series, pulls and labels local news, builds the search shares, runs every publishing check and writes the data files. BigQuery queries are filtered by partition, dry-run first and capped.
- **Data** (`v3/data`): every file the site is built from, published unchanged on the [Data and downloads](https://caydenauyang.github.io/OurCityHealth/data/) page, with a JSON Schema for each kind of file. The contract is [DATA_CONTRACT.md](v3/docs/DATA_CONTRACT.md).
- **Site** (`v3/site`): about 1,600 static pages. No ads, no accounts and no tracking.
- **Monthly refresh:** on the 3rd of each month a GitHub Actions run fetches new figures, rebuilds and checks everything, and publishes the new data by itself if every check passes. A failed step opens an issue that says what broke and how to fix it. Search pulls run on my own computer, because Google Trends refuses cloud addresses. Details are in [REFRESH.md](v3/docs/REFRESH.md).

## Run it locally

```bash
# The site
cd v3/site
npm ci
npm run dev      # local preview
npm run build    # the full static build

# The pipeline (Python 3.11 or later), from the repository root
pip install -e "v3/pipeline[dev]"
python -m och_pipeline validate    # checks v3/data against the contract
cd v3/pipeline && pytest
```

Building the site needs no keys. Pulling news and search data does.

## Repository

```
v3/
  site/         the public site (Astro)
  pipeline/     data pipeline and publishing checks (Python)
  data/         the published data files
  docs/         methods, decisions, data contract, deploy and refresh notes
v2_engine/      v2: FastAPI backend and CesiumJS globe (retired, kept for reference)
archive/        v1 (kept for reference)
.github/        tests, deploy and the monthly refresh
```

## How I built this

I made the decisions: which issues to cover, the three voices, every publishing check and its threshold, and the rule that no language model writes a number. I built the code with AI coding agents. Every change gets a separate break pass and security pass before it counts as done. My job was deciding what to build, setting the checks, testing what came back and fixing what was wrong.

## Report a problem

Every page links to [Report a problem](https://caydenauyang.github.io/OurCityHealth/report/). Questions and corrections are also welcome as GitHub issues.

## Credits

Built and kept up by Cayden Auyang, a senior at Pomfret School. Thanks to Alvin Mok for feedback.

## License

The code is under the [MIT license](LICENSE). Official figures stay under their publishers' own terms: each data file records them with the credit line the publisher asks for. The figures for Hong Kong, New York and London that come from the study are shared under Creative Commons Attribution 4.0.

## Contact

caydenauyang@gmail.com
