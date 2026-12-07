#!/usr/bin/env bash
# REMOVE WHEN: the bindings-profile-20261025 study is finished (REPORT.md folded into BACKLOG-bindings.md).
# run_profile.sh: UNTIMED profile of the Python bindings, JVM wheel and native wheel, seven representative workloads (README.md in this folder has the hot-spot rule, written before any run).
# LAUNCH (a heavy laptop job: always through quiet_build, cores 8-15, never the timed pair 6,7; the job declares its memory):
#   cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench && \
#   HEAVY_CPUS=8-15 NEED_GB=8 tools/quiet_build.sh repros/bindings-profile-20261025/run_profile.sh      # SIZE=full is the default
# SMOKE (tiny, < 2 min):  HEAVY_CPUS=8-15 NEED_GB=3 SMOKE=1 tools/quiet_build.sh repros/bindings-profile-20261025/run_profile.sh
# Env: SIZE (tiny|small|full, default full; SMOKE=1 forces tiny), HEAP (default 4g, both wheels, written as an explicit flag so the result does not depend on the cgroup),
#      KINDS ("jvm native"), WLS (workload list, ingest_* first), PASSES_JVM ("main cprof"), PASSES_NATIVE ("main cprof nsample"), SAMPLE_MS (native sampler, default 10),
#      JVM_WHEEL / NATIVE_WHEEL (cp312 / py3-none wheels; the defaults are the 26.10.2 release and the native dev1 image: the SAME engine, but the JVM default predates #490/#494/#496, so a run on a current-main JVM wheel is JVM_WHEEL=...), OUT (result dir), WORK (database root), PROC_TIMEOUT (s per process).
# Passes: main = counters + GC log (+ async-profiler CPU samples on the JVM wheel); cprof = the Python side under cProfile (separate process: cProfile perturbs wall);
#         nsample = the native glue's own Java sampler (ARCADEDB_NATIVE_SAMPLE; safepoint-biased, perturbs wall: shares only); perf = only if perf_event_paranoid <= 1.
# Exit status: nonzero when any process produced no RESULT_JSON (empty runs fail loudly; two failures in a row stop the run).
set -u
H=$(cd "$(dirname "$0")" && pwd)
SMOKE=${SMOKE:-0}
if [ "$SMOKE" = 1 ]; then SIZE=tiny; else SIZE=${SIZE:-full}; fi
HEAP=${HEAP:-4g}
KINDS=${KINDS:-"jvm native"}
WLS=${WLS:-"ingest_docs ingest_graph ingest_vectors lookups cypher_2hop vector_search mixed coldstart"}
if [ "$SMOKE" = 1 ]; then PASSES_JVM=${PASSES_JVM:-main}; PASSES_NATIVE=${PASSES_NATIVE:-main}; else PASSES_JVM=${PASSES_JVM:-"main cprof"}; PASSES_NATIVE=${PASSES_NATIVE:-"main cprof nsample"}; fi
SAMPLE_MS=${SAMPLE_MS:-10}
JVM_WHEEL=${JVM_WHEEL:-$HOME/build-scratch/wheel-26.10.2-keep/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl}
NATIVE_WHEEL=${NATIVE_WHEEL:-$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl}
ASPROF=${ASPROF:-$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/lib/libasyncProfiler.so}
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || echo "$SIZE")}
WORK=${WORK:-$HOME/build-scratch/bindings-profile/$SIZE}
PROC_TIMEOUT=${PROC_TIMEOUT:-$([ "$SMOKE" = 1 ] && echo 60 || echo 3600)}
SMOKE_BUDGET_S=${SMOKE_BUDGET_S:-100}
NP=${NP:-2.5.4}
UVOFF=${UVOFF---offline}   # uv runs offline against the laptop cache; UVOFF="" on a CI runner (a smoke there needs network for numpy / jpype1)
mkdir -p "$OUT" "$WORK"
T0=$(date +%s); fails=0; consec=0; ran=0

echo "run_profile: size=$SIZE heap=$HEAP kinds=[$KINDS] workloads=[$WLS] out=$OUT work=$WORK cpus=$(taskset -pc $$ | sed 's/.*: //')"
PAR=$(cat /proc/sys/kernel/perf_event_paranoid 2> /dev/null || echo 9)
if command -v perf > /dev/null && [ "$PAR" -le 1 ]; then HAVE_PERF=1; else HAVE_PERF=0; fi
[ -f "$ASPROF" ] && HAVE_ASPROF=1 || HAVE_ASPROF=0
echo "run_profile: perf=$HAVE_PERF (perf_event_paranoid=$PAR; do not change the sysctl), async-profiler=$HAVE_ASPROF ($ASPROF)"
echo "run_profile: jvm wheel $JVM_WHEEL"; echo "run_profile: native wheel $NATIVE_WHEEL"
for f in "$JVM_WHEEL" "$NATIVE_WHEEL"; do [ -f "$f" ] || { echo "run_profile: missing wheel $f" >&2; exit 2; }; done
sha256sum "$JVM_WHEEL" "$NATIVE_WHEEL" > "$OUT/WHEELS.sha256";

