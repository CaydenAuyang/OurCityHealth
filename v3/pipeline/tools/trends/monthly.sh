#!/bin/bash
# The monthly Google Trends refresh for v3 search, on Cayden's Mac. launchd runs it every hour
# (launchd/com.ourcityhealth.search-monthly.plist, installed by install_monthly.sh). Each run
# does at most one round of downloads and then decides what comes next, so a Mac that sleeps,
# a Google block or a lost network only delays it.
#
#   bash monthly.sh             one run, as launchd starts it
#   bash monthly.sh --dry-run   downloads nothing, pushes nothing, commits nothing, opens and
#                               merges nothing, and prints what a run would do now
#
# Every date here is UTC: the month to pull, "from the 3rd", the 12th, the day between two
# merges. The Mac moves between time zones, and a job that went by its clock would change
# month, and so branch, at a different hour in each of them. The moments in the manifest
# and the staging point are UTC too.
#
# What a run does, in order (all in its own git worktree, never in the checkout you work in):
#   1. Picks the month to pull: last month from the 3rd on, else the month before.
#   2. Works on branch search/pulls-<month>, made from the data branch (main once v3 has
#      launched there, v3 until then), and rolls the plan's range to that month (`search
#      roll`). The origin's branch is taken in only while it changes nothing but data.
#   3. Runs the Ego Lite Space step (tools/trends/local/space.sh, which install_monthly.sh
#      takes from the old loop), then one round of up to 40 downloads (run_round.sh): shared
#      requests first, then each set's own request, two downloads each at least 20 hours
#      apart. Commits and pushes them. Without a Space step that works it downloads nothing.
#   4. Once every shared request is settled (two downloads of the month, or two "not enough
#      data" answers), or from the 12th on with whatever is complete: stages the downloads
#      (`search stage`), rebuilds v3/data, validates it, and opens a pull request into the
#      data branch. The pull request says what the downloads change for search, city by city.
#   5. When the pull request's checks pass and it changes only data, merges it (into main only
#      if auto_merge_main is true in config/refresh.yml). At most one merge a day, so the
#      later downloads of each set's own request land in a few pull requests, not dozens.
#      This is looked at early in a run, before step 3: each round's downloads are pushed to
#      the pull request and start its checks again, so after the round there is never a
#      passed check to act on while requests are still due.
#   6. Opens a GitHub issue labeled `refresh` when the build fails, when the pull request's
#      checks fail twice on the same commit, when the plan cannot be read, when the Space step
#      is missing or keeps failing, when pushes keep failing, when a branch holds changes
#      that are not data, or when the shared downloads are not done by the 12th.
#
# Which rule a download enters under (v3/docs/DECISIONS.md, "Search refreshes itself monthly
# on the Mac"): it is read only once `search stage` has taken it in; from then it counts for
# its area's start month, whatever month it was made for; and its values are averaged only
# with downloads of the same range.
#
# What it merges: only a pull request from this repository's own branch (a fork can open one
# from a branch of the same name), only at the commit whose checks and files this run read,
# and only when that commit changes nothing but data, downloads and the plan, and nothing in
# pulls.yml but the range and the staging point.
#
# Commits are Cayden's (noreply address) and carry no other credit line.
#
# Settings (the launchd file sets them): OCH_SEARCH_REPO (the checkout the worktree is made
# from), OCH_SEARCH_WT (the worktree, default ~/Code/och-search), OCH_SEARCH_STATE (logs and
# state, default ~/Library/Application Support/och-search), OCH_SEARCH_ROUND (downloads a
# round, default 40), OCH_SEARCH_DRY_RUN=1 (the same as --dry-run).
set -u
export PYTHONUTF8=1

DRY="${OCH_SEARCH_DRY_RUN:-0}"
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    *) echo "monthly.sh: unknown argument: $arg (the only one is --dry-run)" >&2; exit 64 ;;
  esac
done

REPO="${OCH_SEARCH_REPO:-$HOME/Code/OurCityHealth}"
WT="${OCH_SEARCH_WT:-$HOME/Code/och-search}"
STATE="${OCH_SEARCH_STATE:-$HOME/Library/Application Support/och-search}"
ROUND_SIZE="${OCH_SEARCH_ROUND:-40}"
EGO="${EGO_BROWSER:-$HOME/.local/bin/ego-browser}"
MAINTAINER="CaydenAuyang"
GH_REPO="$MAINTAINER/OurCityHealth"
NAME="Cayden Auyang"
EMAIL="69507240+CaydenAuyang@users.noreply.github.com"
export GIT_AUTHOR_NAME="$NAME" GIT_AUTHOR_EMAIL="$EMAIL" GIT_COMMITTER_NAME="$NAME" GIT_COMMITTER_EMAIL="$EMAIL"
P="$WT/v3/pipeline"
RAW="v3/pipeline/inputs/search/raw"
PULLS_YML="v3/pipeline/config/search/pulls.yml"
# What the job's own branch may change, and so what it merges by itself.
DATA_RE='^v3/data/|^v3/pipeline/staged/search/|^v3/pipeline/inputs/search/|^v3/pipeline/config/search/pulls\.yml$'

