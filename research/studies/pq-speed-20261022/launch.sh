#!/usr/bin/env bash
# SUPERSEDED 2026-10-22 (see run_all.sh): the mini launch is now ../../mini-ab-prep/lanes/sync_to_mini.sh + the lane queue; the databases are built on the laptop (mini-ab-prep/lanes/pq_laptop_prep.sh).
# launch.sh [--check]: laptop. Copies this folder and the synced wheel to mini and starts run_all.sh detached there. --check prints what it would do and touches nothing.
# Env: WAIT_FOR_FILE (default: the A/A lanes calibration marker), ROUNDS, N (1000000).
set -eu
D=$(cd "$(dirname "$0")" && pwd); WH=$(ls $BUILD_SCRATCH/sync-7f65a6e642/arcadedb_embedded-*.whl | head -1)
WAIT=${WAIT_FOR_FILE:-~/ab-2610/out/mini-lanes-aa-20261022/DONE}
echo "rsync $D/ -> mini:ab-2610/repros/pq-speed-20261022/ ; rsync $WH -> mini:ab-2610/wheels/pq-sync/ ; conf/wheel-pq-sync ; start run_all.sh (waits for $WAIT)"
[ "${1:-}" = "--check" ] && exit 0
ssh mini 'mkdir -p ab-2610/repros/pq-speed-20261022 ab-2610/wheels/pq-sync'
rsync -a --exclude results --exclude smoke.log "$D/" mini:ab-2610/repros/pq-speed-20261022/; rsync -a "$WH" mini:ab-2610/wheels/pq-sync/
ssh mini "echo ~/ab-2610/wheels/pq-sync/$(basename "$WH") > ab-2610/conf/wheel-pq-sync; cd ab-2610/repros/pq-speed-20261022 && WAIT_FOR_FILE=$WAIT ROUNDS=${ROUNDS:-12} setsid nohup bash run_all.sh > /dev/null 2>&1 < /dev/null & sleep 2; echo started"
