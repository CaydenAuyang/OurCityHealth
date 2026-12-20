#!/bin/bash
# One round of Google Trends pulls for v3 search, on Cayden's Mac, through Ego Lite.
#
#   bash v3/pipeline/tools/trends/run_round.sh            # next jobs that still need a pull
#   bash v3/pipeline/tools/trends/run_round.sh 40         # at most 40 jobs this round
#   bash v3/pipeline/tools/trends/run_round.sh 0 JOB_ID…  # only the jobs named
#
# A job is due when it has fewer pulls than pulls_target and its last pull is at least
# min_hours_between_pulls old (plan.json). Each job is one call to the browser
# (download_job.mjs) in the one task Space "och-trends". Between jobs it waits wait_seconds.
# It stops the whole round at the first captcha, 429, consent wall, chart error or timeout.
# Exit codes: 0 = round finished, 2 = stopped by a block or a page that did not load,
#             3 = finished but a job failed its page check or had too little data.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"   # v3/pipeline
EGO="${EGO_BROWSER:-$HOME/.local/bin/ego-browser}"
LOCAL="$HERE/local"
mkdir -p "$LOCAL/round_logs" "$ROOT/inputs/search/raw"
ROUND_ID="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$LOCAL/round_logs/round_${ROUND_ID}.log"
LIMIT="${1:-60}"
shift || true

if [ "$#" -gt 0 ]; then
  TODO="$*"
else
  TODO="$(python3 "$HERE/due_jobs.py" "$ROOT" "$LIMIT")"
fi
read -r WMIN WMAX < <(python3 -c "import json,sys;p=json.load(open(sys.argv[1]));print(*p['wait_seconds'])" "$ROOT/inputs/search/plan.json")

# A request's id is written into the first line of the script handed to the browser, between
# double quotes, and names the folder its download is saved in. The plan makes ids of
# letters, digits, dot, dash and underscore (plan.py, job_id). An id of any other form would
# end those quotes and be read as script in a browser signed in as Cayden, or name a folder
# outside the downloads. A round that is handed one asks nothing at all: a plan that holds
# it is not the plan the pipeline wrote.
set -f   # the ids are split on spaces below and are never file name patterns
plain_id() { local LC_ALL=C; case "$1" in ""|.|..|*[!A-Za-z0-9._-]*) return 1 ;; esac; }
for job in $TODO; do
  if ! plain_id "$job"; then
    echo "STOPPED before the first request: a request id is not of the form the plan makes (letters, digits, dot, dash, underscore)." | tee -a "$LOG"
    exit 2
  fi
done

echo "round $ROUND_ID: $(echo "$TODO" | wc -w | tr -d ' ') jobs" | tee -a "$LOG"
first=1
soft_fail=0
for job in $TODO; do
  if [ "$first" -eq 0 ]; then
    pause=$((WMIN + RANDOM % (WMAX - WMIN + 1)))
    echo "waiting ${pause}s" | tee -a "$LOG"
    sleep "$pause"
  fi
  first=0
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) start $job" | tee -a "$LOG"
  out="$( { printf 'const OCH = { root: "%s", job: "%s" };\n' "$ROOT" "$job"; cat "$HERE/download_job.mjs"; } | "$EGO" nodejs 2>&1 )"
  echo "$out" | tail -n 4 | tee -a "$LOG"
  status="$(echo "$out" | grep -o 'OCH_STATUS=[a-z_]*' | tail -n 1 | cut -d= -f2)"
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $job status=${status:-none}" | tee -a "$LOG"
  case "${status:-none}" in
    ok) ;;
    no_data|check_failed) soft_fail=1 ;;
    *)
      echo "STOPPED at $job (status=${status:-none}). Not trying the rest this round." | tee -a "$LOG"
      echo "Do not start another round within the hour. See $LOCAL/page_checks.md" | tee -a "$LOG"
      exit 2
      ;;
  esac
done
echo "round $ROUND_ID finished" | tee -a "$LOG"
if [ "$soft_fail" -eq 1 ]; then exit 3; fi
exit 0