# ------------------------------------------------------------------ 1. the month (UTC)
read -r MONTH DAY TODAY < <(python3 - <<'PY'
import datetime as d, os
t = os.environ.get("OCH_SEARCH_TODAY")  # a date to run as (YYYY-MM-DD); the tests set it
t = d.date.fromisoformat(t) if t else d.datetime.now(d.timezone.utc).date()
back = 1 if t.day >= 3 else 2
y, m = t.year, t.month - back
while m < 1:
    y, m = y - 1, m + 12
print(f"{y}-{m:02d}", t.day, t.isoformat())
PY
)
case "$MONTH" in [0-9][0-9][0-9][0-9]-[0-9][0-9]) ;; *) echo "monthly.sh: cannot tell the month (python3?)" >&2; exit 1 ;; esac
BR="search/pulls-$MONTH"

# ------------------------------------------------------------------ helpers both modes use
data_branch() { # main once v3 has launched there, v3 until then
  if git cat-file -e origin/main:v3/pipeline/config/release.yml 2>/dev/null; then echo main; else echo v3; fi
}
not_data() { # not_data <git diff range>: the files it changes that are not data
  git diff --name-only "$1" | grep -v -E "$DATA_RE" || true
}
pulls_yml_fixed() { # pulls_yml_fixed <ref>: pulls.yml with the two lines the job moves blanked
  git show "$1:$PULLS_YML" 2>/dev/null | sed -E \
    -e 's/^date_range: "[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{4}-[0-9]{2}-[0-9]{2}"[[:space:]]*$/date_range: moved/' \
    -e 's/^staged_through: "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"[[:space:]]*$/staged_through: moved/'
}
window_at() { # window_at <ref>: the month the plan's range ends in, as committed there
  git show "$1:$PULLS_YML" 2>/dev/null \
    | sed -n -E 's/^date_range: "[0-9]{4}-[0-9]{2}-[0-9]{2} ([0-9]{4}-[0-9]{2})-[0-9]{2}"[[:space:]]*$/\1/p' | head -n 1
}
own_pr() { # "<number> <head commit>" of the open pull request from this repository's own branch
  # --head goes by the branch's name alone, so a fork's branch of the same name is listed too.
  gh pr list --repo "$GH_REPO" --head "$BR" --base "$BASE" --state open \
    --json number,headRefOid,isCrossRepository,headRepositoryOwner \
    --jq '[.[] | select(.isCrossRepository == false and .headRepositoryOwner.login == "'"$MAINTAINER"'")][0]
          | select(. != null) | "\(.number) \(.headRefOid)"' 2>>"$LOG"
}
checks_of() { # checks_of <pr>: pass | running | fail
  local out rc
  out="$(gh pr checks "$1" --repo "$GH_REPO" 2>&1)"
  rc=$?
  case "$out" in *"no checks reported"*) rc=8 ;; esac
  case $rc in 0) echo pass ;; 8) echo running ;; *) echo fail ;; esac
}
auto_merge_main() { # True or False: what config/refresh.yml on the data branch says
  git show "origin/$BASE:v3/pipeline/config/refresh.yml" 2>/dev/null \
    | sed -n -E 's/^auto_merge_main:[[:space:]]*(true|false)[[:space:]]*(#.*)?$/\1/p' | head -n 1
}

