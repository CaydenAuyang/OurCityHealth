#!/bin/bash
# Install (or reinstall) the hourly launchd job that runs monthly.sh, on Cayden's Mac.
#
#   bash install_monthly.sh --dry-run     change nothing; print every step it would take, the
#                                         Space step it would write, and what the job's first
#                                         run would do (monthly.sh --dry-run)
#   bash install_monthly.sh               install and start
#
#   --repo DIR         the OurCityHealth checkout the job's worktree is made from (default:
#                      the checkout this script sits in)
#   --space-from FILE  the Ego Lite Space step to install, when it is not found by itself
#   --old-local DIR    the old loop's git-ignored folder (default: DIR/v3/pipeline/tools/
#                      trends/local of the checkout)
#
# What it puts on the Mac, and nothing else (uninstall_monthly.sh takes all of it away):
#   ~/Code/och-search                              the job's own git worktree
#   ~/Code/och-search/v3/pipeline/tools/trends/local/space.sh   the Ego Lite Space step
#   ~/Library/LaunchAgents/com.ourcityhealth.search-monthly.plist
#   ~/Library/Application Support/och-search       made by the job: log, state, Python
#   ~/Library/Logs/och-search-monthly.out          made by launchd
#
# The Space step. Ego Lite can open on another browser profile than the main one, and the
# search job must only ever use the main one. The old loop (tools/trends/local/loop.sh,
# git-ignored, on the Mac only) recreated its task Space "och-trends" on the main profile
# before each round. That step is taken from there into the job's own git-ignored folder: an
# existing space.sh is copied; otherwise the function of loop.sh with "space" in its name is
# copied with the settings it reads. loop.sh is only read, never run. If neither is found
# the install stops and says what to hand it. The monthly job runs the step before each
# round and downloads nothing when it is missing or fails.
#
# The job goes by UTC ("from the 3rd" is the 3rd by UTC), so it does the same thing in Hong
# Kong, New York and on a plane between them.
set -u

LABEL="com.ourcityhealth.search-monthly"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="" SPACE_FROM="" OLD_LOCAL="" DRY=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --repo) REPO="${2:-}"; shift ;;
    --space-from) SPACE_FROM="${2:-}"; shift ;;
    --old-local) OLD_LOCAL="${2:-}"; shift ;;
    --remove) echo "install_monthly.sh: to remove the job run uninstall_monthly.sh" >&2; exit 64 ;;
    -h|--help) sed -n '2,32p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "install_monthly.sh: unknown argument: $1 (see --help)" >&2; exit 64 ;;
  esac
  shift
done
if [ -z "$REPO" ]; then REPO="$(cd "$HERE/../../../.." 2>/dev/null && pwd)"; fi
WT="${OCH_SEARCH_WT:-$HOME/Code/och-search}"
STATE="${OCH_SEARCH_STATE:-$HOME/Library/Application Support/och-search}"
EGO="${EGO_BROWSER:-$HOME/.local/bin/ego-browser}"
AGENTS="$HOME/Library/LaunchAgents"
DEST="$AGENTS/$LABEL.plist"
TOOLS="v3/pipeline/tools/trends"
[ -n "$OLD_LOCAL" ] || OLD_LOCAL="$REPO/$TOOLS/local"
SPACE_DEST="$WT/$TOOLS/local/space.sh"

stop() { echo "install_monthly.sh: $*" >&2; exit 1; }
step() { if [ "$DRY" = 1 ]; then echo "would: $*"; else echo "$*"; fi; }

