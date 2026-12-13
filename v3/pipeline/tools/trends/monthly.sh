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
#      later pulls of each set's own request land in a few pull requests, not dozens. This is
#      looked at early in a run, before step 3: each round's pulls are pushed to the pull
#      request and start its checks again, so after the round there is never a passed check
#      to act on while requests are still due.
#   6. Opens a GitHub issue labeled `refresh` when the build fails, when the pull request's
#      checks fail, when the plan cannot be read, when pushes keep failing, or when the
#      shared pulls are not done by the 12th.
#
# What it merges: only a pull request from this repository's own branch (a fork can open one
# from a branch of the same name), only at the commit whose checks and files this run read,
# and only when that commit changes nothing but data, pulls and the plan.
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
GH_REPO="$MAINTAINER/OurCityHealth"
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
issue() { # issue <title> <body>: open it once; a repeat while it is open adds a comment, at most daily.
          # Returns 1 when GitHub did not take it.
  local title="$1" body="$2" n mark home_mark='~'
  mark="$STATE/issued-$(printf '%s' "$title" | shasum | cut -c1-12)"
  if [ -n "$(find "$mark" -mmin -1440 2>/dev/null)" ]; then return 0; fi
  # Issues are public: paths are written from the home folder on, not with its name.
  body="${body//$HOME/$home_mark}"
  n="$(gh issue list --repo "$GH_REPO" --label refresh --state open \
        --search "in:title \"$title\"" --json number,title \
        --jq ".[] | select(.title == \"$title\") | .number" 2>/dev/null | head -n 1)"
  if [ -n "$n" ]; then
    gh issue comment "$n" --repo "$GH_REPO" --body "$body" >/dev/null 2>>"$LOG" || return 1
  else
    gh issue create --repo "$GH_REPO" --label refresh --assignee "$MAINTAINER" \
      --title "$title" --body "$body" >/dev/null 2>>"$LOG" || return 1
  fi
  touch "$mark"   # only once it was said: an issue GitHub did not take is tried again next run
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
  if ! git diff --cached --quiet; then git commit -q -m "Search: Trends round (recovered pulls)"; fi ;;
esac
if ! git fetch -q --prune origin 2>>"$LOG"; then say "fetch failed (network?)"; backoff 600; exit 0; fi
# The data branch: main once v3 has launched there, v3 until then.
if git cat-file -e origin/main:v3/pipeline/config/release.yml 2>/dev/null; then BASE=main; else BASE=v3; fi
# An earlier month's branch that holds pulls the data branch lacks is pushed as it is, so they
# are not on this Mac alone. This month's branch is pushed below, after the round.
case "$CUR" in search/pulls-*)
  if [ "$CUR" != "$BR" ] && [ -n "$(git rev-list -n 1 "origin/$BASE..$CUR")" ]; then
    git push -q -u origin "$CUR" 2>>"$LOG" || say "push of $CUR failed"
  fi ;;
esac