# ------------------------------------------------------------------ the dry run
if [ "$DRY" = 1 ]; then
  LOG=/dev/null
  export PYTHONDONTWRITEBYTECODE=1
  echo "Dry run. Nothing is downloaded from Google, committed, pushed, opened or merged, and no"
  echo "issue is written. It reads GitHub (git fetch, gh) and the folders below."
  echo
  echo "Today (UTC): $TODAY. Month to pull: $MONTH (last month from the 3rd on by UTC, else the month before)."
  if [ -e "$WT/.git" ]; then G="$WT"; echo "Worktree: $WT"
  else G="$REPO"; echo "Worktree: $WT is not there. A run would make it from $REPO."; fi
  if ! cd "$G" 2>/dev/null || ! git rev-parse --git-dir >/dev/null 2>&1; then
    echo "Cannot go on: $G is not a git checkout. Run install_monthly.sh first."
    exit 1
  fi
  if git fetch -q --prune origin 2>/dev/null; then echo "GitHub: fetched."
  else echo "GitHub: fetch failed (network, or the sign-in). What follows is from the last fetch."; fi
  BASE="$(data_branch)"
  echo "Data branch: $BASE. Working branch: $BR."
  TIP="origin/$BASE"; where="not started: a run would make it from origin/$BASE"
  if git rev-parse -q --verify "refs/heads/$BR" >/dev/null; then
    TIP="refs/heads/$BR"; where="on this Mac at $(git rev-parse --short "$TIP")"
    if git rev-parse -q --verify "origin/$BR" >/dev/null; then
      n="$(git rev-list --count "origin/$BR..$TIP")"
      where="$where, $n commit(s) not pushed"
    else
      where="$where, not on GitHub yet"
    fi
  elif git rev-parse -q --verify "origin/$BR" >/dev/null; then
    TIP="origin/$BR"; where="on GitHub at $(git rev-parse --short "$TIP"), not on this Mac yet"
  fi
  echo "  $BR is $where."
  if git rev-parse -q --verify "origin/$BR" >/dev/null; then
    other="$(not_data "origin/$BASE...origin/$BR")"
    if [ -n "$other" ]; then
      echo "  GitHub's $BR changes files that are not data. A run would leave it alone, open an issue and stop:"
      echo "$other" | sed 's/^/    /' | head -n 10
    fi
  fi
  if ! git merge-base --is-ancestor "origin/$BASE" "$TIP" 2>/dev/null; then
    echo "  A run would first merge origin/$BASE into it."
  fi
  if [ -e "$WT/.git" ]; then
    left="$(git -C "$WT" status --porcelain -- "$RAW" 2>/dev/null | grep -c . || true)"
    if [ "$left" -gt 0 ]; then echo "  $left download file(s) in the worktree are not committed yet. A run would commit them first."; fi
  fi
  WINDOW="$(window_at "$TIP")"
  JOBS="$(git show "$TIP:v3/pipeline/inputs/search/plan.json" 2>/dev/null | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["jobs"]))' 2>/dev/null || true)"
  ROLL=0
  case "$WINDOW" in
    [0-9][0-9][0-9][0-9]-[0-9][0-9])
      if [[ "$WINDOW" < "$MONTH" ]]; then
        ROLL=1
        echo "Plan: the range ends in $WINDOW. A run would move it to $MONTH (search roll) and commit that."
      else
        echo "Plan: the range ends in $WINDOW. Nothing to roll."
      fi ;;
    *) echo "Plan: the range in $PULLS_YML could not be read at $TIP. A run would open an issue and stop." ;;
  esac
  DUE=""
  if [ "$ROLL" = 1 ]; then
    DUE="${JOBS:-}"
  elif [ -e "$WT/.git" ] && [ "$(git -C "$WT" rev-parse HEAD 2>/dev/null)" = "$(git rev-parse "$TIP")" ]; then
    DUE="$(OCH_PULLS_MIN_ONLY=1 python3 "$P/tools/trends/due_jobs.py" "$P" 0 2>/dev/null | wc -l | tr -d ' ')"
  fi
  SPACE="$P/tools/trends/local/space.sh"
  if [ -x "$SPACE" ]; then space="present"; else space="MISSING: a run downloads nothing and opens an issue (install_monthly.sh puts it there)"; fi
  if [ -x "$EGO" ]; then ego="present"; else ego="MISSING at $EGO"; fi
  echo "Ego Lite: $ego. Space step (tools/trends/local/space.sh): $space."
  if [ -f "$STATE/backoff_until" ] && [ "$(date -u +%s)" -lt "$(cat "$STATE/backoff_until")" ]; then
    echo "Waiting: the last run backed off (a Google block or a failure) until $(python3 -c 'import datetime as d,sys; print(d.datetime.fromtimestamp(int(sys.argv[1]), d.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))' "$(cat "$STATE/backoff_until")"). A run before then does nothing."
  fi
  if [ -n "$DUE" ]; then
    if [ "$DUE" -gt 0 ]; then
      echo "Round: $DUE request(s) are due. A run would download up to $ROUND_SIZE of them through Ego Lite, commit them and push $BR."
    else
      echo "Round: no request is due right now (each needs two downloads at least 20 hours apart)."
    fi
  else
    echo "Round: the requests due cannot be counted until a run has checked the branch out."
  fi
  PY="$STATE/venv/bin/python"
  if [ "$ROLL" = 1 ]; then
    echo "Build: not yet. No shared request has its downloads for $MONTH."
  elif [ -x "$PY" ] && [ -e "$WT/.git" ] && [ "$(git -C "$WT" rev-parse HEAD 2>/dev/null)" = "$(git rev-parse "$TIP")" ]; then
    read -r S_SET S_ALL S_OK < <(cd "$P" && "$PY" -m och_pipeline search progress 2>/dev/null \
      | "$PY" -c 'import json,sys; p=json.load(sys.stdin)["share"]; print(int(p["settled"]), int(p["jobs"]), int(p["enough"]))' 2>/dev/null)
    if [ -z "${S_ALL:-}" ]; then
      echo "Build: search progress could not be read. A run would open an issue and stop."
    elif [ "$S_SET" -ge "$S_ALL" ] || { [ "$DAY" -ge 12 ] && [ "$S_OK" -gt 0 ]; }; then
      if [ "${DUE:-1}" = 0 ] && [ "$(cat "$STATE/built_tree" 2>/dev/null)" = "$(git rev-parse "$TIP^{tree}")" ]; then
        echo "Build: $S_SET of $S_ALL shared requests are settled. Nothing is new since the last build, so a run would not build again."
      else
        echo "Build: $S_SET of $S_ALL shared requests are settled. A run would stage the downloads (search stage), rebuild v3/data, validate, commit and push."
      fi
    else
      echo "Build: not yet. $S_SET of $S_ALL shared requests are settled."
    fi
  else
    echo "Build: cannot tell yet. The Python environment is made, and the branch checked out, by the first run."
  fi
  if command -v gh >/dev/null 2>&1; then
    pr="" head=""
    read -r pr head < <(own_pr)
    if [ -z "$pr" ]; then
      echo "Pull request: none open from $BR. A run opens one when the build changes v3/data (at most one merge a day)."
    else
      state="$(checks_of "$pr")"
      echo "Pull request: #$pr at $(printf '%s' "$head" | cut -c1-8), checks: $state."
      if [ "$head" != "$(git rev-parse -q --verify "$TIP")" ]; then
        echo "  It is not at this Mac's commit. A run would push first and read the checks next time."
      elif [ "$state" = pass ]; then
        other="$(not_data "origin/$BASE...$head")"
        if [ -n "$other" ]; then echo "  It changes more than data. A run would leave it open."
        elif [ "$(pulls_yml_fixed "origin/$BASE")" != "$(pulls_yml_fixed "$head")" ]; then echo "  It changes more of pulls.yml than the range and the staging point. A run would leave it open."
        elif [ "$BASE" = main ] && [ "$(auto_merge_main)" != true ]; then echo "  auto_merge_main is off. A run would leave it open."
        else echo "  A run would squash-merge it into $BASE."; fi
      elif [ "$state" = fail ]; then
        echo "  A run would start the failed checks once more, and open an issue if they fail again."
      else
        echo "  A run would wait for the checks."
      fi
    fi
  else
    echo "Pull request: gh is not on the PATH, so GitHub could not be asked."
  fi
  exit 0
