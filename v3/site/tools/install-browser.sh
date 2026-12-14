#!/usr/bin/env bash
# Installs the test browser with the system packages and fonts it needs. The check (v3.yml), the
# deploy (v3-deploy.yml) and the monthly refresh (v3-refresh.yml) all run this one file from
# v3/site: `bash tools/install-browser.sh`.
#
# Two things it does that the plain command did not:
#
# 1. On a GitHub runner it first sets aside the package sources that point at Microsoft's package
#    server. `playwright install --with-deps` starts with `apt-get update`, which stops with an
#    error when any listed server refuses, and packages.microsoft.com answered 403 on some runs
#    (2026-12-13 and 14), failing the whole step. Nothing the browser needs comes from that
#    server: every package it installs is Ubuntu's own. A source file is removed only when every
#    address in it is that server's, and only on a runner of GitHub's own (GITHUB_ACTIONS=true
#    and RUNNER_ENVIRONMENT=github-hosted), which is thrown away after the job. Anywhere else,
#    a self-hosted runner included (a machine that is kept), no source is touched.
# 2. It tries the install up to three times, with a pause, before it gives up: Ubuntu's own
#    mirrors also fail now and then, and nobody watches the monthly refresh.
#
# It runs in the site folder (the one above this file) whatever folder it is called from, and
# only the Playwright that `npm ci` put there: `npx --no` never fetches one. Without it npx, on a
# runner, fetches and runs the newest Playwright when the project has none, which is not the
# version the tests are pinned to.
#
# For the tests (v3/pipeline/tests/test_install_browser.py): OCH_APT_SOURCES_DIR names another
# folder to look in (a full path), and OCH_INSTALL_WAIT the pause in seconds before the second
# try (0 to 300; the third waits twice that).
set -euo pipefail

skip_host='packages.microsoft.com'
# An address on that server, and on no other (not packages.microsoft.com.example.org).
their_address="^https?://${skip_host//./\\.}(:[0-9]+)?(/|\$)"
sources_dir="${OCH_APT_SOURCES_DIR:-/etc/apt/sources.list.d}"
wait_s="${OCH_INSTALL_WAIT:-20}"
tries=3

# A whole number from 0 to 300, written plainly. Bash reads a leading zero as base 8 ("08" is an
# error, "010" is 8) and wraps a number past 64 bits, so neither gets as far as the sum below.
case "$wait_s" in
  '' | *[!0-9]* | 0?* | ????*) wait_s_ok=no ;;
  *) if [ "$wait_s" -le 300 ]; then wait_s_ok=yes; else wait_s_ok=no; fi ;;
esac
if [ "$wait_s_ok" != yes ]; then
  echo "install-browser: OCH_INSTALL_WAIT must be a whole number of seconds from 0 to 300, got '$wait_s'" >&2
  exit 2
fi

# A full path only: a name that starts with "-" would be read by find as one of its options.
case "$sources_dir" in
  /*) ;;
  *)
    echo "install-browser: OCH_APT_SOURCES_DIR must be a full path, got '$sources_dir'" >&2
    exit 2
    ;;
esac

# The site folder, wherever the script was called from, and its own Playwright or nothing.
site_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$site_dir"
if [ ! -e node_modules/.bin/playwright ]; then
  echo "install-browser: no Playwright in $site_dir/node_modules; run npm ci there first" >&2
  exit 2
fi

# Run a command as root: directly when already root, otherwise with sudo that never asks.
as_root() {
  if [ "$(id -u)" = "0" ]; then "$@"; else sudo -n "$@"; fi
}

set_aside_sources() {
  [ -d "$sources_dir" ] || return 0
  local f addresses theirs others
  # Only the files apt itself reads (*.list, *.sources), in this folder, not below it.
  while IFS= read -r -d '' f; do
    [ -f "$f" ] && [ ! -L "$f" ] || continue
    # Every address in the file, whatever line or field it is on; "#" lines are comments. An
    # address is a scheme and then "/", or "[" as a disc source has it (cdrom:[label]/).
    addresses=$(grep -v '^[[:space:]]*#' "$f" | grep -oiE '[a-z][a-z0-9+.-]*:[/[][^][:space:]]*' || true)
    theirs=$(printf '%s\n' "$addresses" | grep -iE "$their_address" || true)
    others=$(printf '%s\n' "$addresses" | grep -viE "$their_address" || true)
    [ -n "$theirs" ] || continue
    if [ -n "$others" ]; then
      echo "install-browser: left $f alone, it also lists other servers" >&2
      continue
    fi
    if as_root rm -f -- "$f"; then
      echo "install-browser: set aside $f ($skip_host)"
    else
      echo "install-browser: could not remove $f, going on" >&2
    fi
  done < <(find "$sources_dir" -maxdepth 1 \( -name '*.list' -o -name '*.sources' \) -print0 | sort -z)
}

if [ "${GITHUB_ACTIONS:-}" = "true" ]; then
  if [ "${RUNNER_ENVIRONMENT:-}" = "github-hosted" ]; then
    set_aside_sources
  else
    echo "install-browser: not a runner of GitHub's own, no package source touched" >&2
  fi
fi

n=1
while :; do
  if npx --no -- playwright install --with-deps chromium; then
    exit 0
  fi
  if [ "$n" -ge "$tries" ]; then
    echo "install-browser: the install failed $tries times" >&2
    exit 1
  fi
  pause=$((wait_s * n))
  echo "install-browser: try $n of $tries failed, trying again in $pause s" >&2
  sleep "$pause"
  n=$((n + 1))
done
