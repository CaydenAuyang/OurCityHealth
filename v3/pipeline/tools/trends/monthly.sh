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
#      requests first, then the own request of each set a page reads (a set with a published
#      official figure beside it; the plan marks the others `asked: false` and they are never
#      due), two downloads each at least 20 hours apart. Commits and pushes them. Without a
#      Space step that works it downloads nothing.
#   4. Once every shared request is settled (two downloads of the month, or two "not enough
#      data" answers), or from the 12th on with whatever is complete: stages the downloads
#      (`search stage`), rebuilds v3/data, validates it, and opens a pull request into the
#      data branch. The pull request says what the downloads change for search, city by city.
#      A city whose search they take away is said in an issue as well, once a month for each
#      city, and so is Hong Kong or New York left on the study's table (their search is
#      built from the month's downloads only once those agree with the study's); the pull
#      request is not held for either. The job looks again just before it merges
#      (step 5), because after the merge the data branch hides the city too and the question
#      can no longer be asked; what GitHub will not take then is kept and said by a later run.
#   5. When the pull request's checks pass and it changes only data, merges it (into main only
#      if auto_merge_main is true in config/refresh.yml). At most one merge a day, so the
#      later downloads of each set's own request land in a few pull requests, not dozens.
#      This is looked at early in a run, before step 3: each round's downloads are pushed to
#      the pull request and start its checks again, so after the round there is never a
#      passed check to act on while requests are still due.
#   6. Opens a GitHub issue labeled `refresh` when the build fails, when the pull request's
#      checks fail twice on the same commit or cannot be read for six hours, when the plan
#      cannot be read or the requests due cannot be counted, when the Space step is missing
#      or keeps failing, when pushes or commits keep failing, when a day of rounds brings no
#      download, when a run did not end, when the Python environment cannot be made, when a
#      branch holds changes that are not data, when the shared downloads are not done by the
#      12th, or when the month's downloads hide a city (or the job cannot tell whether they
#      do). Issues go through gh: with gh signed out the job can only say so in its log and
#      in the dry run.
#
# Which rule a download enters under (v3/docs/DECISIONS.md, "Search refreshes itself monthly
# on the Mac"): it is read only once `search stage` has taken it in; from then it counts for
# its area's start month, whatever month it was made for; and its values are averaged only
# with downloads of the same range.
#
# What it merges: only a pull request from this repository's own branch (a fork can open one
# from a branch of the same name), only at the commit whose checks and files this run read,
# and only when that commit changes nothing but data, downloads and the plan, and nothing in
# pulls.yml but the range and the staging point. A download is only ever added: a commit that
# changes one, takes one away, takes a row out of the manifest or adds a link is not the
# job's, whatever its path, and waits for a person. So does a file moved into a data folder.
#
# What it runs: the script and the pipeline of the data branch, and nothing else. launchd
# starts the script in the job's worktree, so the worktree never holds code or settings that
# did not come through the data branch. GitHub's copy of the job's branch is merged into a
# branch made from the data branch, never checked out as it is, and what the merge leaves is
# compared with the data branch: anything but data, and the branch goes back where it was.
#
# Commits are Cayden's (noreply address) and carry no other credit line.
#
# Settings (the launchd file sets them): OCH_SEARCH_REPO (the checkout the worktree is made
# from), OCH_SEARCH_WT (the worktree, default ~/Code/och-search), OCH_SEARCH_STATE (logs and
# state, default ~/Library/Application Support/och-search), OCH_SEARCH_ROUND (downloads a
# round, default 40), OCH_SEARCH_LIMIT (the longest a run may take, in seconds, default four
# hours), OCH_PYTHON (the Python the job's environment is made with, 3.11 or newer; the
# install writes it), OCH_SEARCH_DRY_RUN=1 (the same as --dry-run).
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
# What the job's own branch may change, and so what it merges by itself: the built data, the
# staged search files, the downloads, the plan and pulls.yml. Not the rest of inputs/search/:
# trends_geos.json there is the list an area must be in to be pulled at all, and the job
# never writes it.
DATA_RE='^v3/data/|^v3/pipeline/staged/search/|^v3/pipeline/inputs/search/raw/|^v3/pipeline/inputs/search/plan\.json$|^v3/pipeline/config/search/pulls\.yml$'
LOCK="$STATE/lock"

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
not_data() { # not_data <git diff range>: what it changes that is not the job's to change, a line each
  local lost names
  # A range git cannot compare (a branch that shares no commit with the data branch) is not
  # "nothing but data": no answer is not the answer yes.
  if ! names="$(git diff --name-only --no-renames "$1" 2>/dev/null)"; then
    echo "(the branch has no commit in common with the data branch, so it cannot be compared with it)"
    return 0
  fi
  # --no-renames: git pairs a deleted file with a new one that reads the same and names only
  # the new one, so a file of code moved into a data folder would show as a data path alone.
  printf '%s\n' "$names" | grep -v -E "$DATA_RE" | grep . || true
  # The official figures are built data, and they say what is asked of Google as well: a
  # set's own request is asked for where its city and issue have a published one
  # (search/plan.py). The job's build writes them as the data branch has them, from the same
  # inputs, so a change to them is not this job's. They reach the Mac through the data
  # branch, like the settings.
  # The rule goes by the name and the plan reads the folder as the disk has it. The Mac's
  # disk takes `Official` for `official`, so the name is matched whatever its case. A name
  # with a letter outside ASCII can read as another name on that disk too, and the pipeline
  # writes none: under v3/data/ a name is ASCII letters, digits, dot, dash, underscore and
  # slash, or it is not the job's.
  printf '%s\n' "$names" | LC_ALL=C grep -i -E '^v3/data/official/' \
    | sed 's/$/ (an official figure; the job does not change these, and they say which requests are asked for)/' || true
  printf '%s\n' "$names" | LC_ALL=C grep -E '^v3/data/' | LC_ALL=C grep -v -E '^[A-Za-z0-9_./-]+$' \
    | sed 's/$/ (a name the pipeline does not write)/' || true
  # A link (or a submodule) has a data path and points anywhere on the machine that checks
  # it out.
  git diff --raw --no-renames "$1" | awk -F'\t' '{ split($1, m, " "); if (m[2] == "120000" || m[2] == "160000") print $2 " (a link, not a file)" }'
  # A download is written once and a row of the manifest is only ever added. To take a
  # download out, change the data branch; the job takes that in.
  git diff --name-status --no-renames "$1" -- "$RAW" \
    | awk -F'\t' -v m="$RAW/manifest.csv" '$1 != "A" && $2 != m { print $2 " (a download changed or taken away)" }'
  lost="$(git diff --numstat "$1" -- "$RAW/manifest.csv" | cut -f2)"
  case "$lost" in ''|0) ;; *) echo "$RAW/manifest.csv (rows changed or taken away)" ;; esac
}
pulls_yml_fixed() { # pulls_yml_fixed <ref>: pulls.yml with the two lines the job moves blanked
  git show "$1:$PULLS_YML" 2>/dev/null | sed -E \
    -e 's/^date_range: "[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{4}-[0-9]{2}-[0-9]{2}"[[:space:]]*$/date_range: moved/' \
    -e 's/^staged_through: "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"[[:space:]]*$/staged_through: moved/'
}
foreign() { # foreign <ref>: what GitHub's search branch holds that the Mac does not take in, a line each
  # The Mac runs the code of the branch it works on and asks Google what that branch's
  # pulls.yml says. So GitHub's branch is taken in only while it changes nothing but data
  # against the data branch, and nothing in pulls.yml but the two lines the job moves: code
  # and settings reach the Mac through the data branch and no other way.
  local fork
  not_data "origin/$BASE...$1"
  fork="$(git merge-base "origin/$BASE" "$1" 2>/dev/null)" || return 0   # said by not_data
  if [ "$(pulls_yml_fixed "$fork")" != "$(pulls_yml_fixed "$1")" ]; then
    echo "$PULLS_YML (more than the range and the staging point)"
  fi
}
changed_since() { # changed_since <commit>: what HEAD changes against it that is not the job's, a line each
  not_data "$1..HEAD"
  if [ "$(pulls_yml_fixed "$1")" != "$(pulls_yml_fixed HEAD)" ]; then
    echo "$PULLS_YML (more than the range and the staging point)"
  fi
}
window_at() { # window_at <ref>: the month the plan's range ends in, as committed there
  git show "$1:$PULLS_YML" 2>/dev/null \
    | sed -n -E 's/^date_range: "[0-9]{4}-[0-9]{2}-[0-9]{2} ([0-9]{4}-[0-9]{2})-[0-9]{2}"[[:space:]]*$/\1/p' | head -n 1
}
own_pr() { # "<number> <head commit>" of the open pull request from this repository's own branch.
           # Returns gh's own status: not 0 when GitHub could not be asked, which is not "none open".
  # --head goes by the branch's name alone, so a fork's branch of the same name is listed too.
  gh pr list --repo "$GH_REPO" --head "$BR" --base "$BASE" --state open \
    --json number,headRefOid,isCrossRepository,headRepositoryOwner \
    --jq '[.[] | select(.isCrossRepository == false and .headRepositoryOwner.login == "'"$MAINTAINER"'")][0]
          | select(. != null) | "\(.number) \(.headRefOid)"' 2>>"$LOG"
}
gh_trouble() { # why gh gave no answer, in a few words
  if gh auth token >/dev/null 2>&1; then echo "gh could not reach GitHub (the network, or a sign-in GitHub no longer takes)"
  else echo "gh is not signed in on this Mac (gh auth login)"; fi
}
checks_of() { # checks_of <pr>: pass | running | fail | unknown
  # gh ends with 0 when every check passed, with 8 while one is pending, and with 1 both when
  # a check failed and when it could not ask at all (the network, a sign-in). Only a row
  # that says a check failed is a failed check. Rows are name, state, time, link, tab between.
  local out rc tab
  tab="$(printf '\t')"
  out="$(gh pr checks "$1" --repo "$GH_REPO" 2>&1)"
  rc=$?
  case "$out" in *"no checks reported"*) echo running; return ;; esac
  case $rc in
    0) echo pass ;;
    8) echo running ;;
    *) if printf '%s\n' "$out" | grep -q -E "^[^$tab]*$tab(fail|cancel)($tab|\$)"; then echo fail; else echo unknown; fi ;;
  esac
}
# One run at a time. The lock is a folder that holds one file, pid.<the run's process>.
lock_pid() { # the process the lock names, when it names one
  local f
  for f in "$LOCK"/pid.*; do
    [ -e "$f" ] || continue
    case "${f##*.}" in ''|*[!0-9]*) ;; *) echo "${f##*.}"; return 0 ;; esac
  done
  return 1
}
is_a_run() { # is_a_run <pid>: that process is alive and is a run of this job
  kill -0 "$1" 2>/dev/null || return 1
  case "$(ps -p "$1" -o command= 2>/dev/null)" in *monthly-run.sh*) return 0 ;; esac
  return 1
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
    other="$(foreign "origin/$BR")"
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
  # (A request the plan marks `asked: false` is never due: a set's own request no page reads.)
  JOBS="$(git show "$TIP:v3/pipeline/inputs/search/plan.json" 2>/dev/null | python3 -c 'import json,sys; print(sum(1 for j in json.load(sys.stdin)["jobs"] if j.get("asked") is not False))' 2>/dev/null || true)"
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
  if [ -d "$LOCK" ]; then
    if holder="$(lock_pid)" && is_a_run "$holder"; then
      echo "A run of the job is going on now (process $holder). A run started before it ends does nothing."
    elif [ -n "${holder:-}" ]; then
      echo "A run that was killed left its lock. The next run takes it over."
    elif [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then
      echo "A lock that names no run and is over six hours old is there. The next run takes it over."
    else
      echo "A lock that names no run is there (a run that is just starting, or one that lost power). A run does nothing until it is six hours old."
    fi
  fi
  if [ -f "$STATE/backoff_until" ] && [ "$(date -u +%s)" -lt "$(cat "$STATE/backoff_until")" ] 2>/dev/null; then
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
    if ! found="$(own_pr)"; then
      echo "Pull request: GitHub could not be asked: $(gh_trouble). A run downloads and pushes all the same, but opens and merges no pull request and can open no issue."
    elif read -r pr head <<<"$found"; [ -z "$pr" ]; then
      echo "Pull request: none open from $BR. A run opens one when the build changes v3/data (at most one merge a day)."
    else
      state="$(checks_of "$pr")"
      echo "Pull request: #$pr at $(printf '%s' "$head" | cut -c1-8), checks: $state."
      if [ "$head" != "$(git rev-parse -q --verify "$TIP")" ]; then
        echo "  It is not at this Mac's commit. A run would push first and read the checks next time."
      elif [ "$state" = unknown ]; then
        echo "  The checks could not be read: $(gh_trouble). A run would merge nothing and read them again next time."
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
  # A copy that was cut short (a full disk) is never run: bash would run the part of a run
  # that is there. The copy is made beside the last one and put in its place whole.
  if cp "$0" "$STATE/monthly-run.sh.$$" 2>/dev/null && cmp -s "$0" "$STATE/monthly-run.sh.$$" \
     && mv -f "$STATE/monthly-run.sh.$$" "$STATE/monthly-run.sh"; then
    OCH_SEARCH_COPY=1 exec /bin/bash "$STATE/monthly-run.sh"
  fi
  rm -f "$STATE/monthly-run.sh.$$"
  echo "monthly.sh: could not copy itself to $STATE (a full disk?); nothing was run" >&2
  exit 1
fi
chmod 700 "$STATE" 2>/dev/null   # the log holds what the browser printed
LOG="$STATE/monthly.log"
if [ -f "$LOG" ] && [ "$(wc -c <"$LOG")" -gt 5000000 ]; then mv -f "$LOG" "$LOG.1"; fi
exec >>"$LOG" 2>&1
say() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

# One run at a time. The lock names its run, so a run that is still going keeps it however
# long it takes (the Mac slept mid-round), and the lock of a run that was killed (power, a
# restart) is taken over at once and not six hours later.
if mkdir "$LOCK" 2>/dev/null; then
  : >"$LOCK/pid.$$"
else
  if HOLDER="$(lock_pid)"; then
    if is_a_run "$HOLDER"; then exit 0; fi
    # One rename, from the dead run's name to this run's: of two runs that try, one gets it.
    mv "$LOCK/pid.$HOLDER" "$LOCK/pid.$$" 2>/dev/null || exit 0
    say "took over the lock of a run that ended without freeing it (process $HOLDER)"
  elif [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then
    # A lock that names no run (its run could not write the name, or wrote none: an older
    # version of this script) is a dead run's once it is six hours old.
    say "removing a stale lock"
    { rmdir "$LOCK" && mkdir "$LOCK"; } 2>/dev/null || exit 0
    : >"$LOCK/pid.$$"
  else
    exit 0
  fi
fi
WATCH=""
# shellcheck disable=SC2317  # reached through the trap
unlock() {
  [ -n "$WATCH" ] && kill "$WATCH" 2>/dev/null
  rm -f "$LOCK/pid.$$" 2>/dev/null
  rmdir "$LOCK" 2>/dev/null
}
trap unlock EXIT
# A run that never ends (Ego Lite does not answer, a push waits on a network that went away
# without a word) is the end of the job: launchd starts no other while it goes. So a run is
# given four hours, far more than a round and a build take, and is then stopped; the next
# run says so in an issue. The clock does not run while the Mac sleeps.
# (No trap on TERM here: bash runs a trap only once the command it waits on has ended, and
# that command is the one that hangs. Untrapped, TERM ends the run at once and frees the lock.)
LIMIT="${OCH_SEARCH_LIMIT:-14400}"
(
  # The run can end, and stop this watcher, before the sleep below has started: the trap
  # must not read a name that is not set yet (the job runs under set -u).
  nap=""
  trap '[ -n "$nap" ] && kill "$nap" 2>/dev/null; exit 0' TERM
  began="$(date -u +%s)"
  sleep "$LIMIT" &
  nap=$!
  wait "$nap" || exit 0
  # A sleep that came back early (no sleep on the PATH that waits) is no reason to stop a
  # run: by the clock the limit has not passed, and this run then has no limit.
  [ $(( $(date -u +%s) - began )) -ge "$LIMIT" ] || exit 0
  date -u +%s >"$STATE/run_stopped"
  say "this run took over $LIMIT s and is stopped"
  kill -TERM $$
) &
WATCH=$!

now="$(date -u +%s)"
if [ -f "$STATE/backoff_until" ] && [ "$now" -lt "$(cat "$STATE/backoff_until")" ] 2>/dev/null; then
  exit 0
fi
# Marks of things said or tried long ago.
find "$STATE" -maxdepth 1 \( -name 'issued-*' -o -name 'behind-*' -o -name 'rerun-*' -o -name 'pr-body-*' -o -name 'hidden-*' -o -name 'kept-*' \) -mtime +60 -delete 2>/dev/null

issue() { # issue <title> <body> [more]: open it once; a repeat while it is open adds a comment, at most daily.
          # With `more` the daily limit is not applied: the caller keeps its own record of
          # what it has said and has something new. Returns 1 when GitHub did not take it.
  local title="$1" body="$2" n mark home_mark='~'
  mark="$STATE/issued-$(printf '%s' "$title" | shasum | cut -c1-12)"
  if [ "${3:-}" != more ] && [ -n "$(find "$mark" -mmin -1440 2>/dev/null)" ]; then return 0; fi
  # Issues are public: paths are written from the home folder on, not with its name.
  body="${body//$HOME/$home_mark}"
  # GitHub takes 65,536 characters and refuses the whole issue beyond that.
  if [ "${#body}" -gt 60000 ]; then body="${body:0:60000}
    (cut here)"; fi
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
log_tail() { # the last 40 lines of a file, indented, each cut at 300 characters: one line of
             # a log can be as long as a download's worst cell, and an issue has a limit
  tail -n 40 "$1" 2>/dev/null | python3 -c '
import sys
for raw in sys.stdin.buffer:
    line = raw.decode("utf-8", "replace").rstrip("\r\n")
    print("    " + (line if len(line) <= 300 else line[:300] + " (cut)"))'
}
backoff() { echo $(( $(date -u +%s) + $1 )) >"$STATE/backoff_until"; say "backing off $1 s"; }
fail_note() {
  printf '%s\n\n%s\n\n%s\n' "$1" \
    "Search keeps its last figures and hides itself once it is past its expected update." \
    "Open the OurCityHealth project and ask Claude to check the Mac's search job. The log is at \`$LOG\` on the Mac."
}
since() { # since <file>: seconds since the moment written in it, or 0 when it is not there.
          # A mark that holds no moment (a full disk leaves it empty) is written again now:
          # counted from nothing, the six hours an issue waits for would never pass.
  local t
  [ -f "$1" ] || { echo 0; return; }
  t="$(cat "$1" 2>/dev/null)"
  case "$t" in
    ''|*[!0-9]*) date -u +%s >"$1"; echo 0 ;;
    *) echo $(( $(date -u +%s) - t )) ;;
  esac
}
# A run the time limit stopped is said once, by the run after it.
if [ -f "$STATE/run_stopped" ]; then
  issue "Monthly refresh: a run of the search job did not end" \
    "$(fail_note "A run of the search job was still going after $LIMIT seconds and was stopped. Most often Ego Lite did not answer, or a push or a fetch waited on a network that had gone. The job goes on with its next run; downloads the stopped run had made are kept.")" \
    && rm -f "$STATE/run_stopped"
fi

# Two issues cannot wait for a later run to find their reason again: a city the downloads hide,
# and a comparison that could not be made. Their reason is a difference from the data branch,
# and it is gone once the pull request has merged. What GitHub did not take at that last
# moment is kept here, a file each (the title, then the words), and said by the next run that
# can, oldest first.
OWED="$STATE/owed"
owe() { # owe <title> <body>: keep it for the next run; 1 when it could not be kept either
  local f
  mkdir -p "$OWED" 2>/dev/null || return 1
  f="$OWED/$(date -u +%Y%m%dT%H%M%SZ)-$$-$RANDOM"
  if printf '%s\n%s\n' "$1" "$2" 2>/dev/null >"$f.part" && mv -f "$f.part" "$f" 2>/dev/null; then
    say "GitHub did not take it; kept for the next run: $1"
    return 0
  fi
  rm -f "$f.part" 2>/dev/null
  return 1
}
if [ -d "$OWED" ]; then
  find "$OWED" -maxdepth 1 -type f \( -name '*.part' -o -mtime +60 \) -delete 2>/dev/null
  for f in "$OWED"/*; do
    [ -f "$f" ] || continue
    # (GitHub is still away: this one and the rest wait for the next run.)
    issue "$(head -n 1 "$f")" "$(tail -n +2 "$f")" more || break
    rm -f "$f"
  done
fi

# ------------------------------------------------------------------ 2. branch and plan
if [ ! -d "$WT/.git" ] && [ ! -f "$WT/.git" ]; then
  git -C "$REPO" worktree add --detach "$WT" >/dev/null || { say "cannot make the worktree"; exit 1; }
fi
cd "$WT" || exit 1
# A run that was killed inside a git command leaves git's own lock file behind, and every git
# command after it fails: nothing is committed and nothing is said. This run holds the job's
# lock, so no git of the job's is at work, and a lock file older than ten minutes is not
# anybody's.
GIT_DIR_WT="$(git rev-parse --absolute-git-dir 2>/dev/null)"
GIT_DIR_ALL="$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd)"
if [ -n "$GIT_DIR_WT" ] && [ -n "$GIT_DIR_ALL" ]; then
  { find "$GIT_DIR_WT" -maxdepth 1 \( -name index.lock -o -name HEAD.lock \) -mmin +10 2>/dev/null
    find "$GIT_DIR_ALL" -maxdepth 1 -name packed-refs.lock -mmin +10 2>/dev/null
    find "$GIT_DIR_ALL/refs/heads/search" "$GIT_DIR_ALL/refs/remotes/origin" -name '*.lock' -mmin +10 2>/dev/null
  } | while IFS= read -r f; do
    rm -f "$f" && say "removed a lock file a killed git left: ${f#"$GIT_DIR_ALL"/}"
  done
fi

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
  if [ -f "$manifest" ]; then
    # A new row marked ok whose download is missing, is no plain file, or does not match the
    # row's hash (the Mac lost power between the two) is dropped, and the file set aside
    # just below: committed, the pair would fail the check of the raw folder on every build
    # until a person took it out. Its request is simply due again.
    python3 - "$manifest" "$(git show "HEAD:$RAW/manifest.csv" 2>/dev/null | wc -l | tr -d ' ')" <<'PY' \
      | while IFS= read -r f; do say "dropped the row of a download that is not whole: $f"; done
import csv, hashlib, io, os, sys
path, committed = sys.argv[1], int(sys.argv[2] or 0)
raw = os.path.dirname(path)
lines = open(path, "rb").read().decode("utf-8", "replace").splitlines(keepends=True)
if not lines:
    sys.exit(0)
fields = next(csv.reader([lines[0]]), [])
if not {"path", "sha256", "status"} <= set(fields):
    sys.exit(0)
keep, dropped = lines[: max(committed, 1)], []
for line in lines[max(committed, 1) :]:
    row = dict(zip(fields, next(csv.reader(io.StringIO(line)), [])))
    rel = row.get("path") or ""
    whole = True
    if row.get("status") == "ok":
        target = os.path.join(raw, rel)
        plain = rel and not os.path.isabs(rel) and ".." not in rel.split("/")
        whole = bool(plain) and os.path.isfile(target) and not os.path.islink(target)
        if whole:
            with open(target, "rb") as fh:
                whole = hashlib.sha256(fh.read()).hexdigest() == row.get("sha256")
    if whole:
        keep.append(line)
    else:
        dropped.append(rel)
if dropped:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(keep)
    print("\n".join(dropped))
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
commit_raw() { # commit_raw <message with %d for the count>; 1 when git did not take the commit
  local n
  tidy_raw
  git add -- "$RAW" || return 1
  n="$(git diff --cached --name-only -- "$RAW" | grep '\.csv$' | grep -v -c '/manifest\.csv$' || true)"
  if ! git diff --cached --quiet; then
    # shellcheck disable=SC2059  # the message is this script's own
    git commit -q -m "$(printf "$1" "$n")" || return 1
  fi
}
raw_left() { # downloads are in the worktree that no commit holds (or git cannot say)
  local out
  out="$(git status --porcelain -- "$RAW" 2>>"$LOG")" || return 0
  [ -n "$out" ]
}
kept_uncommitted() { # ends the run with the downloads where they are
  # Setting the worktree straight (git reset --hard, a checkout) deletes files that are added
  # and not committed. So a run that could not commit goes no further.
  say "downloads could not be committed (a full disk, or git's own files); left where they are for the next run"
  [ -f "$STATE/commit_failed" ] || date -u +%s >"$STATE/commit_failed"
  if [ "$(since "$STATE/commit_failed")" -ge 21600 ]; then
    issue "Monthly refresh: the search job cannot commit its downloads" \
      "$(fail_note "For six hours or more git has not taken the commit of downloads that are in the job's worktree on the Mac. Most often the disk is full. The downloads are kept where they are and the job does nothing else until the commit works.")"
  fi
  exit 1
}

# Downloads a run made but did not get to commit (the Mac slept or the run was stopped) are
# committed to the branch they were made on, never thrown away.
CUR="$(git symbolic-ref -q --short HEAD || true)"
case "$CUR" in search/pulls-*) commit_raw "Search: Trends round (recovered, %d downloads)" || true ;; esac
if raw_left; then kept_uncommitted; fi
rm -f "$STATE/commit_failed"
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
rows_joined() { # the manifest in conflict, settled when both sides only added rows: 1 when not
  # Rows are only ever added at the end. When the pull request was merged while this Mac held
  # a later round, both sides have the rows they share and one has more: the answer is the
  # other side's rows, then this side's rows it lacks. Anything else (a row changed, a row
  # gone, a row twice) is not settled here.
  local m="$RAW/manifest.csv" tmp="$STATE/manifest.join"
  rm -rf "$tmp"
  mkdir -p "$tmp" || return 1
  if ! { git show ":1:$m" >"$tmp/base" && git show ":2:$m" >"$tmp/ours" && git show ":3:$m" >"$tmp/theirs"; } 2>/dev/null; then
    rm -rf "$tmp"; return 1
  fi
  if python3 - "$tmp" "$WT/$m" <<'PY'
import os, sys
tmp, out = sys.argv[1], sys.argv[2]
base, ours, theirs = (open(os.path.join(tmp, n), "rb").read() for n in ("base", "ours", "theirs"))
for side in (ours, theirs):
    if not side.startswith(base) or (side and not side.endswith(b"\n")):
        sys.exit(1)
if base and not base.endswith(b"\n"):
    sys.exit(1)
mine = ours[len(base):].splitlines(keepends=True)
have = set(theirs.splitlines(keepends=True))
joined = theirs + b"".join(line for line in mine if line not in have)
rows = joined.splitlines()
if len(rows) != len(set(rows)):
    sys.exit(1)
with open(out, "wb") as fh:
    fh.write(joined)
PY
  then rm -rf "$tmp"; git add -- "$m"; return 0; fi
  rm -rf "$tmp"; return 1
}
take_in() { # take_in <ref>: merge it into the branch; a conflict it cannot settle opens an issue and ends the run
  local f bad="" built=0 rows=0 yml=0
  git merge-base --is-ancestor "$1" HEAD && return 0
  if git merge -q --no-edit "$1" >>"$LOG" 2>&1; then return 0; fi
  # A conflict in files the pipeline writes (v3/data, the staged search files, the plan) is
  # settled by taking the other side's copy: the plan is written again just below and the
  # rest in step 4, from the downloads. Two more are the job's own to settle, and both come
  # up whenever its pull request is merged while this Mac holds a later round: rows added
  # to the manifest on both sides (joined), and pulls.yml where this side moved nothing but
  # the range and the staging point (the other side's copy; the range is rolled again
  # below and the staging point is set again by the build). A conflict anywhere else needs
  # a person.
  while IFS= read -r f; do
    case "$f" in
      v3/data/*|v3/pipeline/staged/search/*) built=1 ;;
      v3/pipeline/inputs/search/plan.json) ;;
      "$RAW/manifest.csv") rows=1 ;;
      "$PULLS_YML") yml=1 ;;
      *) bad="$bad $f" ;;
    esac
  done < <(git diff --name-only --diff-filter=U)
  if [ -z "$bad" ] && [ "$yml" = 1 ]; then
    if [ -n "$(pulls_yml_fixed ":1")" ] && [ "$(pulls_yml_fixed ":1")" = "$(pulls_yml_fixed ":2")" ]; then
      # This side had staged (its staging point moved): what it built is made again.
      if [ "$(git show ":1:$PULLS_YML" | grep '^staged_through:')" != "$(git show ":2:$PULLS_YML" | grep '^staged_through:')" ]; then built=1; fi
    else
      bad="$bad $PULLS_YML"
    fi
  fi
  if [ -z "$bad" ] && [ "$rows" = 1 ] && ! rows_joined; then bad="$bad $RAW/manifest.csv"; fi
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
      say "files the job writes conflicted with ${1#origin/}; settled (its copies of built files, rows of both sides)"
      return 0
    fi
  fi
  git merge --abort 2>/dev/null || git reset -q --hard
  # While branches are being taken in, a run that stops puts the Mac's branch back where the
  # run found it: what an earlier merge of this run brought in has not been looked at yet.
  if [ -n "${WAS:-}" ]; then git reset -q --hard "$WAS"; fi
  issue "Monthly refresh: search branch conflicts with $BASE" \
    "$(fail_note "The branch \`$BR\` no longer merges cleanly with \`${1#origin/}\`. The files in conflict:${bad:- (the merge could not be committed)}")"
  backoff 21600; exit 1
}
# The origin's branch is taken in only while it changes nothing but data. This job runs the
# code of the branch it works on, so code that reached that branch any other way than through
# the data branch is not merged into it, and not run. The same goes for what pulls.yml says
# beyond its two lines, and for a branch that cannot be compared with the data branch at all.
left_alone() { # left_alone <what was found, a line each>: say it, in an issue too, and end the run
  say "$BR holds changes that are not data; left alone"
  issue "Monthly refresh: the search branch holds changes that are not data" \
    "$(fail_note "The branch \`$BR\` (GitHub's copy, or the Mac's once GitHub's copy and \`$BASE\` are merged into it) changes files other than search data, downloads and the pull plan, or a line of pulls.yml other than the range and the staging point. Code and settings reach the Mac through \`$BASE\` and no other way, so the job took nothing in and did nothing this run. What it changes, first ten:")

$(printf '%s\n' "$1" | head -n 10 | sed 's/^/    /')"
  backoff 21600; exit 1
}
if git rev-parse -q --verify "origin/$BR" >/dev/null; then
  OTHER="$(foreign "origin/$BR")"
  if [ -n "$OTHER" ]; then left_alone "$OTHER"; fi
fi
# The branch as this Mac has it is kept and the origin's is merged into it. A round whose push
# failed is on this Mac alone, and putting the origin's branch in its place would throw those
# downloads away and ask Google for them again.
# The origin's branch is never checked out as it is, either: launchd starts the script this
# worktree holds, so a month's branch is made from the data branch and the origin's merged
# into it.
if git rev-parse -q --verify "refs/heads/$BR" >/dev/null; then
  git checkout -q "$BR"
else
  git checkout -q -B "$BR" "origin/$BASE"
fi
WAS="$(git rev-parse HEAD)"   # where a run that takes something wrong in puts the branch back
take_in "origin/$BASE"
if git rev-parse -q --verify "origin/$BR" >/dev/null; then take_in "origin/$BR"; fi
# What counts is what the Mac holds once the branches are merged, not what each looked like
# before. The test above compares GitHub's branch with the commit it shares with the data
# branch, and git merges it against the commit it shares with the Mac's branch. That commit
# can be one GitHub's branch brought in earlier, with any files in it, and a branch whose
# files read as an older data branch plus data then merges as "this file of code goes back".
# So the result is compared with the data branch itself, which it now holds: anything but
# data, and the Mac's branch goes back where this run found it.
STRAY="$(changed_since "origin/$BASE")"
if [ -n "$STRAY" ]; then
  git reset -q --hard "$WAS"
  left_alone "$STRAY"
fi
WAS=""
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
  if "${OCH_PYTHON:-python3}" -m venv "$VENV" >"$STATE/venv.log" 2>&1 && "$PY" -m pip -q install -e "$P" >>"$STATE/venv.log" 2>&1; then
    echo "$REQ" >"$STATE/venv.req"
    rm -f "$STATE/venv_failed"
  else
    say "pip install failed"
    [ -f "$STATE/venv_failed" ] || date -u +%s >"$STATE/venv_failed"
    if [ "$(since "$STATE/venv_failed")" -ge 21600 ]; then
      issue "Monthly refresh: the search job cannot make its Python environment" \
        "$(fail_note "For six hours or more the job could not make the Python environment it runs the pipeline in (\`python3 -m venv\`, then \`pip install -e v3/pipeline\`), so it downloads and builds nothing. The pipeline needs Python 3.11 or newer; the install writes the one it checked into the launchd file as OCH_PYTHON. What the two commands printed, last lines:")

$(log_tail "$STATE/venv.log")"
    fi
    backoff 3600; exit 1
  fi
fi
# The editable install points at the worktree, so the pipeline run is always this branch's.
och() { (cd "$P" && "$PY" -m och_pipeline "$@"); }

# ------------------------------------------------------------------ a city the downloads hide
# A city whose search the month's downloads take away is said in an issue too (Cayden,
# 2026-12-30). The pull request names it and merges by itself, so without the issue the
# first he would see of it is the site. The pull request is not held: hiding is the rule
# working as written. A city is said once a month. The comparison is with the data branch, so
# once the pull request has merged the city is no longer in it, and until then every hourly
# run finds it again: the cities already said are kept in a file of the month's.
#
# The job asks twice: when the pull request is opened or brought up to date (step 4), and
# once more just before it merges the pull request (step 5). After the merge the data branch
# hides the city too and nothing finds it lost, so the second time is the last. A run that
# was stopped before it asked, or one in which GitHub could not be reached, leaves the city
# to that last time; and what GitHub does not take then is kept on the Mac (owe, above) and
# said by the next run that can. The merge is not held for any of it.
COMPARE_LOG="$STATE/compare.log"
hidden_note() { # hidden_note <the cities, a line each> <pull request>
  printf '%s\n\n%s\n\n%s\n\n%s\n' \
    "The Google Trends downloads for $MONTH, once staged, take the search line away from:" \
    "$(printf '%s\n' "$1" | sed 's/^/    /')" \
    "This is the rules working as written. Every staged download of an area counts for its start month, so one early reading in a new download moves the start earlier, and the months in between count as zero months. A new month's downloads can also read a few more zero months than last month's did. A term set with more zero months than its check allows is not shown, and a city with no term set left shows no search (\`v3/docs/DECISIONS.md\`, \"Search refreshes itself monthly on the Mac\"). A start month never moves later; a city comes back only if a later month's downloads bring one of its term sets back inside that check." \
    "Nothing is held back for it. Pull request #$2 lists every start month that moved and merges itself when its checks pass. Nothing needs doing: close this issue once it is read. To have a city looked at, open the OurCityHealth project and ask Claude which download moved it."
}
# Two kinds of news are said once a month for each thing they are about: a city the downloads
# hide, and a study city left on the study's data (below). Every hourly run finds them again
# until the pull request has merged, so what was said is kept in a record of the month's, a
# name a line. The lines handed in begin with that name and a colon.
once_a_month() { # once_a_month <record's name> <what it holds> <log words> <title> <note function> <lines> <pull request> [last]
  local name="$1" what="$2" words="$3" title="$4" note_of="$5" lines="$6" pr="$7" last="${8:-}"
  local said="$STATE/$1-$MONTH" new line how now again="" note record=1
  # Something of the record's name that is no file (a folder, a pipe) is no record: it is
  # not read, and nothing is written over it.
  if [ -e "$said" ] && [ ! -f "$said" ]; then record=0; fi
  new="$(printf '%s\n' "$lines" | while IFS= read -r line; do
    [ -n "$line" ] || continue
    if [ "$record" = 1 ] && [ -f "$said" ] && grep -q -x -F -- "${line%%:*}" "$said" 2>/dev/null; then continue; fi
    printf '%s\n' "$line"
  done)"
  [ -n "$new" ] || return 0
  say "$words: $(printf '%s' "$new" | sed 's/:.*//' | tr '\n' ' ')"
  # The record is written first, beside the old one, and takes its place only once GitHub
  # took the issue: nothing is dropped unsaid. Where the record cannot be written (a full
  # disk) or read every hourly run would find the lines new and say them again, so without
  # a record the job falls back on the limit every issue has, once a day.
  how="more"
  if [ "$record" = 0 ]; then how=""
  elif [ -f "$said" ]; then cp "$said" "$said.new" 2>/dev/null || how=""
  else : 2>/dev/null >"$said.new" || how=""
  fi
  if [ -n "$how" ]; then
    printf '%s\n' "$new" | sed 's/:.*//' 2>/dev/null >>"$said.new" || how=""
  fi
  [ -n "$how" ] || say "the record of $what cannot be written; said at most once a day"
  note="$("$note_of" "$new" "$pr")"
  # Before a merge the daily limit is not applied even without a record: said twice is
  # better than not at all. Once for a commit, though, which a mark keeps: a merge GitHub
  # refuses is tried again every hour. Where the mark cannot be made either, the daily
  # limit stands.
  now="$how"
  if [ "$last" = last ] && [ -z "$how" ]; then
    again="$STATE/$name-last-$(git rev-parse HEAD 2>/dev/null)"
    if [ ! -e "$again" ] && : 2>/dev/null >"$again"; then now="more"; else again=""; fi
  fi
  if issue "$title" "$note" "$now"; then
    [ -z "$how" ] || mv -f "$said.new" "$said" 2>/dev/null
  elif [ "$last" = last ]; then
    # Kept on the Mac, it will be said: it is on record from now.
    if owe "$title" "$note"; then
      [ -z "$how" ] || mv -f "$said.new" "$said" 2>/dev/null
    else
      say "it could be neither said nor kept: $words $(printf '%s' "$new" | sed 's/:.*//' | tr '\n' ' ')"
      [ -z "$again" ] || rm -f "$again" 2>/dev/null
    fi
  fi
  rm -f "$said.new" 2>/dev/null
  return 0
}
hidden_cities() { # hidden_cities <pull request> [last]: say the cities the branch hides against the
                  # data branch. With `last` (the merge comes next) nothing may be left for a later run.
  local pr="$1" last="${2:-}" there="$STATE/base-staged"
  local lost="" title note
  # The cities whose search is shown on the data branch and not here, a line each. A
  # comparison that cannot be made is no answer, which is not "no city".
  rm -rf "$there"
  if mkdir -p "$there" 2>"$COMPARE_LOG" \
     && git archive "origin/$BASE" v3/pipeline/staged/search 2>>"$COMPARE_LOG" | tar -x -C "$there" 2>>"$COMPARE_LOG" \
     && lost="$(och search compare --against "$there/v3/pipeline/staged/search" --lost 2>>"$COMPARE_LOG")"; then
    rm -rf "$there"
  else
    rm -rf "$there"
    # The pull request says the comparison could not be made, and merges all the same.
    say "the comparison with $BASE could not be made"
    title="Monthly refresh: the search job cannot tell whether the downloads for $MONTH hide a city"
    note="\`python -m och_pipeline search compare\` could not compare the staged search files of pull request #$pr with those of \`$BASE\`, so the job cannot say whether the downloads for $MONTH take any city's search away. The pull request is not held for it: it merges itself when its checks pass.

Open the OurCityHealth project and ask Claude to compare the pull request's search files with \`$BASE\`. The log is at \`$LOG\` on the Mac. What the comparison printed, last lines:

$(log_tail "$COMPARE_LOG")"
    if ! issue "$title" "$note" && [ "$last" = last ]; then
      owe "$title" "$note" || say "it could be neither said nor kept: $title"
    fi
    return 0
  fi
  [ -n "$lost" ] || return 0
  once_a_month hidden "hidden cities" "the downloads hide" \
    "Monthly refresh: the search downloads for $MONTH hide a city" hidden_note "$lost" "$pr" "$last"
}