fi

# ------------------------------------------------------------------ a real run
mkdir -p "$STATE"
# The script lives in the worktree it checks branches out in, and bash reads a script as it
# runs, so it runs from a copy.
if [ -z "${OCH_SEARCH_COPY:-}" ]; then
  cp "$0" "$STATE/monthly-run.sh"
  OCH_SEARCH_COPY=1 exec /bin/bash "$STATE/monthly-run.sh"
fi
LOG="$STATE/monthly.log"
if [ -f "$LOG" ] && [ "$(wc -c <"$LOG")" -gt 5000000 ]; then mv -f "$LOG" "$LOG.1"; fi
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
# Marks of things said or tried long ago.
find "$STATE" -maxdepth 1 \( -name 'issued-*' -o -name 'behind-*' -o -name 'rerun-*' -o -name 'pr-body-*' \) -mtime +60 -delete 2>/dev/null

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
since() { # since <file>: seconds since the moment written in it, or 0 when it is not there
  if [ -f "$1" ]; then echo $(( $(date -u +%s) - $(cat "$1") )); else echo 0; fi
}

# ------------------------------------------------------------------ 2. branch and plan
if [ ! -d "$WT/.git" ] && [ ! -f "$WT/.git" ]; then
  git -C "$REPO" worktree add --detach "$WT" >/dev/null || { say "cannot make the worktree"; exit 1; }
fi
cd "$WT" || exit 1

