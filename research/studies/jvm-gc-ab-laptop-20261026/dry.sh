#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gc-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh      (the JVM sees the scope's memory limit: its default heap is 50% of that; no claim)
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, GC sidecars in round 0 only, small shapes, a SMALL throwaway template database (built first, not pinned), output in dry/.
# First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${DRY_CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/jvm-gc-dry.lock DOCS_N=${DOCS_N:-200000} GRAPH_NV=${GRAPH_NV:-40000} GRAPH_NE=${GRAPH_NE:-100000} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} SIDE=${SIDE:-1} OUT=${DRY_OUT:-$H/dry}
export TPL=$HOME/build-scratch/jvm-gc-ab-e353330c5c/template-dry WANT_DB= READ_NPT=${READ_NPT:-4000} READ_NHOP=${READ_NHOP:-500} READ_NGRP=${READ_NGRP:-6} READ_NVEC=${READ_NVEC:-500}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
bash "$H/prep.sh" wheel || exit 1; . "$H/env.sh"   # 2026-10-29 re-pin: prove the import below (tools/wheel_proof.py), same uv command and PYTHONPATH as run_one.sh
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONPATH="$TREE" taskset -c "$CPUS" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$H/../../tools/wheel_proof.py" "$WHEEL_FILE" 2>&1 < /dev/null | grep -a -E '^(PROOF|Traceback|[A-Za-z.]*(Error|Exception))' || exit 1
if [ ! -s "$TPL/manifest.json" ]; then TPL_ND=100000 TPL_NVEC=10000 TPL_NV=20000 TPL_NE=50000 bash "$H/build_template.sh" || exit 1; fi
exec bash "$H/run_ab.sh"
