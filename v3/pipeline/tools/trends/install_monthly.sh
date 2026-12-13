#!/bin/bash
# Install (or reinstall) the hourly launchd job that runs monthly.sh, on Cayden's Mac.
#
#   bash v3/pipeline/tools/trends/install_monthly.sh            # install and start
#   bash v3/pipeline/tools/trends/install_monthly.sh --remove   # stop and remove
#
# The job runs the copy of monthly.sh in its own worktree (~/Code/och-search), so the script
# it runs is always the data branch's, not whatever this checkout has.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.ourcityhealth.search-monthly"
DEST="$HOME/Library/LaunchAgents/$LABEL.plist"
WT="${OCH_SEARCH_WT:-$HOME/Code/och-search}"
REPO="$(cd "$HERE/../../../.." && pwd)"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
if [ "${1:-}" = "--remove" ]; then
  rm -f "$DEST"
  echo "removed $LABEL"
  exit 0
fi
if [ ! -e "$WT/.git" ]; then
  git -C "$REPO" fetch -q origin
  git -C "$REPO" worktree add --detach "$WT" origin/v3
fi
SCRIPT="$WT/v3/pipeline/tools/trends/monthly.sh"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
sed -e "s#@HOME@#$HOME#g" -e "s#@SCRIPT@#$SCRIPT#g" "$HERE/launchd/$LABEL.plist" >"$DEST"
plutil -lint "$DEST" >/dev/null
launchctl bootstrap "gui/$(id -u)" "$DEST"
echo "installed $LABEL: runs $SCRIPT every hour; log in ~/Library/Application Support/och-search/monthly.log"