tidy_raw() { # leave only what a finished download leaves: whole files, each with its row
  local f rel lost manifest="$WT/$RAW/manifest.csv"
  # A download is written once. A committed file that changed or went missing is put back.
  git ls-files -m -d -- "$RAW" | grep -v '/manifest\.csv$' | while IFS= read -r f; do
    git checkout -q -- "$f" && say "put back a committed download that had changed: ${f#"$RAW"/}"
  done
  if [ -f "$manifest" ]; then
    # Rows are only ever added. A manifest that lost lines (a full disk) is put back.
    lost="$(git diff --numstat -- "$RAW/manifest.csv" | cut -f2)"
    if [ -n "$lost" ] && [ "$lost" != 0 ]; then
      git checkout -q -- "$RAW/manifest.csv" && say "the manifest had lost lines; put the committed one back"
    fi
    # A last row cut off in the middle is dropped; its download, if there is one, is set aside below.
    python3 - "$manifest" <<'PY' && say "dropped a manifest row that was cut off"
import sys
path = sys.argv[1]
data = open(path, "rb").read()
if not data or data.endswith(b"\n"):
    sys.exit(1)
open(path, "wb").write(data[: data.rfind(b"\n") + 1])
PY
  fi
  # A file the manifest does not list (a download that did not finish) is set aside, not
  # committed and not deleted.
  git ls-files --others --exclude-standard -- "$RAW" | while IFS= read -r f; do
    rel="${f#"$RAW"/}"
    if ! grep -q -F -- ",$rel," "$manifest" 2>/dev/null; then
      mkdir -p "$STATE/strays"
      mv -f "$WT/$f" "$STATE/strays/$(date -u +%Y%m%dT%H%M%SZ)-$(printf '%s' "$rel" | tr '/' '_')" \
        && say "set aside a file the manifest does not list: $rel"
    fi
  done
}
commit_raw() { # commit_raw <message with %d for the count>
  local n
  tidy_raw
  git add -- "$RAW"
  n="$(git diff --cached --name-only -- "$RAW" | grep '\.csv$' | grep -v -c '/manifest\.csv$' || true)"
  if ! git diff --cached --quiet; then
    # shellcheck disable=SC2059  # the message is this script's own
    git commit -q -m "$(printf "$1" "$n")"
  fi
}

# Downloads a run made but did not get to commit (the Mac slept or the run was stopped) are
# committed to the branch they were made on, never thrown away.
CUR="$(git symbolic-ref -q --short HEAD || true)"
case "$CUR" in search/pulls-*) commit_raw "Search: Trends round (recovered, %d downloads)" ;; esac
if ! git fetch -q --prune origin 2>>"$LOG"; then say "fetch failed (network?)"; backoff 600; exit 0; fi
BASE="$(data_branch)"
# An earlier month's branch that holds downloads the data branch lacks is pushed as it is, so
# they are not on this Mac alone. This month's branch is pushed below, after the round.
case "$CUR" in search/pulls-*)
  if [ "$CUR" != "$BR" ] && [ -n "$(git rev-list -n 1 "origin/$BASE..$CUR")" ]; then
    git push -q -u origin "$CUR" 2>>"$LOG" || say "push of $CUR failed"
  fi ;;
esac

