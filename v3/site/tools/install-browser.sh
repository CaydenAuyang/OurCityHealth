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
#    address in it is that server's, and only on a runner (GITHUB_ACTIONS=true), which is thrown
#    away after the job. Anywhere else no source is touched.
# 2. It tries the install up to three times, with a pause, before it gives up: Ubuntu's own
#    mirrors also fail now and then, and nobody watches the monthly refresh.
#
# For the tests (v3/pipeline/tests/test_install_browser.py): OCH_APT_SOURCES_DIR names another
# folder to look in, and OCH_INSTALL_WAIT the pause in seconds before the second try (the third
# waits twice that).
set -euo pipefail

skip_host='packages.microsoft.com'
# An address on that server, and on no other (not packages.microsoft.com.example.org).
their_address="^https?://${skip_host//./\\.}(:[0-9]+)?(/|\$)"
sources_dir="${OCH_APT_SOURCES_DIR:-/etc/apt/sources.list.d}"
wait_s="${OCH_INSTALL_WAIT:-20}"
tries=3

case "$wait_s" in
  '' | *[!0-9]*)
    echo "install-browser: OCH_INSTALL_WAIT must be a whole number of seconds, got '$wait_s'" >&2
    exit 2
    ;;
esac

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
    # Every address in the file, whatever line or field it is on; "#" lines are comments.
    addresses=$(grep -v '^[[:space:]]*#' "$f" | grep -oiE '[a-z][a-z0-9+.-]*:/[^][:space:]]+' || true)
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
  set_aside_sources
fi

n=1
while :; do
  if npx playwright install --with-deps chromium; then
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
