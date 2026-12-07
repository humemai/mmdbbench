#!/usr/bin/env bash
# REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted and moved into tools/, or dropped.
# run_selftest_queued.sh: the full self-test as a MEASURE 1 queue line (cores 14,15). The live watcher (resource-watch, polls every 5 s) is stopped just
# before the test and started again on EVERY exit (success, failure, SIGTERM), so it never overlaps the measurement and is never left stopped.
# Usage in MEASURE-QUEUE.txt: bash <this file> OUTBASE   (OUTBASE = the selftest's base dir, e.g. ~/build-scratch/resource-profile-selftest-run2)
set -u
H=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?usage: run_selftest_queued.sh OUTBASE}
restart() { systemctl --user start resource-watch; echo "run_selftest_queued: resource-watch started again (rc=$?, active=$(systemctl --user is-active resource-watch))"; }
trap restart EXIT
trap 'exit 143' INT TERM
systemctl --user stop resource-watch || { echo "run_selftest_queued: could not stop resource-watch, not measuring" >&2; exit 70; }
echo "run_selftest_queued: resource-watch stopped ($(systemctl --user is-active resource-watch)) at $(date -Is)"
cd /tmp && SELFTEST_BASE="$OUT" uv run --no-project python -I "$H/selftest.py"   # cd /tmp: uv reads the working directory's config
