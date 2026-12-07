#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study is finished. run_one.sh ARM (A = Temurin wheel, B = Semeru wheel + shared class cache): five fresh processes one after the other (cold, oltp, sql, graph, vec);
# stdout = their COMPLETE stdout+stderr (nothing filtered: JVM and installer messages stay), each section headed `### <workload>`. Env: CPUS (default 6,7), GATE (1: night_gate before every process; 0 = none, dry runs),
# RAW (dir: one log per process), EMPTY_FILE (counter of consecutive processes without a RESULT line, kept across runs). Exit codes: 3 night_gate gave up (deadline + 30 min), 1 three processes in a row without a
# RESULT line, 4 a RESULT row carries another java.vm.name than the arm intends (A OpenJDK_64-Bit_Server_VM, B Eclipse_OpenJ9_VM) or B ran without the shared class cache.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; GATE=${GATE:-1}; export CPUS=${CPUS:-6,7}
EF=${EMPTY_FILE:-$BASE/.empty}; mkdir -p "$BASE"
case $ARM in A) WANT=OpenJDK_64-Bit_Server_VM; JARGS="";; B) WANT=Eclipse_OpenJ9_VM; JARGS="$SCC_RUN_ARGS";; *) echo "unknown arm $ARM" >&2; exit 2;; esac
for WL in $WORKLOADS; do
  [ "$GATE" = 1 ] && { night_gate || exit 3; }
  echo "### $WL"
  prog=probe.py; args=$WL; [ "$WL" = vec ] && { prog=vec.py; args=; }
  log=$(mktemp "$BASE/work/run-XXXXXX.log"); ARCADEDB_JVM_ARGS="$JARGS" "$H/py.sh" "$ARM" $prog $args > "$log" 2>&1; rc=$?
  cat "$log"; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; cp "$log" "$RAW/$ARM.$WL.log"; }
  n=$(grep -a -c '^RESULT ' "$log"); e=$(cat "$EF" 2>/dev/null || echo 0)
  if [ "$n" -eq 0 ]; then e=$((e + 1)); echo "$e" > "$EF"; echo "NORESULT $ARM $WL rc=$rc (consecutive $e)" >&2; rm -f "$log"; [ "$e" -ge 3 ] && exit 1; continue; fi
  echo 0 > "$EF"
  bad=$(grep -a '^RESULT ' "$log" | grep -a -v -c " vm=$WANT")
  if [ "$bad" -ne 0 ]; then echo "WRONG VM: arm $ARM wants $WANT: $(grep -a '^RESULT ' "$log" | grep -a -v " vm=$WANT" | head -1)" >&2; rm -f "$log"; exit 4; fi
  if [ "$ARM" = B ] && ! grep -a -q "Xshareclasses:cacheDir=$SCC_DIR,name=arcadedb,readonly" "$log"; then echo "B ran without the shared class cache option (no jvm_args INFO with it)" >&2; rm -f "$log"; exit 4; fi
  rm -f "$log"
done