# ------------------------------------------------------------------ what has to be true first
for p in "$HOME" "$REPO" "$WT" "$STATE"; do
  case "$p" in *[\&\<\>\#\\\"]*|*$'\n'*) stop "a path holds a character the launchd file cannot carry: $p" ;; esac
done
git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || stop "$REPO is not a git checkout (pass --repo DIR)"
missing=""
for tool in git gh python3 shasum tar launchctl plutil; do
  command -v "$tool" >/dev/null 2>&1 || missing="$missing $tool"
done
[ -x "$EGO" ] || missing="$missing ego-browser($EGO)"
if [ -n "$missing" ]; then
  if [ "$DRY" = 1 ]; then echo "MISSING on this machine:$missing. A real install stops here."
  else stop "missing on this machine:$missing"; fi
fi
PYV="$("${OCH_PYTHON:-python3}" -c 'import sys; print("%d.%d" % sys.version_info[:2]); sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null)" \
  || { if [ "$DRY" = 1 ]; then echo "python3 is ${PYV:-not there}: the pipeline needs 3.11 or newer. A real install stops here."; else stop "python3 is ${PYV:-not there}: the pipeline needs 3.11 or newer (set OCH_PYTHON to one)"; fi; }
if command -v gh >/dev/null 2>&1 && ! gh auth status >/dev/null 2>&1; then
  if [ "$DRY" = 1 ]; then echo "gh is not signed in. A real install stops here."; else stop "gh is not signed in (gh auth login)"; fi
fi
# Two jobs asking Google at once double the rate and get both blocked.
if pgrep -f "$TOOLS/local/loop.sh" >/dev/null 2>&1; then
  if [ "$DRY" = 1 ]; then echo "The old loop (local/loop.sh) is RUNNING. A real install stops here; it is not stopped for you."
  else stop "the old loop (local/loop.sh) is running; this script does not stop it, and does not install beside it"; fi
fi

if git -C "$REPO" fetch -q --prune origin 2>/dev/null; then :; else
  if [ "$DRY" = 1 ]; then echo "GitHub: fetch failed. What follows is from the last fetch."; else stop "git fetch failed (network, or the GitHub sign-in)"; fi
fi
if git -C "$REPO" cat-file -e origin/main:v3/pipeline/config/release.yml 2>/dev/null; then BASE=main; else BASE=v3; fi
# The job runs the code of the data branch, so the job has to be on it.
git -C "$REPO" cat-file -e "origin/$BASE:$TOOLS/monthly.sh" 2>/dev/null \
  || stop "origin/$BASE does not hold $TOOLS/monthly.sh yet. The job works from $BASE and runs its code, so the job has to be merged there first."
echo "Data branch: $BASE. Checkout: $REPO."

# ------------------------------------------------------------------ the Space step
space_text() { # the text of space.sh on stdout; 1 when it cannot be found
  local loop="$OLD_LOCAL/loop.sh" name fn vars
  if [ -n "$SPACE_FROM" ]; then
    [ -f "$SPACE_FROM" ] || return 1
    cat "$SPACE_FROM"; return 0
  fi
  if [ -f "$OLD_LOCAL/space.sh" ]; then cat "$OLD_LOCAL/space.sh"; return 0; fi
  [ -f "$loop" ] || return 1
  name="$(sed -n -E 's/^(function[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*[Ss]pace[A-Za-z0-9_]*)[[:space:]]*(\(\))?[[:space:]]*\{.*$/\2/p' "$loop" | head -n 1)"
  [ -n "$name" ] || return 1
  fn="$(awk -v name="$name" '
    !infn && $0 ~ "^(function[ \t]+)?" name "[ \t]*(\\(\\))?[ \t]*\\{" { infn = 1 }
    infn { print }
    infn && /^\}/ { exit }
  ' "$loop")"
  # The settings the function may read: every line of loop.sh, before the function, that
  # only sets a variable.
  vars="$(awk -v name="$name" '
    $0 ~ "^(function[ \t]+)?" name "[ \t]*(\\(\\))?[ \t]*\\{" { exit }
    /^(export[ \t]+)?[A-Za-z_][A-Za-z0-9_]*=/ { print }
  ' "$loop")"
  printf '%s\n' '#!/bin/bash' \
    "# The Ego Lite Space step of the search job. install_monthly.sh took it from the old" \
    "# loop: the settings loop.sh makes and its function $name. The monthly job runs this" \
    "# before each round and downloads nothing when it fails." \
    'set -u' "$vars" "$fn" "$name"
}
SPACE_TEXT="$(space_text)" || SPACE_TEXT=""
if [ -z "$SPACE_TEXT" ]; then
  if [ -n "$SPACE_FROM" ]; then why="--space-from $SPACE_FROM is not a file"
  elif [ -f "$OLD_LOCAL/loop.sh" ]; then why="$OLD_LOCAL/loop.sh has no function with \"space\" in its name"
  else why="neither space.sh nor loop.sh is in $OLD_LOCAL"; fi
  msg="The Ego Lite Space step was not found: $why. Put the lines of the old loop that recreate the och-trends Space on the main profile into a file and pass it with --space-from FILE (or name the old loop's folder with --old-local DIR)."
  if [ "$DRY" = 1 ]; then echo "$msg A real install stops here."; else stop "$msg"; fi