# ------------------------------------------------------------------ a study city left on the study's data
# Hong Kong and New York are pulled with the study's three requests (DECISIONS.md,
# 2026-12-30). A city's search file is built from those downloads only once they are complete
# and agree with the study's published shares; until then it stays the study's table, which
# is not refreshed and goes stale. A city left on that table is said in an issue, once a
# month for each reason: requests that are not complete, or downloads that do not agree. The
# pull request is not held for it. The job asks when the hidden cities are asked for, and
# for the same reason once more before the merge: after it no run comes this far until the
# next download.
STUDY_LOG="$STATE/study.log"
kept_note() { # kept_note <the cities, a line each> <pull request>
  printf '%s\n\n%s\n\n%s\n\n%s\n' \
    "With the Google Trends downloads for $MONTH staged, this search file is still the fall study's table and not built from the month's downloads:" \
    "$(printf '%s\n' "$1" | sed 's/^/    /')" \
    "Hong Kong and New York are pulled with the study's three requests. A city's search file is built from those downloads once each request has enough downloads of one range, and only if the shares computed from them agree with the study's published shares within the lines written on 30 December 2026, before any such download existed (\`v3/docs/DECISIONS.md\`, \"Hong Kong and New York are pulled monthly\"). The lines are not moved to make a city's search appear. The study's table is not refreshed: once it counts as stale, the site hides the city's search line and the results that read it." \
    "Nothing is held back for it. Pull request #$2 says which downloads each city is built from and merges itself when its checks pass. Where requests are not complete the job keeps pulling, and nothing needs doing. Where the downloads do not agree with the study's, open the OurCityHealth project and ask Claude to look at \`method.study_agreement\` in the city's search file."
}
study_cities() { # study_cities <pull request> [last]: say the study cities left on the study's table.
                 # With `last` (the merge comes next) nothing may be left for a later run.
  local pr="$1" last="${2:-}" kept="" title note
  # No answer is not "both cities are on the month's downloads".
  if ! kept="$(och search study --kept 2>"$STUDY_LOG")"; then
    say "which data Hong Kong and New York are built from could not be read"
    title="Monthly refresh: the search job cannot tell which data Hong Kong and New York are built from"
    note="\`python -m och_pipeline search study\` gave no answer for pull request #$pr, so the job cannot say whether Hong Kong's and New York's search files are built from the downloads for $MONTH or are still the fall study's table. The pull request is not held for it: it merges itself when its checks pass.

Open the OurCityHealth project and ask Claude to run \`search study\` on the pull request's branch. The log is at \`$LOG\` on the Mac. What the command printed, last lines:

$(log_tail "$STUDY_LOG")"
    if ! issue "$title" "$note" && [ "$last" = last ]; then
      owe "$title" "$note" || say "it could be neither said nor kept: $title"
    fi
    return 0
  fi
  [ -n "$kept" ] || return 0
  once_a_month kept "cities left on the study's data" "left on the study's data" \
    "Monthly refresh: the search downloads for $MONTH leave a city on the study's data" kept_note "$kept" "$pr" "$last"
}

# ------------------------------------------------------------------ 5. merge (looked at first)
merge_open_pr() {
  local pr="" head="" other auto ids id started=0
  local found
  git rev-parse -q --verify "origin/$BR" >/dev/null || return 0
  if ! found="$(own_pr)"; then
    say "the pull request could not be read: $(gh_trouble); nothing is merged this run"
    return 0
  fi
  read -r pr head <<<"$found"
  [ -n "$pr" ] || return 0
  # Only the commit this run has in hand: the one just fetched, with the data branch in it.
  # Anything else is pushed below, and its checks are read by a later run.
  [ "$head" = "$(git rev-parse "origin/$BR")" ] && [ "$head" = "$(git rev-parse HEAD)" ] || return 0
  local state
  state="$(checks_of "$pr")"
  [ "$state" = unknown ] || rm -f "$STATE/checks_unread"
  case "$state" in
    pass) ;;
    running) say "pull request $pr: checks running"; return 0 ;;
    unknown)
      # Not a failed check: nothing is run again. Said in an issue only if it lasts.
      say "pull request $pr: the checks could not be read: $(gh_trouble); read again next run"
      [ -f "$STATE/checks_unread" ] || date -u +%s >"$STATE/checks_unread"
      if [ "$(since "$STATE/checks_unread")" -ge 21600 ]; then
        issue "Monthly refresh: the search job cannot read its pull request's checks" \
          "$(fail_note "For six hours or more \`gh pr checks\` has given no answer for pull request #$pr, so the job cannot tell whether to merge it. It is neither merged nor reported as failed.")"
      fi
      return 0 ;;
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
  # The last moment at which the cities this pull request hides can be told from the data
  # branch. The worktree is at the commit about to be merged.
  hidden_cities "$pr" last
  study_cities "$pr" last
  # GitHub merges only if the pull request is still at the commit read above. A commit that
  # reached the branch since then has had neither its checks nor its files looked at.
  if gh pr merge "$pr" --repo "$GH_REPO" --squash --match-head-commit "$head" --author-email "$EMAIL" \
       --subject "Search: Google Trends data through $MONTH (#$pr)" --body "" >/dev/null 2>>"$LOG"; then
    date -u +%s >"$STATE/last_merge"
    say "merged pull request $pr at $head"
    git fetch -q --prune origin 2>>"$LOG" || true
    # The branch starts again from the data branch, which now holds these downloads.
    start_again
  elif ! found="$(own_pr)"; then
    # GitHub may have merged it and the answer was lost. The next run finds out.
    say "the merge of pull request $pr got no answer: $(gh_trouble); the next run looks again"
  elif [ "$(printf '%s' "$found" | cut -d' ' -f2)" != "$head" ]; then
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
# Counted with the job's own Python (macOS's own python3 is 3.9), and a count that failed is
# never read as "none due": the job would then download nothing, hour after hour, in silence.
if ! DUE_LIST="$("$PY" "$P/tools/trends/due_jobs.py" "$P" 0 2>"$PLAN_LOG")"; then
  say "the requests due could not be counted"
  issue "Monthly refresh: the search job cannot count the requests due" \
    "$(fail_note "\`tools/trends/due_jobs.py\` failed, so the job cannot tell which requests to download and did nothing this run. What it printed, last lines:")

$(log_tail "$PLAN_LOG")"
  backoff 21600; exit 1
fi
DUE="$(printf '%s\n' "$DUE_LIST" | grep -c . || true)"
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
    ROWS="$(wc -l <"$WT/$RAW/manifest.csv" 2>/dev/null | tr -d ' ')"
    # (The job's Python first on the PATH: run_round.sh calls python3 for the same count.)
    PATH="$VENV/bin:$PATH" bash "$P/tools/trends/run_round.sh" "$ROUND_SIZE"
    rc=$?
    commit_raw "Search: Trends round (%d downloads)" || true
    if [ "$(wc -l <"$WT/$RAW/manifest.csv" 2>/dev/null | tr -d ' ')" != "$ROWS" ]; then
      rm -f "$STATE/round_empty"
      [ "$rc" -eq 2 ] && backoff 10800   # blocked or a page that did not load: three hours
    else
      # A round that wrote nothing down (a block at the first request, or every request
      # failing its page check) leaves every request due, and the next hour would ask for
      # all of them again: three hours, whatever the round's exit code. A day of such
      # rounds is said in an issue; until now a block that did not lift said nothing
      # before the 12th.
      EMPTY_SINCE="" EMPTY_N=""
      read -r EMPTY_SINCE EMPTY_N 2>/dev/null <"$STATE/round_empty"
      case "$EMPTY_SINCE$EMPTY_N" in ''|*[!0-9]*) EMPTY_SINCE="$(date -u +%s)" EMPTY_N=0 ;; esac
      [ -n "$EMPTY_N" ] || EMPTY_N=0
      EMPTY_N=$((EMPTY_N + 1))
      echo "$EMPTY_SINCE $EMPTY_N" >"$STATE/round_empty"
      say "the round brought nothing (round $EMPTY_N in a row)"
      if [ "$EMPTY_N" -ge 3 ] && [ $(( $(date -u +%s) - EMPTY_SINCE )) -ge 86400 ]; then
        issue "Monthly refresh: the search job's rounds bring no downloads" \
          "$(fail_note "The last $EMPTY_N rounds of Google Trends requests, over a day or more, brought no download and no answer: Google blocks the Mac's browser (a captcha, a consent or sign-in page), or its page changed and every request fails its page check. The job tries again every three hours. The browser's last screens are in \`tools/trends/local/screens\` in the job's worktree.")"
      fi
      backoff 10800
    fi
    if raw_left; then kept_uncommitted; fi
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
# Which downloads Hong Kong's and New York's search files are built from, a line each.
if ! STUDY="$(och search study 2>>"$BUILD_LOG")"; then
  STUDY="(which downloads Hong Kong's and New York's search files are built from could not be read; see the files)"
fi
BODY="Google Trends downloads for $MONTH from the monthly job on the Mac (\`v3/pipeline/tools/trends/monthly.sh\`), staged, with the search files and \`v3/data\` rebuilt from them. Only data, downloads and the pull plan change. It merges itself when its checks pass.

What it changes for search against \`$BASE\`, as \`search compare\` reports it. A new download can move a city's start month earlier and so hide a city; any that does is named here, and in an issue labeled \`refresh\`.

\`\`\`
$REPORT
\`\`\`"
if [ -n "$STUDY" ]; then
  BODY="$BODY

Hong Kong and New York are pulled with the fall study's three requests. Their search files are built from those downloads once each request is complete and the shares agree with the study's published shares, and stay the study's table until then (\`search study\`):

\`\`\`
$STUDY
\`\`\`"
fi

PR=""
if ! FOUND="$(own_pr)"; then
  # Not "none open": opening one now could be a second pull request for the same branch.
  say "GitHub could not be asked for the pull request: $(gh_trouble); the next run looks again"
  exit 0
fi
read -r PR _ <<<"$FOUND"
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
# A city whose search the downloads take away is said in an issue too (above, "a city the
# downloads hide"). The job looks once more before it merges.
if [ -n "$PR" ]; then hidden_cities "$PR"; study_cities "$PR"; fi
# The pull request's checks are read by the next run, before its round (step 5, above).
