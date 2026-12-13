#!/bin/bash
# The monthly Google Trends refresh for v3 search, on Cayden's Mac. launchd runs it every hour
# (launchd/com.ourcityhealth.search-monthly.plist, installed by install_monthly.sh). Each run
# does at most one round of pulls and then decides what comes next, so a Mac that sleeps, a
# Google block or a lost network only delays it.
#
# What it does, in order (all in its own git worktree, never in the checkout you work in):
#   1. Picks the month to pull: last month from the 3rd on, else the month before.
#   2. Works on branch search/pulls-<month>, made from the data branch (main once v3 has
#      launched, v3 until then), and rolls the plan's range to that month (`search roll`).
#   3. Pulls one round of up to 40 requests through Ego Lite (run_round.sh): shared requests
#      first, then each set's own request, two pulls each at least 20 hours apart. Commits and
#      pushes them.
#   4. Once every shared request has its two pulls: rebuilds the search files and v3/data,
#      validates them, and opens a pull request into the data branch.
#   5. When the pull request's checks pass and it changes only data, merges it (into main only
#      if auto_merge_main is true in config/refresh.yml). At most one merge a day, so the
#      later pulls of each set's own request land in a few pull requests, not dozens.
#   6. Opens a GitHub issue labeled `refresh` when the build fails, when the pull request's
#      checks fail, or when the shared pulls are not done by the 12th.
#
# Commits are Cayden's (noreply address) and carry no other credit line.
#
# Settings (the plist sets them): OCH_SEARCH_WT (the worktree, default ~/Code/och-search),
# OCH_SEARCH_REPO (the main checkout it is made from, default ~/Code/OurCityHealth),
# OCH_SEARCH_STATE (logs and state, default ~/Library/Application Support/och-search).
set -u
export PYTHONUTF8=1

REPO="${OCH_SEARCH_REPO:-$HOME/Code/OurCityHealth}"
WT="${OCH_SEARCH_WT:-$HOME/Code/och-search}"
STATE="${OCH_SEARCH_STATE:-$HOME/Library/Application Support/och-search}"
ROUND_SIZE="${OCH_SEARCH_ROUND:-40}"
MAINTAINER="CaydenAuyang"
NAME="Cayden Auyang"
EMAIL="69507240+CaydenAuyang@users.noreply.github.com"
export GIT_AUTHOR_NAME="$NAME" GIT_AUTHOR_EMAIL="$EMAIL" GIT_COMMITTER_NAME="$NAME" GIT_COMMITTER_EMAIL="$EMAIL"

mkdir -p "$STATE"
# The script lives in the worktree it checks branches out in, and bash reads a script as it
# runs, so it runs from a copy.
if [ -z "${OCH_SEARCH_COPY:-}" ]; then
  cp "$0" "$STATE/monthly-run.sh"
  OCH_SEARCH_COPY=1 exec /bin/bash "$STATE/monthly-run.sh"
fi
LOG="$STATE/monthly.log"
exec >>"$LOG" 2>&1
say() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

# One run at a time. A lock older than six hours is from a run that died.
LOCK="$STATE/lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then
    say "removing a stale lock"
    rmdir "$LOCK" && mkdir "$LOCK" || exit 0
  else
    exit 0
  fi
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

now="$(date -u +%s)"
if [ -f "$STATE/backoff_until" ] && [ "$now" -lt "$(cat "$STATE/backoff_until")" ]; then
  exit 0
fi

# ------------------------------------------------------------------ helpers
issue() { # issue <title> <body>: open it once; a repeat while it is open adds a comment, at most daily
  local title="$1" body="$2" n mark
  mark="$STATE/issued-$(printf '%s' "$title" | shasum | cut -c1-12)"
  if [ -n "$(find "$mark" -mmin -1440 2>/dev/null)" ]; then return 0; fi
  touch "$mark"
  n="$(gh issue list --repo CaydenAuyang/OurCityHealth --label refresh --state open \
        --search "in:title \"$title\"" --json number,title \
        --jq ".[] | select(.title == \"$title\") | .number" 2>/dev/null | head -n 1)"
  if [ -n "$n" ]; then
    gh issue comment "$n" --repo CaydenAuyang/OurCityHealth --body "$body" >/dev/null
  else
    gh issue create --repo CaydenAuyang/OurCityHealth --label refresh --assignee "$MAINTAINER" \
      --title "$title" --body "$body" >/dev/null
  fi
  say "issue: $title"
}
log_tail() { tail -n 40 "$1" 2>/dev/null | sed 's/^/    /'; }
backoff() { echo $(( $(date -u +%s) + $1 )) >"$STATE/backoff_until"; say "backing off $1 s"; }
fail_note() {
  printf '%s\n\n%s\n\n%s\n' "$1" \
    "Search keeps its last figures and hides itself once it is past its expected update." \
    "Open the OurCityHealth project and ask Claude to check the Mac's search job. The log is at \`$LOG\` on the Mac."
}

