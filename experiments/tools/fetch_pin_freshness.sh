#!/usr/bin/env bash
# Put the newest pin-freshness report of the weekly workflow (`Pin Freshness`, humemai/mmdbbench#175) where land_stage.py reads it.
#
# usage: bash tools/fetch_pin_freshness.sh [OUT]        OUT defaults to experiments/results/pin_freshness.json (BENCH_PIN_FRESHNESS_REPORT names another)
#
# It takes the newest finished run on `main` that wrote a report (a run that failed on a `behind` pin still did), downloads its artifact `pin-freshness`
# and prints the run and the date the report was read. It judges nothing: land_stage.py refuses a report older than 7 days or with a `behind` pin.
# Needs `gh` signed in (a read of a public repository) and `uv`. Exit 1 when no run has an artifact (a month old report is gone: 30-day retention).
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
OUT="${1:-${BENCH_PIN_FRESHNESS_REPORT:-$HERE/../results/pin_freshness.json}}"
REPO="${PIN_FRESHNESS_REPO:-humemai/mmdbbench}"
fail() { echo "NO REPORT: $*" >&2; exit 1; }
command -v gh >/dev/null || fail "no gh"
runs=$(gh run list -R "$REPO" --workflow pin-freshness.yml --branch main --status completed --limit 20 --json databaseId,conclusion \
  --jq '.[] | select(.conclusion == "success" or .conclusion == "failure") | .databaseId') || fail "gh run list failed"
[ -n "$runs" ] || fail "no finished run of pin-freshness.yml on main in $REPO: run the workflow, or make the report by hand with pin_freshness.py --json"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for id in $runs; do
  rm -rf "${tmp:?}/dl"
  if gh run download "$id" -R "$REPO" -n pin-freshness -D "$tmp/dl" >/dev/null 2>&1 && [ -s "$tmp/dl/pin_freshness.json" ]; then
    read_on=$(uv run --no-project python -c 'import json,sys; print(json.load(open(sys.argv[1]))["read_on"])' "$tmp/dl/pin_freshness.json") || fail "run $id: the report has no read_on"
    mkdir -p "$(dirname "$OUT")"
    cp "$tmp/dl/pin_freshness.json" "$OUT.new" && mv "$OUT.new" "$OUT"
    echo "pin-freshness report of run $id, read on $read_on, written to $OUT"
    exit 0
  fi
done
fail "none of the last runs of pin-freshness.yml has an artifact (kept 30 days)"