git reset -q --hard && git clean -qfd -- v3/pipeline/staged/search v3/data
take_in() { # take_in <ref>: merge it into the branch; a conflict opens an issue and ends the run
  git merge-base --is-ancestor "$1" HEAD && return 0
  if ! git merge -q --no-edit "$1"; then
    git merge --abort
    issue "Monthly refresh: search branch conflicts with $BASE" \
      "$(fail_note "The branch \`$BR\` no longer merges cleanly with \`${1#origin/}\`.")"
    backoff 21600; exit 1
  fi
}
# The branch as this Mac has it is kept and the origin's is merged into it. A round whose push
# failed is on this Mac alone, and putting the origin's branch in its place would throw those
# pulls away and ask Google for them again.
if git rev-parse -q --verify "refs/heads/$BR" >/dev/null; then
  git checkout -q "$BR"
  if git rev-parse -q --verify "origin/$BR" >/dev/null; then take_in "origin/$BR"; fi
elif git rev-parse -q --verify "origin/$BR" >/dev/null; then
  git checkout -q -B "$BR" "origin/$BR"
else
  git checkout -q -B "$BR" "origin/$BASE"
fi
take_in "origin/$BASE"
# A branch that holds nothing the data branch lacks starts again from the data branch: its
# pull request was merged (by a person; this job starts it again itself, below).
start_again() {
  git checkout -q -B "$BR" "origin/$BASE"
  if git rev-parse -q --verify "origin/$BR" >/dev/null; then
    git push -q origin --delete "$BR" 2>>"$LOG" || true
    git fetch -q --prune origin 2>>"$LOG" || true
  fi
}
if [ "$(git rev-parse HEAD)" != "$(git rev-parse "origin/$BASE")" ] && git diff --quiet "origin/$BASE" HEAD; then
  start_again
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

# ------------------------------------------------------------------ 5. merge (looked at first)
own_pr() { # "<number> <head commit>" of the open pull request from this repository's own branch
  # --head goes by the branch's name alone, so a fork's branch of the same name is listed too.
  gh pr list --repo "$GH_REPO" --head "$BR" --base "$BASE" --state open \
    --json number,headRefOid,isCrossRepository,headRepositoryOwner \
    --jq '[.[] | select(.isCrossRepository == false and .headRepositoryOwner.login == "'"$MAINTAINER"'")][0]
          | select(. != null) | "\(.number) \(.headRefOid)"' 2>>"$LOG"
}
merge_open_pr() {
  local pr="" head="" checks rc other auto
  git rev-parse -q --verify "origin/$BR" >/dev/null || return 0
  read -r pr head < <(own_pr)
  [ -n "$pr" ] || return 0
  # Only the commit this run has in hand: the one just fetched, with the data branch in it.
  # Anything else is pushed below, and its checks are read by a later run.
  [ "$head" = "$(git rev-parse "origin/$BR")" ] && [ "$head" = "$(git rev-parse HEAD)" ] || return 0
  checks="$(gh pr checks "$pr" --repo "$GH_REPO" 2>&1)"
  rc=$?
  case "$checks" in *"no checks reported"*) rc=8 ;; esac
  case $rc in
    0) ;;
    8) say "pull request $pr: checks running"; return 0 ;;
    *)
      issue "Monthly refresh: search data pull request failed its checks" \
        "$(fail_note "Pull request #$pr (search data through $MONTH) failed a check, so it did not merge. Open it to see which.")"
      return 0 ;;
  esac
  # Data only: anything else waits for a person.
  other="$(git diff --name-only "origin/$BASE...$head" | grep -v -E '^v3/data/|^v3/pipeline/staged/search/|^v3/pipeline/inputs/search/|^v3/pipeline/config/search/pulls\.yml$' || true)"
  if [ -n "$other" ]; then say "pull request $pr changes more than data; left open"; return 0; fi
  if [ "$BASE" = main ]; then
    auto="$(git show "origin/$BASE:v3/pipeline/config/refresh.yml" | "$PY" -c 'import sys,yaml; print(bool(yaml.safe_load(sys.stdin).get("auto_merge_main")))')"
    if [ "$auto" != True ]; then say "auto_merge_main is off; pull request $pr left open"; return 0; fi
  fi
  # GitHub merges only if the pull request is still at the commit read above. A commit that
  # reached the branch since then has had neither its checks nor its files looked at.
  if gh pr merge "$pr" --repo "$GH_REPO" --squash --match-head-commit "$head" --author-email "$EMAIL" \
       --subject "Search: Google Trends data through $MONTH (#$pr)" --body "" >/dev/null 2>>"$LOG"; then
    date -u +%s >"$STATE/last_merge"
    say "merged pull request $pr at $head"
    git fetch -q --prune origin 2>>"$LOG" || true
    # The branch starts again from the data branch, which now holds these pulls.
    start_again
  elif [ "$(own_pr | cut -d' ' -f2)" != "$head" ]; then
    say "pull request $pr moved while it was being merged; left for the next run"
  else
    issue "Monthly refresh: search data pull request did not merge" \
      "$(fail_note "Pull request #$pr passed its checks but GitHub refused the merge.")"
  fi
}
merge_open_pr

# What `search progress` says, read closed: a value that cannot be read ends the run with an
# issue. Going on without it would roll the plan, build and open a pull request blind.
# What the two plan commands print goes to a file of its own, and an issue quotes only that
# file: the job's whole log also holds what the browser round printed, and issues are public.
PLAN_LOG="$STATE/plan.log"
progress() { # progress <python expression over p>
  och search progress 2>"$PLAN_LOG" | "$PY" -c "import json,sys; p=json.load(sys.stdin); print($1)" 2>>"$PLAN_LOG"
}
no_plan() {
  say "search progress could not be read"
  issue "Monthly refresh: the search job cannot read its pull plan" \
    "$(fail_note "\`python -m och_pipeline search progress\` gave no answer the job could use, so this run pulled, built and merged nothing. What it printed, last lines:")

$(log_tail "$PLAN_LOG")"
  backoff 21600; exit 1
}
WINDOW="$(progress 'p["window"]')"
case "$WINDOW" in [0-9][0-9][0-9][0-9]-[0-9][0-9]) ;; *) no_plan ;; esac
if [[ "$WINDOW" < "$MONTH" ]]; then
  if ! och search roll --through "$MONTH" >"$PLAN_LOG" 2>&1; then
    say "roll failed"
    issue "Monthly refresh: the search plan could not be moved to $MONTH" \
      "$(fail_note "\`python -m och_pipeline search roll --through $MONTH\` failed, so nothing is pulled for $MONTH. What it printed, last lines:")

$(log_tail "$PLAN_LOG")"
    backoff 21600; exit 1
  fi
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
push_branch() { # push the branch if it holds anything the origin lacks; 1 when the push failed
  if [ "$(git rev-parse HEAD)" = "$(git rev-parse -q --verify "origin/$BR" || git rev-parse "origin/$BASE")" ]; then
    return 0
  fi
  if git push -q -u origin "$BR" 2>>"$LOG"; then rm -f "$STATE/push_failed"; return 0; fi
  # The pulls stay on this Mac's branch and go up with the next push that works.
  [ -f "$STATE/push_failed" ] || date -u +%s >"$STATE/push_failed"
  say "push failed; next run retries"
  if [ $(( $(date -u +%s) - $(cat "$STATE/push_failed") )) -ge 21600 ]; then
    issue "Monthly refresh: the search job cannot push to GitHub" \
      "$(fail_note "Pushes of \`$BR\` have failed for six hours or more. The pulls made since are on the Mac only. Most often the Mac's GitHub sign-in has expired.")"
  fi
  return 1
}
push_branch

# ------------------------------------------------------------------ 4. build and pull request
SHARE_DONE="" SHARE_ALL=""
read -r SHARE_DONE SHARE_ALL < <(progress 'int(p["share"]["enough"]), int(p["share"]["jobs"])')
case "$SHARE_DONE$SHARE_ALL" in ''|*[!0-9]*) no_plan ;; esac
if [ -z "$SHARE_ALL" ]; then no_plan; fi
if [ "$SHARE_DONE" -lt "$SHARE_ALL" ]; then
  say "shared requests with two pulls in $MONTH: $SHARE_DONE of $SHARE_ALL"
  if [ "$DAY" -ge 12 ] && [ ! -f "$STATE/behind-$MONTH" ]; then
    # Marked as said only once GitHub took it, or the month's one warning could be lost.
    issue "Monthly refresh: search pulls for $MONTH are behind" \
      "$(fail_note "By the 12th only $SHARE_DONE of $SHARE_ALL shared Google Trends requests have their two pulls for $MONTH. The Mac was off or asleep most of the month, or Google kept blocking it.")" \
      && touch "$STATE/behind-$MONTH"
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
fi
push_branch || exit 0
if git diff --quiet "origin/$BASE" HEAD -- v3/data v3/pipeline/staged/search; then
  exit 0   # nothing for the site yet
fi

PR=""
read -r PR _ < <(own_pr)
LAST_MERGE="$(cat "$STATE/last_merge" 2>/dev/null || echo 0)"
if [ -z "$PR" ]; then
  # After a merge, the next pull request waits a day unless every pull of the month is in.
  if [ "$DUE" -gt 0 ] && [ $(( $(date -u +%s) - LAST_MERGE )) -lt 86400 ]; then exit 0; fi
  BODY="Google Trends pulls for $MONTH from the monthly job on the Mac (\`v3/pipeline/tools/trends/monthly.sh\`), with the search files and \`v3/data\` rebuilt from them. Only data and the pull plan change. It merges itself when its checks pass."
  gh pr create --repo "$GH_REPO" --base "$BASE" --head "$BR" \
    --title "Search: Google Trends data through $MONTH" --body "$BODY" >/dev/null \
    || { say "could not open the pull request"; exit 1; }
  say "opened the pull request"
fi
# The pull request's checks are read by the next run, before its round (step 5, above).