# ------------------------------------------------------------------ 1. the month
read -r MONTH DAY < <(python3 - <<'PY'
import datetime as d, os
t = os.environ.get("OCH_SEARCH_TODAY")  # a date to run as (YYYY-MM-DD); the tests set it
t = d.date.fromisoformat(t) if t else d.datetime.now(d.timezone.utc).date()
back = 1 if t.day >= 3 else 2
y, m = t.year, t.month - back
while m < 1:
    y, m = y - 1, m + 12
print(f"{y}-{m:02d}", t.day)
PY
)
BR="search/pulls-$MONTH"

# ------------------------------------------------------------------ 2. branch and plan
if [ ! -d "$WT/.git" ] && [ ! -f "$WT/.git" ]; then
  git -C "$REPO" worktree add --detach "$WT" >/dev/null || { say "cannot make the worktree"; exit 1; }
fi
cd "$WT" || exit 1
# Pulls a run downloaded but did not get to commit (the Mac slept or the run was stopped) are
# committed to the branch they were made on, never thrown away.
CUR="$(git symbolic-ref -q --short HEAD || true)"
case "$CUR" in search/pulls-*)
  git add v3/pipeline/inputs/search/raw
  if ! git diff --cached --quiet; then git commit -q -m "Search: Trends round (recovered pulls)"; fi
  git push -q -u origin "$CUR" 2>>"$LOG" || true ;;
esac
if ! git fetch -q --prune origin 2>>"$LOG"; then say "fetch failed (network?)"; backoff 600; exit 0; fi
# The data branch: main once v3 has launched there, v3 until then.
if git cat-file -e origin/main:v3/pipeline/config/release.yml 2>/dev/null; then BASE=main; else BASE=v3; fi