elif ! printf '%s\n' "$SPACE_TEXT" | bash -n 2>/dev/null; then
  msg="The Space step that was found is not a shell script bash can read. Hand a corrected one over with --space-from FILE."
  if [ "$DRY" = 1 ]; then echo "$msg A real install stops here."; SPACE_TEXT=""; else stop "$msg"; fi
fi

# ------------------------------------------------------------------ the steps
if [ -e "$WT/.git" ]; then echo "Worktree: $WT is there."
else
  step "make the job's worktree: git -C $REPO worktree add --detach $WT origin/$BASE"
  if [ "$DRY" = 0 ]; then
    mkdir -p "$(dirname "$WT")"
    git -C "$REPO" worktree add --detach "$WT" "origin/$BASE" >/dev/null || stop "could not make the worktree"
  fi
fi
if [ -n "$SPACE_TEXT" ]; then
  step "write the Space step to $SPACE_DEST (git-ignored, on this Mac only)"
  if [ "$DRY" = 1 ]; then
    echo "----- the Space step it would write -----"
    printf '%s\n' "$SPACE_TEXT"
    echo "-----------------------------------------"
  else
    mkdir -p "$(dirname "$SPACE_DEST")"
    git -C "$WT" check-ignore -q "$TOOLS/local/space.sh" || stop "$TOOLS/local/ is not git-ignored in the worktree; nothing written"
    printf '%s\n' "$SPACE_TEXT" >"$SPACE_DEST" && chmod 700 "$SPACE_DEST"
  fi
fi
if [ -f "$OLD_LOCAL/taskspace.txt" ] && [ ! -f "$WT/$TOOLS/local/taskspace.txt" ]; then
  step "copy the old loop's Space id (taskspace.txt) beside it, so the job uses the same Space"
  [ "$DRY" = 1 ] || cp "$OLD_LOCAL/taskspace.txt" "$WT/$TOOLS/local/taskspace.txt"
fi

SCRIPT="$WT/$TOOLS/monthly.sh"
PLIST="$(git -C "$REPO" show "origin/$BASE:$TOOLS/launchd/$LABEL.plist" \
  | sed -e "s#@HOME@#$HOME#g" -e "s#@SCRIPT@#$SCRIPT#g" -e "s#@REPO@#$REPO#g" -e "s#@WT@#$WT#g" -e "s#@STATE@#$STATE#g")"
[ -n "$PLIST" ] || stop "origin/$BASE does not hold the launchd file"
step "write $DEST and load it into this session (launchctl bootstrap gui/$(id -u)): the job then runs now and every hour"
if [ "$DRY" = 1 ]; then
  echo "----- the launchd file it would write -----"
  printf '%s\n' "$PLIST"
  echo "-------------------------------------------"
  echo
  echo "===== what the job's first run would do (monthly.sh --dry-run) ====="
  if [ -e "$WT/.git" ]; then RUN="$SCRIPT"; else RUN="$HERE/monthly.sh"; fi
  OCH_SEARCH_REPO="$REPO" OCH_SEARCH_WT="$WT" OCH_SEARCH_STATE="$STATE" /bin/bash "$RUN" --dry-run
  echo
  echo "Dry run: nothing was installed, written or started."
  exit 0
fi
mkdir -p "$AGENTS" "$HOME/Library/Logs"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
printf '%s\n' "$PLIST" >"$DEST"
chmod 644 "$DEST"
plutil -lint "$DEST" >/dev/null || { rm -f "$DEST"; stop "the launchd file did not pass plutil; nothing loaded"; }
launchctl bootstrap "gui/$(id -u)" "$DEST" || stop "launchctl would not load $DEST"
echo "Installed $LABEL. It runs $SCRIPT now and every hour."
echo "Log: $STATE/monthly.log. To see what the next run would do: bash $SCRIPT --dry-run"
echo "To remove everything: bash $WT/$TOOLS/uninstall_monthly.sh"
