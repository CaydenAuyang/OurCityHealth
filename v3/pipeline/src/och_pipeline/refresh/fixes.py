"""What a failure means and how to fix it, for the issue the refresh opens (Thread 9).

Each entry matches a step and a pattern in that step's log. The first match wins; every step
ends with a catch-all. Fixes are written for one maintainer with no context: exact pages, exact
secret names, and a prompt to paste into the OurCityHealth project when code has to change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SECRETS_PAGE = "https://github.com/CaydenAuyang/OurCityHealth/settings/secrets/actions"
ACTIONS_SETTINGS = "https://github.com/CaydenAuyang/OurCityHealth/settings/actions"
RERUN = "Open the run linked above and press **Re-run all jobs**."


@dataclass(frozen=True)
class Fix:
    step: str
    pattern: str
    broke: str
    effect: str
    todo: tuple[str, ...]
    claude: bool = False  # add a prompt for a Claude thread: code has to change


def _key(name: str, signup: str) -> Fix:
    return Fix(
        "official",
        # The key check's own line, or the step's summary, which names every refused key:
        # a refused key fails each download that needs it, and those lines push the key
        # check's line out of the part of the log that an issue keeps.
        rf"{name}: REFUSED|refused keys: [^;\n]*\b{name}\b",
        f"The data key `{name}` was refused or is missing.",
        "The sources that need it keep last month's figures. Each one hides itself once it is "
        "past its expected update.",
        (
            f"Get a new free key at {signup} (use your personal Gmail).",
            f"Store it at {SECRETS_PAGE} under the name `{name}` (Update if it exists).",
            RERUN,
        ),
    )


CATALOGUE: tuple[Fix, ...] = (
    _key("BLS_API_KEY", "https://data.bls.gov/registrationEngine/"),
    _key("CENSUS_API_KEY", "https://api.census.gov/data/key_signup.html"),
    _key("DATA_GOV_API_KEY", "https://api.data.gov/signup/"),
    Fix(
        "official",
        r"[1-9]\d* failed download",
        "One or more statistics sites refused or timed out.",
        "The sources that failed keep last month's figures. Each one hides itself once it is "
        "past its expected update. Everything else was refreshed.",
        (
            "Usually nothing: sites go down and the next monthly run retries. If you want it "
            "now: " + RERUN,
            "If the same source fails two months running, its address or format has changed.",
        ),
        claude=True,
    ),
    Fix(
        "jumps",
        r"new jump",
        "A figure jumped more than the screen allows, so its series is hidden until someone "
        "checks it.",
        "Each series in the log is not drawn on the site. This step holds nothing else back.",
        (
            "Open the source of each series in the log and look at the periods named.",
            "If the jump is real, or the publisher changed a definition or method, add a verdict "
            "for it in `v3/pipeline/config/official/jumps.yml` with its reason. The next run "
            "shows the series again and closes this issue.",
            "If it is a period the publisher has not finished reporting, nothing needs doing: "
            "each run reads the figure again, and this issue closes at the next run after the "
            "jump is gone. Until then the series stays hidden.",
            "If the figure is wrong and stays wrong, a `drop` verdict in the same file leaves "
            "that period out and names why.",
        ),
        claude=True,
    ),
    Fix(
        "official-check",
        r"the check stopped with an error",
        "The check of ten random values against the publishers stopped with an error before "
        "it finished. It did not find a value that changed.",
        "The data pull request does not merge itself. The site keeps last month's figures.",
        (
            RERUN,
            "If it stops again, the last lines of the log name the source whose answer the "
            "check could not handle, and that reader needs a fix.",
        ),
        claude=True,
    ),
    Fix(
        "official-check",
        r"\d+ of \d+ match",
        "Ten randomly drawn values no longer match what the publisher's site shows.",
        "The data pull request does not merge itself. The site keeps last month's figures.",
        # A figure the publisher revised on a download that failed no longer comes here: the
        # check sets it aside (official/check.py). What does is a value that differs on a
        # download made minutes earlier, or a source whose values the check cannot tie to a
        # download. A second run downloads again, so it settles both without a merge by hand.
        (
            RERUN + " If the publisher changed a figure while the run was going, or a "
            "download had failed, the second run has the new figure and merges itself.",
            "If the same source differs again, a column or address moved and the adapter "
            "needs a fix. Do not merge the data pull request by hand.",
        ),
        claude=True,
    ),
    Fix(
        "news",
        r"cannot write tables in dataset",
        "The BigQuery service account can run queries but cannot write tables in the news "
        "dataset `och_v3_news`.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Open https://console.cloud.google.com/bigquery?project=ourcityhealth (personal "
            "Gmail), click the dataset `och_v3_news`, then Sharing > Permissions > Add principal.",
            "Add the service account (the `client_email` in `OCH_GCP_SA_JSON`) with the role "
            "BigQuery Data Editor. That dataset only; no project-wide role is needed.",
            RERUN,
        ),
    ),
    Fix(
        "news",
        r"labeling key was refused",
        "The labeling key in `ANTHROPIC_API_KEY` was refused.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Create a key at https://console.anthropic.com/settings/keys.",
            f"Store it at {SECRETS_PAGE} as `ANTHROPIC_API_KEY`.",
            RERUN,
        ),
    ),
    Fix(
        "news",
        r"invalid_grant|Unauthenticated|401|403 .*bigquery|Permission .* denied|"
        r"Could not deserialize key|Expecting value",
        "BigQuery refused the service-account key in `OCH_GCP_SA_JSON`.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Open https://console.cloud.google.com/iam-admin/serviceaccounts?project=ourcityhealth"
            " (personal Gmail), pick the OurCityHealth service account, then Keys > Add key > "
            "JSON.",
            f"Paste the whole file into the secret `OCH_GCP_SA_JSON` at {SECRETS_PAGE}.",
            RERUN,
        ),
    ),
    Fix(
        "news",
        r"QueryRefused|above the limit|already billed",
        "This month's BigQuery estimate was above the cap.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Read the estimate in the log. One month normally scans about 20 GB, inside the "
            "free tier.",
            "If the estimate is right and you accept paying beyond the free tier, raise "
            "`news.max_bigquery_usd` in v3/pipeline/config/refresh.yml. If it looks wrong, "
            "ask Claude.",
        ),
        claude=True,
    ),
    Fix(
        "news",
        r"credit balance|insufficient|billing",
        "The labeling account is out of credit.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Add credit at https://console.anthropic.com/settings/billing (a payment, so your "
            "call). One month costs about $3.",
            RERUN,
        ),
    ),
    Fix(
        "news",
        r"HTTP 401|authentication_error|invalid x-api-key|no key: set ANTHROPIC_API_KEY",
        "The labeling key in `ANTHROPIC_API_KEY` was refused.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "Create a key at https://console.anthropic.com/settings/keys.",
            f"Store it at {SECRETS_PAGE} as `ANTHROPIC_API_KEY`.",
            RERUN,
        ),
    ),
    Fix(
        "news",
        r"above the \$[\d.]+ cap",
        "This month's labeling estimate was above the cap in config/refresh.yml.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (
            "If more cities were added, the estimate grows with them. Raise "
            "`news.max_label_usd` in v3/pipeline/config/refresh.yml to cover it (it is spent "
            "from API credit), then " + RERUN.lower(),
        ),
    ),
    Fix(
        "news",
        r"not finished after",
        "The labeling batches did not finish while the run waited.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
        (RERUN + " (labels this month again, about $3).",),
    ),
    Fix(
        "news",
        r"bridge sample",
        "The labeling model in models.yml is not the one that labeled the history.",
        "News is not extended until a bridge sample shows the new model agrees.",
        ("Either put the old model back in models.yml, or have Claude run a bridge sample.",),
        claude=True,
    ),
    Fix(
        "search",
        r"search pulls have not arrived",
        "Last month's Google Trends pulls have not arrived. They run on your Mac (an hourly "
        "background job, `v3/pipeline/tools/trends/monthly.sh`), so either the Mac was off or "
        "asleep most of the month, the job is not installed, or Google blocked it every time "
        "it tried.",
        "Search still shows its last figures, and hides itself at the next monthly refresh "
        "unless new pulls arrive before then.",
        (
            "Leave the Mac on and awake, signed in, for two days: the job pulls by itself when "
            "it can, and it needs two pulls of each request at least 20 hours apart.",
            "If the issue is still open after that, open the OurCityHealth project and ask "
            "Claude to check the Mac's search job and its log "
            "(`~/Library/Application Support/och-search/monthly.log`).",
        ),
        claude=True,
    ),
    Fix(
        "publish",
        r"not permitted to create or approve pull requests",
        "GitHub would not let the run open its data pull request.",
        "The refreshed data sit on the run's branch; the site is unchanged.",
        (
            f"Open {ACTIONS_SETTINGS}, under Workflow permissions tick **Allow GitHub Actions "
            "to create and approve pull requests**, and Save.",
            RERUN,
        ),
    ),
)

CATCH_ALL = {
    "official": (
        "Fetching official statistics failed.",
        "Official figures keep last month's values; each hides itself once past its update.",
    ),
    "official-check": (
        "The check of ten random values against the publishers failed to run.",
        "The data pull request does not merge itself.",
    ),
    "news": (
        "Adding this month's news failed.",
        "News keeps last month's figures and hides itself once it is past its expected update.",
    ),
    "search": (
        "Building search figures failed.",
        "Search keeps its last figures and hides itself once it is past its expected update.",
    ),
    "build": (
        "Building the data files failed.",
        "The data pull request does not merge itself. The site keeps last month's data, and "
        "nothing stale can be hidden until this is fixed.",
    ),
    "tests": (
        "The pipeline tests failed on the refreshed data.",
        "The data pull request does not merge itself. The site keeps last month's data.",
    ),
    "site": (
        "The site did not build, or a number or link on it failed its check.",
        "The data pull request does not merge itself. The site keeps last month's data.",
    ),
    "publish": (
        "The run could not push its branch, open its pull request or merge it.",
        "The site is unchanged.",
    ),
}


def lookup(step: str, log: str) -> Fix:
    for f in CATALOGUE:
        if f.step == step and re.search(f.pattern, log):
            return f
    broke, effect = CATCH_ALL.get(step, (f"The {step} step failed.", "See the log."))
    return Fix(step, "", broke, effect, (RERUN + " If it fails again, ask Claude.",), claude=True)


def claude_prompt(step: str, issue_hint: str) -> str:
    return (
        "In the OurCityHealth project: the monthly refresh failed at the "
        f"`{step}` step ({issue_hint}). Read the issue and its log, fix the cause on a branch "
        "from v3 with a draft pull request, and re-run the refresh."
    )
