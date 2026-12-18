#!/usr/bin/env bash
# screened.sh LATEST (humemai/mmdbbench#780): prints `run` or `skip` for the nightly schedule. The full screen runs once per ArcadeDB release, so it skips when LATEST
# (the newest release on PyPI) is the version of the last full screen on main. That version is `wheel.txt` in the `quant-screen-report` artifact (kept 90 days, uploaded by
# every full run, red or green). No run, no artifact (expired, or a run older than this file) or an unreadable file prints `run`: one full screen writes the record again.
# QS_SCREENED_DIR=<dir holding wheel.txt> skips the download (tests).
set -uo pipefail
latest="${1:?usage: screened.sh LATEST}"
dir="${QS_SCREENED_DIR:-}"
if [ -z "$dir" ]; then
  dir=$(mktemp -d)
  # newest first; a run without the artifact (cancelled, or plan failed) is passed over, at most 10 are tried
  for id in $(gh run list --workflow quant-screen.yml --branch main --status completed --limit 30 --json databaseId,event --jq '.[] | select(.event != "pull_request") | .databaseId' 2>/dev/null | head -n 10); do
    gh run download "$id" -n quant-screen-report -D "$dir" >/dev/null 2>&1 && [ -s "$dir/wheel.txt" ] && break
  done
fi
prev=$(head -c 64 "$dir/wheel.txt" 2>/dev/null | tr -d '[:space:]')
if [ -n "$prev" ] && [ "$prev" = "$latest" ]; then echo skip; else echo run; fi
