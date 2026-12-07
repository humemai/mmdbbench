#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-default-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   cd ../.. && NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/jvm-aot-default-ab-laptop-20261025/dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, its own base dir (wheel copy, tree, cache, cold DB: ~/build-scratch/jvm-aot-default-ab-dry), rounds 0..1 (NROUNDS=1 MAXR=1), COLD_N=2, small shapes; output in dry/.
# Round 0 and 1 each run all three arms once (A, B with the cache made by mkcache, Z). First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${DRY_CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/jvm-aot-default-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/dry-repin-20261103} JAD_BASE=${JAD_BASE:-$HOME/build-scratch/jvm-aot-default-ab-dry-413f54ffe1}
export COLD_N=${COLD_N:-2} DOCS_N=${DOCS_N:-30000} LK=${LK:-4000} CY=${CY:-300} CYW=${CYW:-50} NV=${NV:-3000} NE=${NE:-9000} CNV=${CNV:-1000} CNE=${CNE:-3000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
bash "$H/prep.sh" || exit 1; . "$H/env.sh"   # 2026-10-29 re-pin: prove the import below (tools/wheel_proof.py), same uv command and PYTHONPATH as run_one.sh
env -u PYTHONPATH -u ARCADEDB_AOT -u ARCADEDB_AOT_CACHE -u ARCADEDB_JVM_ARGS PYTHONPATH="$TREE" taskset -c "$CPUS" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$H/../../tools/wheel_proof.py" "$WHEEL_FILE" 2>&1 < /dev/null | grep -a -E '^(PROOF|Traceback|[A-Za-z.]*(Error|Exception))' || exit 1
exec bash "$H/run_ab.sh"
