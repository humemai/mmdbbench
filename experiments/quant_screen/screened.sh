#!/usr/bin/env bash
# screened.sh LATEST (humemai/mmdbbench#780): prints `run` or `skip` for the nightly schedule. The full screen runs once per ArcadeDB release, so it skips when LATEST
# (the newest release on PyPI) is the version of the last full screen on main. That version is `wheel.txt` in the newest unexpired `quant-screen-report` artifact of a run on
# main (kept 90 days, uploaded by every full run, red or green; skipped nights upload none, so they never push it out of sight). No artifact (expired, or none written yet) or an
# unreadable file prints `run`: one full screen writes the record again.
# QS_SCREENED_DIR=<dir holding wheel.txt> skips the download (tests).
set -uo pipefail
latest="${1:?usage: screened.sh LATEST}"
dir="${QS_SCREENED_DIR:-}"
if [ -z "$dir" ]; then
  dir=$(mktemp -d)
  id=$(gh api "repos/${GH_REPO:?}/actions/artifacts?name=quant-screen-report&per_page=100" --jq '[.artifacts[] | select(.expired == false and .workflow_run.head_branch == "main")][0].id // empty' 2>/dev/null)
  if [ -n "$id" ]; then
    gh api "repos/${GH_REPO}/actions/artifacts/$id/zip" > "$dir/a.zip" 2>/dev/null && unzip -qo "$dir/a.zip" wheel.txt -d "$dir" 2>/dev/null
  fi
fi
prev=$(head -c 64 "$dir/wheel.txt" 2>/dev/null | tr -d '[:space:]')
if [ -n "$prev" ] && [ "$prev" = "$latest" ]; then echo skip; else echo run; fi
