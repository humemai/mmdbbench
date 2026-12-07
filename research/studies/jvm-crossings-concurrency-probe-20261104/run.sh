#!/usr/bin/env bash
# REMOVE WHEN: the TA-10 verdict (concurrency crossings, BACKLOG-bindings.md) is recorded and the study ../jvm-crossings-concurrency-ab-laptop-20261104 is finished or dropped.
# run.sh: step 0 of BACKLOG TA-10, UNTIMED (MEASURE job: runs alone, cores 8-15 only, never by hand: CORES.md). The mixed window of ../jvm-crossings-concurrency-ab-laptop-20261104/bench.py at 1, 2 and 4 Python threads on arm A (main CI JVM wheel, 413f54ffe1)
# and arm B (PR 214 head bfe397b0c2), under async-profiler (ctimer, 10 ms, per thread, collapsed stacks, the instrument of the D-1 profile ../bindings-profile-20261025). README.md has the question, the units, the PRE-WRITTEN DROP RULE (score.py implements it and prints the VERDICT line) and the queue lines.
# One fresh process per (arm, unit, rep): the JVM starts with the agent, the process builds the graph on the main thread (not counted), runs a warm-up window and a timed window of its ONE unit on fresh Python threads (only those threads are counted), exits (the agent writes the collapsed file at JVM exit).
# Trees: the study's own (../jvm-crossings-concurrency-ab-laptop-20261104/prep.sh unzips TA-3's pinned wheels and proves the tree hashes); bench.py, env.sh, py.sh are the study's (SHA256SUMS checked first).
# Env (defaults): OUT=$H/out-<UTC date>  REPS=3  UNITS="cut_t1 cut_t2 cut_t4 d1_t2 d1_t4"  P_S=22 P_WARM=3 (seconds; P_NV P_NE the graph)  XMX=2g (both arms)  CPUS=8-15 (only 8..15 accepted)  PROC_TIMEOUT=600  SMOKE=1 (UNITS=cut_t2, REPS=1, 3 s windows, graph 2,000 vertices; plumbing only, writes out-smoke, its score prints VERDICT smoke)
# Exit status: 0 only if every process exited 0 and printed CHECK ok crossings and a collapsed file, and score.py printed a VERDICT line (survive, drop or invalid all exit 0 here: the VERDICT line is the result). Exit 1 otherwise (all cells still run). Exit 2: bad arguments or environment.
set -u
H=$(cd "$(dirname "$0")" && pwd); S=$(cd "$H/../jvm-crossings-concurrency-ab-laptop-20261104" && pwd) || exit 2
export CX_WORK0=${CX_WORK0:-$HOME/build-scratch/tmp/jvm-crossings-concurrency-probe}   # before env.sh: it derives the work and database directories from it
. "$S/env.sh" || exit 2
SMOKE=${SMOKE:-0}
if [ "$SMOKE" = 1 ]; then UNITS=${UNITS:-cut_t2}; REPS=${REPS:-1}; P_S=${P_S:-3}; P_WARM=${P_WARM:-1}; P_NV=${P_NV:-2000}; P_NE=${P_NE:-4000}; XMX=${XMX:-1g}
else UNITS=${UNITS:-"cut_t1 cut_t2 cut_t4 d1_t2 d1_t4"}; REPS=${REPS:-3}; P_S=${P_S:-22}; P_WARM=${P_WARM:-3}; P_NV=${P_NV:-$CX_NV}; P_NE=${P_NE:-$CX_NE}; XMX=${XMX:-2g}; fi
export CX_UNITS=$UNITS CX_S=$P_S CX_WARM_S=$P_WARM CX_NV=$P_NV CX_NE=$P_NE   # env.sh set study defaults for these; the probe's own win (the study's timed run keeps env.sh's)
CPUS=${CPUS:-8-15}; PROC_TIMEOUT=${PROC_TIMEOUT:-600}
ASPROF=${ASPROF:-$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/lib/libasyncProfiler.so}; ASPROF_SHA=1aa55af4645fafb7b70fe78b8bcc8d32a1a2fce1a278ce04318224df68694fb2
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || date -u +%Y%m%d)}
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed for this job (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null || { echo "run.sh: uv not found" >&2; exit 2; }
[ "$(sha256sum "$ASPROF" 2> /dev/null | cut -d' ' -f1)" = "$ASPROF_SHA" ] || { echo "run.sh: async-profiler library missing or not the pinned file ($ASPROF)" >&2; exit 2; }
[ -s "$H/score.py" ] || { echo "run.sh: score.py is missing next to run.sh" >&2; exit 2; }
( cd "$S" && sha256sum -c --quiet SHA256SUMS ) || { echo "run.sh: a pinned file of the study changed: stop" >&2; exit 2; }
bash "$S/pin.sh" || { echo "run.sh: pin.sh failed (PR 214 head moved or a pin changed): stop" >&2; exit 2; }
bash "$S/prep.sh" || { echo "run.sh: prep.sh failed: stop" >&2; exit 2; }
mkdir -p "$OUT" "$CX_WORK0" || exit 2
{ echo "probe $(date -u +%FT%TZ) smoke=$SMOKE units=[$UNITS] reps=$REPS window=${CX_S}s warm=${CX_WARM_S}s graph=$CX_NV/$CX_NE xmx=$XMX cpus=$CPUS"; echo "A: $WHEEL_A $SHA_WHEEL_A (main $MAIN_SHA)"; echo "B: $WHEEL_B $SHA_WHEEL_B (PR $PR_NUM head $PR_HEAD)"; echo "tree A $TREE_SHA_A, tree B $TREE_SHA_B, engine jars $JARS_SHA"; echo "async-profiler $ASPROF $ASPROF_SHA"; echo "$(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/ENV.txt"
rc=0
for rep in $(seq 1 "$REPS"); do
  if [ $((rep % 2)) = 1 ]; then arms="A B"; else arms="B A"; fi
  for unit in $UNITS; do
    for arm in $arms; do
      id=prof.$arm.$unit.$rep
      T=$(arm_tree "$arm")
      echo "== $id ($(date -u +%H:%M:%S))"
      rm -f "$OUT/$id.collapsed"
      CX_JVM_ARGS="-Xmx$XMX -agentpath:$ASPROF=start,event=ctimer,interval=10ms,threads,collapsed,file=$OUT/$id.collapsed" CX_UNITS=$unit TREE=$T CPUS=$CPUS \
        timeout "$PROC_TIMEOUT" "$S/py.sh" bench.py > "$OUT/$id.out" 2>&1 < /dev/null; st=$?
      echo "   exit=$st $(grep -a -h '^INFO unit=' "$OUT/$id.out" | head -1 | grep -o 'ops_s=[0-9.]*')"
      if [ "$st" -ne 0 ]; then echo "   FAIL exit $st (see $OUT/$id.out)"; rc=1; fi
      grep -a -q '^CHECK ok crossings' "$OUT/$id.out" || { echo "   FAIL no 'CHECK ok crossings' in $OUT/$id.out"; rc=1; }
      [ -s "$OUT/$id.collapsed" ] || { echo "   FAIL no collapsed file $OUT/$id.collapsed"; rc=1; }
    done
  done
done
uv run --no-project --offline --python "$PYV" python -I "$H/score.py" "$OUT" | tee "$OUT/SUMMARY.txt"
grep -q '^VERDICT ' "$OUT/SUMMARY.txt" || { echo "   FAIL no VERDICT line (score.py)"; rc=1; }
exit $rc
