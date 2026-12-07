#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194.
# run_profile2.sh: UNTIMED profile of the medium save() op (profile_save.py) for arm A, then arm B, on cores $CPUS (default 8,9, the heavy lane), one fresh process and one fresh copy of docs_medium per arm.
# Same invocation as run_one2.sh (env2.sh, env -u, taskset + nice + uv run --no-project --offline --python $PYV --with numpy==$NP_), except: the output is written whole (cProfile table included) to $BASE/profile-ARM.out, and the isolate heap is -Xmx2g (PROFILE_XMX) so the job fits its 3 GB claim.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1; CPUS=${CPUS:-8,9}
case $CPUS in 6,7) echo "run_profile2.sh: cores 6,7 are the timed pair: refusing" >&2; exit 4;; esac
ISOLATE_ARGS="-Xmx${PROFILE_XMX:-2g}"
rc=0
for ARM in A B; do
  case $ARM in A) TREE=$TREE_A; RSHA=$RECORDS_A;; B) TREE=$TREE_B; RSHA=$RECORDS_B;; esac
  W=$WORK/profile-$ARM; rm -rf "$W"; mkdir -p "$W"
  taskset -c "$CPUS" cp -r "$DBS/docs_medium" "$W/" || { echo "copy of docs_medium failed for arm $ARM"; rc=1; rm -rf "$W"; continue; }
  env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_DB="$W" NSAVES="${NSAVES:-2000}" NPROF="${NPROF:-500}" EXPECT_RECORDS_SHA="$RSHA" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$H/profile_save.py" "$ARM" > "$BASE/profile-$ARM.out" 2>&1 < /dev/null
  r=$?; [ $r -eq 0 ] || { echo "arm $ARM: profile_save.py exit $r (see $BASE/profile-$ARM.out)"; rc=1; }
  rm -rf "$W"
done
exit $rc
