#!/usr/bin/env bash
# run_one.sh UNIT ARM (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). The LANE variant for the lane kit's runner (lanes.py run): called only by lanes.py, which sets CPUS (the lane's two P threads), LANE, LANE_MEM_MB,
# LANE_WORK, TMPDIR and CS_FROM_RUN_AB. It picks the candidate of the lane (lane_cand.json), points the registered study at that candidate's trees (GLUE_BASE=base-c<PR>) and the lane's work folder, and runs the REGISTERED run_one.sh
# unchanged (one fresh process of post4_ab.py on the lane's threads; heap, JVM arguments and the unzip shim come from mini_env.sh as for the solo runs).
set -u
H=$(cd "$(dirname "$0")" && pwd)
UNIT=${1:?unit}; ARM=${2:?arm}; : "${CPUS:?CPUS (set by lanes.py)}" "${LANE:?LANE}" "${LANE_WORK:?LANE_WORK}"
[ -n "${CS_FROM_RUN_AB:-}" ] || { echo "run_one.sh: only through lanes.py (lane cpus, memory scope, guards): refusing" >&2; exit 4; }
REG=$HOME/studies/post4-glue-ab-20261115/repros/post4-glue-ab-laptop-20261114
. "$REG/mini/mini_env.sh" || exit 1
CAND=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$H/lane_cand.json" "$LANE") || exit 2
export GLUE_CAND=$CAND GLUE_BASE=$MINI_ROOT/base-c$CAND GLUE_WORK=$LANE_WORK
[ -d "$GLUE_BASE/x" ] || { echo "run_one.sh: no trees under $GLUE_BASE (prep.sh for candidate $CAND first)" >&2; exit 4; }
exec bash "$REG/run_one.sh" "$UNIT" "$ARM"