git reset -q --hard && git clean -qfd -- v3/pipeline/staged/search v3/data
if git rev-parse -q --verify "origin/$BR" >/dev/null; then
  git checkout -q -B "$BR" "origin/$BR"
  if ! git merge-base --is-ancestor "origin/$BASE" HEAD; then
    if ! git merge -q --no-edit "origin/$BASE"; then
      git merge --abort
      issue "Monthly refresh: search branch conflicts with $BASE" \
        "$(fail_note "The branch \`$BR\` no longer merges cleanly with \`$BASE\`.")"
      backoff 21600; exit 1
    fi
  fi
else
  git checkout -q -B "$BR" "origin/$BASE"
fi
P="$WT/v3/pipeline"

# A Python with the pipeline installed, remade when its requirements change.
VENV="$STATE/venv"
PY="$VENV/bin/python"
REQ="$(shasum "$P/pyproject.toml" | cut -c1-16)"
if [ ! -x "$PY" ] || [ "$(cat "$STATE/venv.req" 2>/dev/null)" != "$REQ" ]; then
  say "making the Python environment"
  rm -rf "$VENV" && "${OCH_PYTHON:-python3}" -m venv "$VENV" && "$PY" -m pip -q install -e "$P" \
    && echo "$REQ" >"$STATE/venv.req" || { say "pip install failed"; backoff 3600; exit 1; }
fi
# The editable install points at the worktree, so the pipeline run is always this branch's.
och() { (cd "$P" && "$PY" -m och_pipeline "$@"); }

WINDOW="$(och search progress | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["window"])')"
if [[ "$WINDOW" < "$MONTH" ]]; then
  och search roll --through "$MONTH" || { say "roll failed"; exit 1; }
  git add v3/pipeline/config/search/pulls.yml v3/pipeline/inputs/search/plan.json
  git commit -q -m "Search: pull Google Trends through $MONTH"
  say "rolled the plan to $MONTH"
fi

# ------------------------------------------------------------------ 3. one round
export OCH_PULLS_MIN_ONLY=1
DUE="$(python3 "$P/tools/trends/due_jobs.py" "$P" 0 | wc -l | tr -d ' ')"
if [ "$DUE" -gt 0 ]; then
  if [ -x "$P/tools/trends/local/space.sh" ]; then "$P/tools/trends/local/space.sh" || true; fi
  say "round: $DUE due, up to $ROUND_SIZE"
  bash "$P/tools/trends/run_round.sh" "$ROUND_SIZE"
  rc=$?
  git add v3/pipeline/inputs/search/raw
  n="$(git diff --cached --name-only -- v3/pipeline/inputs/search/raw | grep -c '\.csv$')"
  if [ "$n" -gt 0 ]; then git commit -q -m "Search: Trends round ($n pulls)"; fi
  [ "$rc" -eq 2 ] && backoff 10800   # blocked or a page that did not load: three hours
fi
git push -q -u origin "$BR" 2>>"$LOG" || say "push failed; next run retries"

# ------------------------------------------------------------------ 4. build and pull request
read -r SHARE_DONE SHARE_ALL < <(och search progress | "$PY" -c \
  'import json,sys; p=json.load(sys.stdin)["share"]; print(p["enough"], p["jobs"])')
if [ "$SHARE_DONE" -lt "$SHARE_ALL" ]; then
  say "shared requests with two pulls in $MONTH: $SHARE_DONE of $SHARE_ALL"
  if [ "$DAY" -ge 12 ] && [ ! -f "$STATE/behind-$MONTH" ]; then
    issue "Monthly refresh: search pulls for $MONTH are behind" \
      "$(fail_note "By the 12th only $SHARE_DONE of $SHARE_ALL shared Google Trends requests have their two pulls for $MONTH. The Mac was off or asleep most of the month, or Google kept blocking it.")"
    touch "$STATE/behind-$MONTH"
  fi
  exit 0
fi

BUILD_LOG="$STATE/build.log"
if ! { och search build && och build && och validate; } >"$BUILD_LOG" 2>&1; then
  issue "Monthly refresh: search build failed" \
    "$(fail_note "Rebuilding search and v3/data from the $MONTH pulls failed. Last lines:")

$(log_tail "$BUILD_LOG")"
  backoff 21600; exit 1
fi
git add v3/pipeline/staged/search v3/data
if ! git diff --cached --quiet; then
  git commit -q -m "Search: data through $MONTH"
  git push -q -u origin "$BR" 2>>"$LOG" || { say "push failed"; exit 0; }
fi
if git diff --quiet "origin/$BASE" HEAD -- v3/data v3/pipeline/staged/search; then
  exit 0   # nothing for the site yet
fi

PR="$(gh pr list --repo CaydenAuyang/OurCityHealth --head "$BR" --state open --json number --jq '.[0].number // empty')"
LAST_MERGE="$(cat "$STATE/last_merge" 2>/dev/null || echo 0)"
if [ -z "$PR" ]; then
  # After a merge, the next pull request waits a day unless every pull of the month is in.
  if [ "$DUE" -gt 0 ] && [ $(( $(date -u +%s) - LAST_MERGE )) -lt 86400 ]; then exit 0; fi
  BODY="Google Trends pulls for $MONTH from the monthly job on the Mac (\`v3/pipeline/tools/trends/monthly.sh\`), with the search files and \`v3/data\` rebuilt from them. Only data and the pull plan change. It merges itself when its checks pass."
  gh pr create --repo CaydenAuyang/OurCityHealth --base "$BASE" --head "$BR" \
    --title "Search: Google Trends data through $MONTH" --body "$BODY" >/dev/null \
    || { say "could not open the pull request"; exit 1; }
  say "opened the pull request"
  exit 0
fi

# ------------------------------------------------------------------ 5. merge
CHECKS="$(gh pr checks "$PR" --repo CaydenAuyang/OurCityHealth 2>&1)"
rc=$?
case "$CHECKS" in *"no checks reported"*) rc=8 ;; esac
case $rc in
  0) ;;
  8) say "pull request $PR: checks running"; exit 0 ;;
  *)
    issue "Monthly refresh: search data pull request failed its checks" \
      "$(fail_note "Pull request #$PR (search data through $MONTH) failed a check, so it did not merge. Open it to see which.")"
    exit 1 ;;
esac
# Data only: anything else waits for a person.
OTHER="$(git diff --name-only "origin/$BASE"...HEAD | grep -v -E '^v3/data/|^v3/pipeline/staged/search/|^v3/pipeline/inputs/search/|^v3/pipeline/config/search/pulls\.yml$' || true)"
if [ -n "$OTHER" ]; then say "pull request $PR changes more than data; left open"; exit 0; fi
if [ "$BASE" = main ]; then
  AUTO="$(git show "origin/$BASE:v3/pipeline/config/refresh.yml" | "$PY" -c 'import sys,yaml; print(bool(yaml.safe_load(sys.stdin).get("auto_merge_main")))')"
  if [ "$AUTO" != True ]; then say "auto_merge_main is off; pull request $PR left open"; exit 0; fi
fi
if gh pr merge "$PR" --repo CaydenAuyang/OurCityHealth --squash \
     --subject "Search: Google Trends data through $MONTH (#$PR)" --body "" >/dev/null; then
  date -u +%s >"$STATE/last_merge"
  say "merged pull request $PR"
  # The next run starts the branch again from the data branch, which now holds these pulls.
  git push -q origin --delete "$BR" 2>>"$LOG" || true
else
  issue "Monthly refresh: search data pull request did not merge" \
    "$(fail_note "Pull request #$PR passed its checks but GitHub refused the merge.")"
fi
