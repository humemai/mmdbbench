#!/usr/bin/env bash
# REMOVE WHEN: ArcadeData/arcadedb-python issue 238 / PR 241 is closed and the probe numbers are folded into BACKLOG TA-4 / DECISIONS.
# run.sh WHEEL [OVERLAY_ASYNC_EXECUTOR_PY]: the step 0 probe (probe.py) of BACKLOG TA-4 on a JVM wheel, cores 8-15 (taskset; the JVM sees 8 CPUs), nice 0, one fresh process per arm, untimed lock NOT taken (a probe, not a study: the numbers are hypothesis inputs).
# Arm `main` = the wheel as it is (unzipped to $BASE/x/main). Arm `new` = a copy of that tree with ONLY arcadedb/async_executor.py replaced by OVERLAY (default: src/arcadedb/async_executor.py of PR 241's head $PR_HEAD, read with git show from the repo's objects, never from a working tree).
# Prints the INFO / PROBE / STEP0 / CHECK / SUMMARY lines of each arm and writes them to $BASE/probe.out. Exit 0 only when both arms printed `CHECK ok probe complete` and no CHECK FAIL.
# Needs: uv with numpy 2.5.4 and JPype1 1.7.1 in its cache (--offline, as the studies), an unzipped wheel (about 70 MB zipped). Pure file prep (unzip, copy) plus two JVM processes; the caller (the heavy lane, MEASURE 1) decides when it runs.
set -u
WHEEL=${1:?usage: run.sh WHEEL [OVERLAY]}; OVERLAY=${2:-}
BASE=${PROBE_BASE:-$HOME/build-scratch/async-proxy-probe-20261104}; PR_HEAD=${PR_HEAD:-02ae1f689d7f438588ec05ca2736dbda2c3a34a0}; PRREPO=$HOME/repos/humemai/arcadedb-python
H=$(cd "$(dirname "$0")" && pwd); CPUS=${CPUS:-8,9,10,11,12,13,14,15}; PYV=3.12; NP=2.5.4; JP=1.7.1
[ -s "$WHEEL" ] || { echo "run.sh: $WHEEL is missing"; exit 1; }
case "$CPUS" in *6*|*7*) echo "run.sh: cores 6,7 are the timed pair: refusing"; exit 4;; esac
mkdir -p "$BASE/work" && rm -rf "$BASE/x" && mkdir -p "$BASE/x/main" && unzip -q "$WHEEL" -d "$BASE/x/main" && cp -a "$BASE/x/main" "$BASE/x/new" || exit 1
if [ -n "$OVERLAY" ]; then cp "$OVERLAY" "$BASE/x/new/arcadedb/async_executor.py.new"; else git -C "$PRREPO" show "$PR_HEAD:src/arcadedb/async_executor.py" > "$BASE/x/new/arcadedb/async_executor.py.new"; fi
[ -s "$BASE/x/new/arcadedb/async_executor.py.new" ] && mv "$BASE/x/new/arcadedb/async_executor.py.new" "$BASE/x/new/arcadedb/async_executor.py" || { echo "run.sh: no overlay file"; exit 1; }
{ echo "INFO wheel $WHEEL sha256 $(sha256sum "$WHEEL" | cut -d' ' -f1)"; echo "INFO overlay ${OVERLAY:-PR $PR_HEAD} sha256 $(sha256sum "$BASE/x/new/arcadedb/async_executor.py" | cut -d' ' -f1); main file sha256 $(sha256sum "$BASE/x/main/arcadedb/async_executor.py" | cut -d' ' -f1)"
  echo "INFO cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$BASE/probe.out"
rc=0
for arm in main new; do
  T=$BASE/x/$arm; echo "== arm $arm" >> "$BASE/probe.out"
  ( cd "$BASE/work" && env -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u _JAVA_OPTIONS -u JDK_JAVA_OPTIONS PYTHONPATH="$T" EXPECT_TREE="$T" PROBE_WORK="$BASE/work" \
      taskset -c "$CPUS" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$H/probe.py" ) > "$BASE/$arm.log" 2>&1
  grep -a -E "^(INFO|PROBE|STEP0|CHECK|SUMMARY)|^Traceback|Error" "$BASE/$arm.log" >> "$BASE/probe.out"
  grep -a -q "^CHECK ok probe complete" "$BASE/$arm.log" && ! grep -a -q "^CHECK FAIL" "$BASE/$arm.log" || rc=1
done
cat "$BASE/probe.out"; exit $rc
