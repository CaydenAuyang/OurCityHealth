#!/bin/bash
# Remove the monthly search job from Cayden's Mac and leave nothing of it behind.
#
#   bash uninstall_monthly.sh --dry-run   change nothing; print what it would remove
#   bash uninstall_monthly.sh             remove it
#   bash uninstall_monthly.sh --discard   remove it even though downloads on this Mac have
#                                         not reached GitHub (they are lost)
#
#   --repo DIR   the OurCityHealth checkout the job's worktree was made from (default: read
#                from the worktree, else the checkout this script sits in)
#
# What it removes: the launchd job and its file, the job's worktree (with the Space step,
# browser logs and screenshots in its git-ignored folder), this Mac's search/pulls-* branches,
# the job's state folder (log, Python environment, marks) and launchd's own log file.
#
# What it does not touch: GitHub (search/pulls-* branches and pull requests there stay; it
# lists them), the checkout you work in, the old loop's folder, and the Ego Lite task Space
# "och-trends", which the old loop made and which is the browser's, not the job's.
#
# It refuses, and changes nothing, while downloads are on this Mac only (uncommitted in the
# worktree, or on a search/pulls-* branch that was not pushed) or while a run is going on,
# unless --discard is given. To get such downloads to GitHub first, run the job once more:
# bash ~/Code/och-search/v3/pipeline/tools/trends/monthly.sh
set -u

LABEL="com.ourcityhealth.search-monthly"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="" DRY=0 DISCARD=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --discard) DISCARD=1 ;;
    --repo) REPO="${2:-}"; shift ;;
    -h|--help) sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "uninstall_monthly.sh: unknown argument: $1 (see --help)" >&2; exit 64 ;;
  esac
  shift
done
WT="${OCH_SEARCH_WT:-$HOME/Code/och-search}"
STATE="${OCH_SEARCH_STATE:-$HOME/Library/Application Support/och-search}"
DEST="$HOME/Library/LaunchAgents/$LABEL.plist"
OUT="$HOME/Library/Logs/och-search-monthly.out"
RAW="v3/pipeline/inputs/search/raw"
# The checkout the worktree belongs to: the worktree knows it.
if [ -z "$REPO" ] && [ -e "$WT/.git" ]; then
  common="$(git -C "$WT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  case "$common" in */.git) REPO="${common%/.git}" ;; esac
fi
if [ -z "$REPO" ]; then REPO="$(cd "$HERE/../../../.." 2>/dev/null && pwd)"; fi
have_repo=0
if git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1; then have_repo=1; fi

stop() { echo "uninstall_monthly.sh: $*" >&2; exit 1; }
step() { if [ "$DRY" = 1 ]; then echo "would: $*"; else echo "$*"; fi; }
case "$WT" in ""|/|"$HOME"|"$REPO") stop "refusing to remove $WT" ;; esac
case "$STATE" in ""|/|"$HOME"|"$REPO"|"$WT") stop "refusing to remove $STATE" ;; esac

# ------------------------------------------------------------------ what would be lost
lost=""
if [ -e "$WT/.git" ]; then
  n="$(git -C "$WT" status --porcelain -- "$RAW" 2>/dev/null | grep -c . || true)"
  if [ "$n" -gt 0 ]; then lost="$lost
  $n download file(s) in $WT that are not committed"; fi
fi
if [ "$have_repo" = 1 ]; then
  while IFS= read -r b; do
    [ -n "$b" ] || continue
    n="$(git -C "$REPO" rev-list --count "$b" --not --remotes=origin 2>/dev/null || echo 0)"
    if [ "$n" -gt 0 ]; then lost="$lost
  $n commit(s) on ${b#refs/heads/} that are not on GitHub"; fi
  done < <(git -C "$REPO" for-each-ref --format='%(refname)' 'refs/heads/search/pulls-*')
fi
running=0
if [ -d "$STATE/lock" ] && [ -z "$(find "$STATE/lock" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then running=1; fi
if [ -n "$lost" ] || [ "$running" = 1 ]; then
  [ "$running" = 1 ] && echo "A run of the job is going on now (it ends within the hour)."
  [ -n "$lost" ] && echo "On this Mac only, and lost if the job is removed now:$lost"
  if [ "$DISCARD" = 0 ]; then
    echo "Nothing was removed. Let the job push first (bash $WT/v3/pipeline/tools/trends/monthly.sh), wait for a run to end, or pass --discard."
    [ "$DRY" = 1 ] && exit 0
    exit 1
  fi
  echo "--discard was given: going on."
fi

# ------------------------------------------------------------------ remove
step "stop the launchd job $LABEL (launchctl bootout gui/$(id -u)/$LABEL)"
if [ "$DRY" = 0 ] && command -v launchctl >/dev/null 2>&1; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
fi
if [ -e "$DEST" ]; then step "remove $DEST"; [ "$DRY" = 1 ] || rm -f "$DEST"; fi
if [ -e "$WT" ]; then
  step "remove the worktree $WT (with its git-ignored local folder: Space step, browser logs, screenshots)"
  if [ "$DRY" = 0 ]; then
    if [ "$have_repo" = 1 ]; then git -C "$REPO" worktree remove --force "$WT" 2>/dev/null || true; fi
    rm -rf "$WT"
  fi
fi
if [ "$have_repo" = 1 ]; then
  [ "$DRY" = 1 ] || git -C "$REPO" worktree prune 2>/dev/null
  while IFS= read -r b; do
    [ -n "$b" ] || continue
    step "delete this Mac's branch ${b#refs/heads/}"
    [ "$DRY" = 1 ] || git -C "$REPO" update-ref -d "$b"
  done < <(git -C "$REPO" for-each-ref --format='%(refname)' 'refs/heads/search/pulls-*')
fi
if [ -e "$STATE" ]; then step "remove the state folder $STATE (log, Python environment, marks)"; [ "$DRY" = 1 ] || rm -rf "$STATE"; fi
if [ -e "$OUT" ]; then step "remove $OUT"; [ "$DRY" = 1 ] || rm -f "$OUT"; fi

# ------------------------------------------------------------------ what is left
if [ "$DRY" = 1 ]; then echo "Dry run: nothing was removed."; exit 0; fi
left=""
for p in "$DEST" "$WT" "$STATE" "$OUT"; do [ -e "$p" ] && left="$left $p"; done
if command -v launchctl >/dev/null 2>&1 && launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then left="$left launchd:$LABEL"; fi
if [ "$have_repo" = 1 ] && [ -n "$(git -C "$REPO" for-each-ref 'refs/heads/search/pulls-*')" ]; then left="$left branches:search/pulls-*"; fi
if [ -n "$left" ]; then stop "still there:$left"; fi
echo "Nothing of the job is left on this Mac."
if [ "$have_repo" = 1 ]; then
  there="$(git -C "$REPO" ls-remote --heads origin 'search/pulls-*' 2>/dev/null | sed 's#.*refs/heads/#  #')"
  if [ -n "$there" ]; then
    echo "Still on GitHub, untouched (delete them there if they are not wanted):"
    echo "$there"
  fi
fi
echo "Not the job's, and left as they are: the Ego Lite task Space \"och-trends\" and the old loop's folder."