run_one() {  # run_one KIND WL PASS
  local kind=$1 wl=$2 pass=$3 id=$1.$2.$3 wheel envs=() pre=()
  if [ "$kind" = jvm ]; then
    wheel=$JVM_WHEEL
    local jargs="-Xmx$HEAP -Xlog:gc:file=$OUT/$id.gc.log"
    # async-profiler on the main pass only: CPU samples (ctimer needs no perf_events), per thread, collapsed stacks; written when the JVM exits
    [ "$pass" = main ] && [ "$HAVE_ASPROF" = 1 ] && jargs="$jargs -agentpath:$ASPROF=start,event=ctimer,interval=10ms,threads,collapsed,file=$OUT/$id.collapsed"
    envs+=(ARCADEDB_JVM_ARGS="$jargs")
  else
    wheel=$NATIVE_WHEEL
    envs+=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP -XX:+PrintGC -XX:+VerboseGC")
    [ "$pass" = nsample ] && envs+=(ARCADEDB_NATIVE_SAMPLE="$SAMPLE_MS")
    [ "$pass" = perf ] && pre=(perf record -F 99 -g -o "$OUT/$id.perf.data" --)
  fi
  [ "$pass" = cprof ] && envs+=(PROF_CPROFILE=1)
  envs+=(PROF_WORK="$WORK/$kind" PROF_OUT="$OUT" PROF_ID="$id" PROF_SIZE="$SIZE")
  local t=$(date +%s.%N)
  env "${envs[@]}" "${pre[@]}" timeout "$PROC_TIMEOUT" uv run $UVOFF --no-project --python 3.12 --with "numpy==$NP" --with "$wheel" python "$H/profile_workloads.py" "$kind" "$wl" > "$OUT/$id.out" 2>&1
  local rc=$?; local el; el=$(awk -v a="$t" -v b="$(date +%s.%N)" 'BEGIN{printf "%.1f", b-a}')
  ran=$((ran + 1))
  if [ -f "$OUT/$id.json" ] && grep -q '^RESULT_JSON' "$OUT/$id.out" && [ "$rc" = 0 ]; then
    echo "  ok   $id (${el}s)"; consec=0
  else
    echo "  FAIL $id rc=$rc (${el}s); tail of $OUT/$id.out:"; tail -5 "$OUT/$id.out" | cut -c1-240 | sed 's/^/       /'
    fails=$((fails + 1)); consec=$((consec + 1))
  fi
}

over_budget() { [ "$SMOKE" = 1 ] && [ $(($(date +%s) - T0)) -ge "$SMOKE_BUDGET_S" ]; }
for kind in $KINDS; do
  passes=$PASSES_JVM; [ "$kind" = native ] && passes=$PASSES_NATIVE
  [ "$kind" = native ] && [ "$HAVE_PERF" = 1 ] && passes="$passes perf"
  for pass in $passes; do
    # main runs every workload (the ingest ones build the databases); the other passes rebuild them (same seeds) and re-run: in smoke mode they run the lookups workload only
    for wl in $WLS; do
      over_budget && { echo "run_profile: smoke budget ${SMOKE_BUDGET_S}s reached, stopping"; break 3; }
      [ "$consec" -ge 2 ] && { echo "run_profile: two failures in a row, stopping" >&2; break 3; }
      run_one "$kind" "$wl" "$pass"
    done
  done
done
if [ "$SMOKE" = 1 ] && ! over_budget; then   # smoke extras: one cprof and one nsample process so that every instrument is exercised
  for spec in "jvm lookups cprof" "native lookups cprof" "native lookups nsample"; do
    over_budget && break; set -- $spec; case " $KINDS " in *" $1 "*) run_one "$1" "$2" "$3";; esac
  done
fi
[ -f "$H/summarize.py" ] && python3 "$H/summarize.py" "$OUT" > "$OUT/REPORT.md" 2> "$OUT/summarize.err" && echo "run_profile: report $OUT/REPORT.md"
echo "run_profile: done, ran=$ran failed=$fails, elapsed $(($(date +%s) - T0)) s"
[ "$fails" = 0 ] && [ "$ran" -gt 0 ]