git reset -q --hard && git clean -qfd -- v3/pipeline/staged/search v3/data
BUILD_AGAIN=0
take_in() { # take_in <ref>: merge it into the branch; a conflict it cannot settle opens an issue and ends the run
  local f bad="" built=0
  git merge-base --is-ancestor "$1" HEAD && return 0
  if git merge -q --no-edit "$1" >>"$LOG" 2>&1; then return 0; fi
  # A conflict in files the pipeline writes (v3/data, the staged search files, the plan) is
  # settled by taking the other side's copy: the plan is written again just below and the
  # rest in step 4, from the downloads. A conflict anywhere else needs a person.
  while IFS= read -r f; do
    case "$f" in
      v3/data/*|v3/pipeline/staged/search/*) built=1 ;;
      v3/pipeline/inputs/search/plan.json) ;;
      *) bad="$bad $f" ;;
    esac
  done < <(git diff --name-only --diff-filter=U)
  if [ -z "$bad" ]; then
    while IFS= read -r f; do
      if git cat-file -e "MERGE_HEAD:$f" 2>/dev/null; then
        git checkout -q --theirs -- "$f" && git add -- "$f"
      else
        git rm -q -- "$f" >/dev/null 2>&1 || true
      fi
    done < <(git diff --name-only --diff-filter=U)
    if git commit -q --no-edit >>"$LOG" 2>&1; then
      [ "$built" = 1 ] && BUILD_AGAIN=1
      say "files the pipeline writes conflicted with ${1#origin/}; took its copies, they are written again"
      return 0
    fi
  fi
  git merge --abort 2>/dev/null || git reset -q --hard
  issue "Monthly refresh: search branch conflicts with $BASE" \
    "$(fail_note "The branch \`$BR\` no longer merges cleanly with \`${1#origin/}\`.")"
  backoff 21600; exit 1
}
# The origin's branch is taken in only while it changes nothing but data. This job runs the
# code of the branch it works on, so code that reached that branch any other way than through
# the data branch is not merged into it, and not run.
if git rev-parse -q --verify "origin/$BR" >/dev/null; then
  OTHER="$(not_data "origin/$BASE...origin/$BR")"
  if [ -n "$OTHER" ]; then
    say "origin/$BR changes files that are not data; left alone"
    issue "Monthly refresh: the search branch holds changes that are not data" \
      "$(fail_note "The branch \`$BR\` on GitHub changes files other than search data, downloads and the pull plan, so the job did not take it in and did nothing this run. The files, first ten:")

$(printf '%s\n' "$OTHER" | head -n 10 | sed 's/^/    /')"
    backoff 21600; exit 1
  fi
fi
# The branch as this Mac has it is kept and the origin's is merged into it. A round whose push
# failed is on this Mac alone, and putting the origin's branch in its place would throw those
# downloads away and ask Google for them again.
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
# Old browser logs and screenshots (git-ignored, in the worktree) do not pile up.
find "$P/tools/trends/local/screens" "$P/tools/trends/local/round_logs" -type f -mtime +60 -delete 2>/dev/null

# A Python with the pipeline installed, remade when its requirements change.
VENV="$STATE/venv"
PY="$VENV/bin/python"
REQ="$(shasum "$P/pyproject.toml" | cut -c1-16)"
if [ ! -x "$PY" ] || [ "$(cat "$STATE/venv.req" 2>/dev/null)" != "$REQ" ]; then
  say "making the Python environment"
  rm -rf "$VENV"
  if "${OCH_PYTHON:-python3}" -m venv "$VENV" && "$PY" -m pip -q install -e "$P"; then
    echo "$REQ" >"$STATE/venv.req"
  else
    say "pip install failed"; backoff 3600; exit 1
  fi
fi
# The editable install points at the worktree, so the pipeline run is always this branch's.
och() { (cd "$P" && "$PY" -m och_pipeline "$@"); }

# ------------------------------------------------------------------ 5. merge (looked at first)
merge_open_pr() {
  local pr="" head="" other auto ids id started=0
  git rev-parse -q --verify "origin/$BR" >/dev/null || return 0
  read -r pr head < <(own_pr)
  [ -n "$pr" ] || return 0
  # Only the commit this run has in hand: the one just fetched, with the data branch in it.
  # Anything else is pushed below, and its checks are read by a later run.
  [ "$head" = "$(git rev-parse "origin/$BR")" ] && [ "$head" = "$(git rev-parse HEAD)" ] || return 0
  case "$(checks_of "$pr")" in
    pass) ;;
    running) say "pull request $pr: checks running"; return 0 ;;
    *)
      # A check that fails once is run once more (two browser tests are known to waver). A
      # second failure on the same commit is said in an issue.
      if [ ! -f "$STATE/rerun-$head" ]; then
        ids="$(gh run list --repo "$GH_REPO" --commit "$head" --status failure --json databaseId --jq '.[].databaseId' 2>>"$LOG")"
        for id in $ids; do
          if gh run rerun "$id" --repo "$GH_REPO" --failed >/dev/null 2>>"$LOG"; then started=1; fi
        done
        if [ "$started" = 1 ]; then
          touch "$STATE/rerun-$head"
          say "pull request $pr: a check failed; started the failed jobs once more"
          return 0
        fi
      fi
      issue "Monthly refresh: search data pull request failed its checks" \
        "$(fail_note "Pull request #$pr (search data through $MONTH) failed a check twice on the same commit, so it did not merge. Open it to see which.")"
      return 0 ;;
  esac
  # Data only: anything else waits for a person.
  other="$(not_data "origin/$BASE...$head")"
  if [ -n "$other" ]; then say "pull request $pr changes more than data; left open"; return 0; fi
  if [ "$(pulls_yml_fixed "origin/$BASE")" != "$(pulls_yml_fixed "$head")" ]; then
    say "pull request $pr changes more of pulls.yml than the range and the staging point; left open"
    return 0
  fi
  if [ "$BASE" = main ]; then
    auto="$(auto_merge_main)"
    if [ "$auto" != true ]; then say "auto_merge_main is off; pull request $pr left open"; return 0; fi
  fi
  # GitHub merges only if the pull request is still at the commit read above. A commit that
  # reached the branch since then has had neither its checks nor its files looked at.
  if gh pr merge "$pr" --repo "$GH_REPO" --squash --match-head-commit "$head" --author-email "$EMAIL" \
       --subject "Search: Google Trends data through $MONTH (#$pr)" --body "" >/dev/null 2>>"$LOG"; then
    date -u +%s >"$STATE/last_merge"
    say "merged pull request $pr at $head"
    git fetch -q --prune origin 2>>"$LOG" || true
    # The branch starts again from the data branch, which now holds these downloads.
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
# What the plan commands print goes to a file of its own, and an issue quotes only that
# file: the job's whole log also holds what the browser round printed, and issues are public.
PLAN_LOG="$STATE/plan.log"
progress() { # progress <python expression over p>
  och search progress 2>"$PLAN_LOG" | "$PY" -c "import json,sys; p=json.load(sys.stdin); print($1)" 2>>"$PLAN_LOG"
}
no_plan() {
  say "search progress could not be read"
  issue "Monthly refresh: the search job cannot read its pull plan" \
    "$(fail_note "\`python -m och_pipeline search progress\` gave no answer the job could use, so this run downloaded, built and merged nothing. What it printed, last lines:")

$(log_tail "$PLAN_LOG")"
  backoff 21600; exit 1
}
WINDOW="$(progress 'p["window"]')"
case "$WINDOW" in [0-9][0-9][0-9][0-9]-[0-9][0-9]) ;; *) no_plan ;; esac
if [[ "$WINDOW" < "$MONTH" ]]; then
  if ! och search roll --through "$MONTH" >"$PLAN_LOG" 2>&1; then
    say "roll failed"
    issue "Monthly refresh: the search plan could not be moved to $MONTH" \
      "$(fail_note "\`python -m och_pipeline search roll --through $MONTH\` failed, so nothing is downloaded for $MONTH. What it printed, last lines:")

$(log_tail "$PLAN_LOG")"
    backoff 21600; exit 1
  fi
  git add "$PULLS_YML" v3/pipeline/inputs/search/plan.json
  git commit -q -m "Search: pull Google Trends through $MONTH"
  say "rolled the plan to $MONTH"
else
  # The plan also follows which official figures are published, and the data branch may have
  # changed those (or a conflict above took its copy of the plan): it is written again.
  if och search plan >"$PLAN_LOG" 2>&1; then
    git add v3/pipeline/inputs/search/plan.json
    if ! git diff --cached --quiet; then
      git commit -q -m "Search: pull plan brought up to date"
      say "wrote the plan again"
    fi
  else
    no_plan
  fi
fi

# ------------------------------------------------------------------ 3. one round
export OCH_PULLS_MIN_ONLY=1
DUE="$(python3 "$P/tools/trends/due_jobs.py" "$P" 0 | wc -l | tr -d ' ')"
SPACE="$P/tools/trends/local/space.sh"
space_note() {
  fail_note "$1 The job downloads nothing until it works, because without it the browser may open Google Trends on the wrong profile."
}
if [ "$DUE" -gt 0 ]; then
  if [ ! -x "$SPACE" ]; then
    say "no Space step at tools/trends/local/space.sh; no round"
    issue "Monthly refresh: the search job has no Ego Lite Space step" \
      "$(space_note "The file \`v3/pipeline/tools/trends/local/space.sh\` is not in the job's worktree. \`install_monthly.sh\` puts it there.")"
  elif ! "$SPACE"; then
    say "the Space step failed; no round this run"
    [ -f "$STATE/space_failed" ] || date -u +%s >"$STATE/space_failed"
    if [ "$(since "$STATE/space_failed")" -ge 21600 ]; then
      issue "Monthly refresh: the search job cannot open its Ego Lite Space" \
        "$(space_note "The Ego Lite Space step has failed for six hours or more. Most often Ego Lite is not running on the Mac.")"
    fi
  else
    rm -f "$STATE/space_failed"
    say "round: $DUE due, up to $ROUND_SIZE"
    bash "$P/tools/trends/run_round.sh" "$ROUND_SIZE"
    rc=$?
    commit_raw "Search: Trends round (%d downloads)"
    [ "$rc" -eq 2 ] && backoff 10800   # blocked or a page that did not load: three hours
  fi
fi
push_branch() { # push the branch if it holds anything the origin lacks; 1 when the push failed
  if [ "$(git rev-parse HEAD)" = "$(git rev-parse -q --verify "origin/$BR" || git rev-parse "origin/$BASE")" ]; then
    return 0
  fi
  if git push -q -u origin "$BR" 2>>"$LOG"; then rm -f "$STATE/push_failed"; return 0; fi
  # The downloads stay on this Mac's branch and go up with the next push that works.
  [ -f "$STATE/push_failed" ] || date -u +%s >"$STATE/push_failed"
  say "push failed; next run retries"
  if [ "$(since "$STATE/push_failed")" -ge 21600 ]; then
    issue "Monthly refresh: the search job cannot push to GitHub" \
      "$(fail_note "Pushes of \`$BR\` have failed for six hours or more. The downloads made since are on the Mac only. Most often the Mac's GitHub sign-in has expired.")"
  fi
  return 1
}
push_branch

# ------------------------------------------------------------------ 4. build and pull request
SHARE_SET="" SHARE_ALL="" SHARE_OK=""
read -r SHARE_SET SHARE_ALL SHARE_OK < <(progress 'int(p["share"]["settled"]), int(p["share"]["jobs"]), int(p["share"]["enough"])')
case "$SHARE_SET$SHARE_ALL$SHARE_OK" in ''|*[!0-9]*) no_plan ;; esac
if [ -z "$SHARE_OK" ]; then no_plan; fi
if [ "$SHARE_SET" -lt "$SHARE_ALL" ]; then
  say "shared requests settled for $MONTH: $SHARE_SET of $SHARE_ALL"
  if [ "$DAY" -ge 12 ] && [ ! -f "$STATE/behind-$MONTH" ]; then
    # Marked as said only once GitHub took it, or the month's one warning could be lost.
    issue "Monthly refresh: search pulls for $MONTH are behind" \
      "$(fail_note "By the 12th (UTC) only $SHARE_SET of $SHARE_ALL shared Google Trends requests are settled for $MONTH. The Mac was off or asleep most of the month, or Google kept blocking it. From the 12th the job builds with the requests that are complete; the other cities keep last month's figures.")" \
      && touch "$STATE/behind-$MONTH"
  fi
  # Until the 12th the build waits for every shared request. From the 12th it goes ahead with
  # what is complete, so one request that never settles does not hold every city back.
  if [ "$DAY" -lt 12 ] || [ "$SHARE_OK" -eq 0 ]; then
    # (A conflict above that took the data branch's copy of built files is the exception:
    # the branch held a build, and it is made whole again now.)
    if [ "$BUILD_AGAIN" = 0 ]; then exit 0; fi
  fi
fi

BUILD_LOG="$STATE/build.log"
# The build takes minutes, and what it makes hangs on the branch's files alone: the downloads,
# the plan, the code and what the data branch holds. A run that finds the branch as the last
# build left it does not build again.
BUILT="$STATE/built_tree"
if [ "$BUILD_AGAIN" = 0 ] && [ "$(cat "$BUILT" 2>/dev/null)" = "$(git rev-parse 'HEAD^{tree}')" ]; then
  say "nothing new since the last build"
else
  if ! { och search stage && och build && och validate; } >"$BUILD_LOG" 2>&1; then
    issue "Monthly refresh: search build failed" \
      "$(fail_note "Staging the $MONTH downloads and rebuilding v3/data failed. Last lines:")

$(log_tail "$BUILD_LOG")"
    backoff 21600; exit 1
  fi
  git add v3/pipeline/staged/search v3/data "$PULLS_YML"
  if ! git diff --cached --quiet; then
    git commit -q -m "Search: data through $MONTH"
  fi
  git rev-parse 'HEAD^{tree}' >"$BUILT"
fi
push_branch || exit 0
if git diff --quiet "origin/$BASE" HEAD -- v3/data v3/pipeline/staged/search; then
  exit 0   # nothing for the site yet
fi

# What the downloads change for search against the data branch, in the words of a stage's
# report: every start month that moved and every city that gains or loses search.
BASE_STAGED="$STATE/base-staged"
rm -rf "$BASE_STAGED" && mkdir -p "$BASE_STAGED"
REPORT=""
if git archive "origin/$BASE" v3/pipeline/staged/search 2>>"$LOG" | tar -x -C "$BASE_STAGED" 2>>"$LOG"; then
  REPORT="$(och search compare --against "$BASE_STAGED/v3/pipeline/staged/search" 2>>"$BUILD_LOG")"
fi
rm -rf "$BASE_STAGED"
[ -n "$REPORT" ] || REPORT="(the comparison with $BASE could not be made; see the files)"
BODY="Google Trends downloads for $MONTH from the monthly job on the Mac (\`v3/pipeline/tools/trends/monthly.sh\`), staged, with the search files and \`v3/data\` rebuilt from them. Only data, downloads and the pull plan change. It merges itself when its checks pass.

What it changes for search against \`$BASE\`, as \`search compare\` reports it. A new download can move a city's start month earlier and so hide a city; any that does is named here.

\`\`\`
$REPORT
\`\`\`"

PR=""
read -r PR _ < <(own_pr)
LAST_MERGE="$(cat "$STATE/last_merge" 2>/dev/null || echo 0)"
if [ -z "$PR" ]; then
  # After a merge, the next pull request waits a day unless every download of the month is in.
  if [ "$DUE" -gt 0 ] && [ $(( $(date -u +%s) - LAST_MERGE )) -lt 86400 ]; then exit 0; fi
  gh pr create --repo "$GH_REPO" --base "$BASE" --head "$BR" \
    --title "Search: Google Trends data through $MONTH" --body "$BODY" >/dev/null \
    || { say "could not open the pull request"; exit 1; }
  say "opened the pull request"
  read -r PR _ < <(own_pr)
  [ -n "$PR" ] && printf '%s' "$BODY" >"$STATE/pr-body-$PR"
elif [ "$(cat "$STATE/pr-body-$PR" 2>/dev/null)" != "$BODY" ]; then
  # Later rounds change what the pull request holds; its description follows.
  if gh pr edit "$PR" --repo "$GH_REPO" --body "$BODY" >/dev/null 2>>"$LOG"; then
    printf '%s' "$BODY" >"$STATE/pr-body-$PR"
  fi
fi
# The pull request's checks are read by the next run, before its round (step 5, above).
