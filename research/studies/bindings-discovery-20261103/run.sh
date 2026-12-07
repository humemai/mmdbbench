#!/usr/bin/env bash
# REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice (dev pair and release wheels) and its findings are rows in the backlog.
# run.sh NATIVE_WHEEL JVM_WHEEL: D-2 (crossing census, both wheels) then D-3 (path profiles, both wheels), UNTIMED. README.md has the question, the method, the limits and the MEASURE-QUEUE line.
# Start it only through MEASURE-QUEUE.txt (quiet_build.sh, cores 8-15), never by hand on the laptop (CORES.md). Every process is `taskset -c $CPUS nice uv run --no-project --with <wheel> ...`.
# Env (defaults): OUT=$H/out-<UTC date>  WORK=$HOME/build-scratch/bindings-discovery  CPUS=8-15 (only cores 8..15 are accepted: 0-3 are the user's, 6-7 the timed pair)  HEAP=2g (both wheels, explicit)
#   PYV=3.12  NP=2.5.4  EXTRAS="pyarrow polars pandas" (extra --with packages for the Arrow/polars/pandas scenarios; EXTRAS="" skips them: the census then lists them SKIPPED)
#   UVOFF=--offline (uv against the laptop cache; UVOFF="" when a package is not cached)  PATHS (D-3 path list)  ASPROF=<libasyncProfiler.so>  REQUIRE_ASPROF=0 (1: a missing agent fails the run)
#   PROC_TIMEOUT=900 (s per process)  SMOKE=1 (tiny: CENSUS_WARM=2, PP_N=200, PP_NVEC=500, three paths; plumbing only, nothing of it is evidence)  SKIP_D2=1 / SKIP_D3=1
# Exit status: 0 only if every process produced its outputs (non-empty TSV/JSON/collapsed/sampler files, `CHECK ok pp`) and no census scenario ended in ERROR; the run goes on after a failure
# (one failed path must not hide the others) and exits 1 at the end; it stops after two failures in a row inside D-3. Exit 2 = bad arguments or environment.
set -u
H=$(cd "$(dirname "$0")" && pwd)
[ $# -eq 2 ] || { echo "usage: run.sh NATIVE_WHEEL JVM_WHEEL" >&2; exit 2; }
NATIVE_WHEEL=$(realpath "$1") || exit 2
JVM_WHEEL=$(realpath "$2") || exit 2
for f in "$NATIVE_WHEEL" "$JVM_WHEEL"; do [ -s "$f" ] || { echo "run.sh: missing wheel $f" >&2; exit 2; }; done
case $(basename "$NATIVE_WHEEL") in arcadedb-*-py3-none-*.whl) ;; *) echo "run.sh: $NATIVE_WHEEL is not an arcadedb-<v>-py3-none-<platform>.whl (the native distribution)" >&2; exit 2;; esac
case $(basename "$JVM_WHEEL") in arcadedb_jvm-*.whl) ;; *) echo "run.sh: $JVM_WHEEL is not an arcadedb_jvm-<v>-*.whl (the JVM distribution)" >&2; exit 2;; esac
SMOKE=${SMOKE:-0}
HEAP=${HEAP:-2g}; PYV=${PYV:-3.12}; NP=${NP:-2.5.4}; EXTRAS=${EXTRAS-pyarrow polars pandas}; UVOFF=${UVOFF---offline}
CPUS=${CPUS:-8-15}; PROC_TIMEOUT=${PROC_TIMEOUT:-900}; REQUIRE_ASPROF=${REQUIRE_ASPROF:-0}
ASPROF=${ASPROF:-$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/lib/libasyncProfiler.so}
ALLPATHS="lookup_by_rid lookup_by_key find_nearest find_nearest_hits_get find_nearest_by_key save modify_set delete new_vertex new_edge out_edges in_edges edge_ends txn_empty txn_begin_commit txn_insert run_in_txn"
if [ "$SMOKE" = 1 ]; then PATHS=${PATHS:-"lookup_by_rid find_nearest save"}; export CENSUS_WARM=2 PP_N=200 PP_NVEC=500; else PATHS=${PATHS:-$ALLPATHS}; fi
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || date -u +%Y%m%d)}
WORK=${WORK:-$HOME/build-scratch/bindings-discovery}
# cores: only 8..15, as a list or a range (CORES.md: MEASURE jobs run on the heavy lane's cores, never 0-3, never the timed pair 6,7)
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed for this job (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null || { echo "run.sh: uv not found" >&2; exit 2; }
command -v taskset > /dev/null || { echo "run.sh: taskset not found" >&2; exit 2; }
taskset -c "$CPUS" true || { echo "run.sh: taskset -c $CPUS failed" >&2; exit 2; }
HAVE_ASPROF=0; [ -f "$ASPROF" ] && HAVE_ASPROF=1
if [ "$HAVE_ASPROF" = 0 ] && [ "$REQUIRE_ASPROF" = 1 ]; then echo "run.sh: REQUIRE_ASPROF=1 and no agent at $ASPROF" >&2; exit 2; fi
mkdir -p "$OUT/d2" "$OUT/d3" "$WORK" || exit 2
sha256sum "$NATIVE_WHEEL" "$JVM_WHEEL" > "$OUT/WHEELS.sha256"
{ echo "native wheel $NATIVE_WHEEL"; echo "jvm wheel $JVM_WHEEL"; echo "cpus $CPUS heap $HEAP python $PYV numpy $NP extras [$EXTRAS] uvoff [$UVOFF] smoke $SMOKE asprof $HAVE_ASPROF"; echo "paths $PATHS"; date -Is; } | tee "$OUT/RUN-INFO.txt"

WITH=(--with "numpy==$NP"); for x in $EXTRAS; do WITH+=(--with "$x"); done
UVA=(); [ -n "$UVOFF" ] && UVA+=("$UVOFF")
rc=0; T0=$(date +%s)

# pyrun KIND LOG SCRIPT ARGS...: one fresh process on the wheel of KIND, pinned, with the arm's heap flag; extra env comes from the caller's `env`.
pyrun() {
  local kind=$1 log=$2 wheel; shift 2
  if [ "$kind" = native ]; then wheel=$NATIVE_WHEEL; else wheel=$JVM_WHEEL; fi
  local envs=(-u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_SAMPLE)
  local extra=()
  if [ "$kind" = native ]; then extra+=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP"); else extra+=(ARCADEDB_JVM_ARGS="${JVM_ARGS_EXTRA:--Xmx$HEAP}"); fi
  [ -n "${NATIVE_SAMPLE:-}" ] && [ "$kind" = native ] && extra+=(ARCADEDB_NATIVE_SAMPLE="$NATIVE_SAMPLE")
  env "${envs[@]}" "${extra[@]}" PYTHONHASHSEED=0 \
    timeout "$PROC_TIMEOUT" taskset -c "$CPUS" nice -n 0 \
    uv run "${UVA[@]}" --no-project --python "$PYV" --with "$wheel" "${WITH[@]}" python "$@" > "$log" 2>&1 < /dev/null
}

nonempty() { [ -s "$1" ] && [ "$(wc -l < "$1")" -ge "${2:-1}" ]; }

# ------------------------------------------------------------------ D-2
if [ "${SKIP_D2:-0}" != 1 ]; then
  echo "== D-2 crossing census"
  for kind in native jvm; do
    rm -rf "$WORK/census-$kind"
    CENSUS_EXPECT=$kind CENSUS_WORK="$WORK/census-$kind" pyrun "$kind" "$OUT/d2/census-$kind.out" "$H/census.py" "$OUT/d2"
    r=$?
    tail -2 "$OUT/d2/census-$kind.out" | cut -c1-240 | sed 's/^/   /'
    case $r in
      0) ;;
      5) echo "   census $kind: finished, but at least one scenario ended in ERROR (see the status column of census-$kind.tsv)"; rc=1;;
      *) echo "   census $kind: exit $r (2 wrong arm, 3 counter blind, 4 no rows, 124 timeout); see $OUT/d2/census-$kind.out"; rc=1;;
    esac
    nonempty "$OUT/d2/census-$kind.tsv" 20 || { echo "   census $kind: census-$kind.tsv is missing or has fewer than 20 lines"; rc=1; }
    [ -f "$OUT/d2/coverage-$kind.tsv" ] || { echo "   census $kind: no coverage-$kind.tsv"; rc=1; }
    rm -rf "$WORK/census-$kind"
  done
  uv run "${UVA[@]}" --no-project --python "$PYV" python "$H/census_report.py" "$OUT/d2" > "$OUT/d2/census_report.out" 2>&1 || { echo "   census_report.py failed: $(tail -1 "$OUT/d2/census_report.out")"; rc=1; }
  nonempty "$OUT/d2/CENSUS-RANKING.tsv" 20 || { echo "   CENSUS-RANKING.tsv is missing or too short"; rc=1; }
fi

# ------------------------------------------------------------------ D-3
# d3run KIND PATH PASS: one process; returns 0 when its outputs exist and its CHECK line says ok
d3run() {
  local kind=$1 path=$2 pass=$3 id log ok=1
  id=$kind.$path.$pass; log=$OUT/d3/$id.out
  rm -rf "$WORK/d3-$id"
  if [ "$pass" = sample ] && [ "$kind" = jvm ]; then
    JVM_ARGS_EXTRA="-Xmx$HEAP -agentpath:$ASPROF=start,event=ctimer,interval=10ms,threads,collapsed,file=$OUT/d3/$kind.$path.sample.collapsed" \
      PP_OUT="$OUT/d3" PP_WORK="$WORK/d3-$id" PP_EXPECT=$kind pyrun "$kind" "$log" "$H/profile_paths.py" "$kind" "$path" "$pass" || ok=0
  elif [ "$pass" = sample ]; then
    NATIVE_SAMPLE=10 PP_OUT="$OUT/d3" PP_WORK="$WORK/d3-$id" PP_EXPECT=$kind pyrun "$kind" "$log" "$H/profile_paths.py" "$kind" "$path" "$pass" || ok=0
  else
    PP_OUT="$OUT/d3" PP_WORK="$WORK/d3-$id" PP_EXPECT=$kind pyrun "$kind" "$log" "$H/profile_paths.py" "$kind" "$path" "$pass" || ok=0
  fi
  rm -rf "$WORK/d3-$id"
  grep -q "^CHECK ok pp $kind $path $pass" "$log" || ok=0
  if [ "$pass" = main ]; then nonempty "$OUT/d3/$kind.$path.main.json" 2 && [ -s "$OUT/d3/$kind.$path.main.prof" ] || ok=0
  elif [ "$kind" = jvm ]; then nonempty "$OUT/d3/jvm.$path.sample.collapsed" 5 || ok=0
  else [ -s "$OUT/d3/native.$path.sample.sample.json" ] || ok=0; fi
  [ "$ok" = 1 ]
}

if [ "${SKIP_D3:-0}" != 1 ]; then
  echo "== D-3 path profiles: $PATHS"
  consec=0; ran=0; failed=0
  for kind in native jvm; do
    for path in $PATHS; do
      for pass in main sample; do
        if [ "$pass" = sample ] && [ "$kind" = jvm ] && [ "$HAVE_ASPROF" = 0 ]; then echo "  skip $kind.$path.sample (no async-profiler agent at $ASPROF; REQUIRE_ASPROF=1 would fail the run)"; continue; fi
        [ "$consec" -ge 2 ] && { echo "run.sh: two failures in a row, stopping D-3" >&2; break 3; }
        t=$(date +%s); ran=$((ran + 1))
        if d3run "$kind" "$path" "$pass"; then echo "  ok   $kind.$path.$pass ($(($(date +%s) - t)) s)"; consec=0
        else echo "  FAIL $kind.$path.$pass ($(($(date +%s) - t)) s); tail of $OUT/d3/$kind.$path.$pass.out:"; tail -4 "$OUT/d3/$kind.$path.$pass.out" | cut -c1-240 | sed 's/^/       /'; failed=$((failed + 1)); consec=$((consec + 1)); rc=1; fi
      done
    done
  done
  [ "$ran" -gt 0 ] || { echo "run.sh: D-3 ran no process"; rc=1; }
  uv run "${UVA[@]}" --no-project --python "$PYV" python "$H/profile_report.py" "$OUT/d3" > "$OUT/d3/profile_report.out" 2>&1 || { echo "  profile_report.py failed: $(tail -1 "$OUT/d3/profile_report.out")"; rc=1; }
  nonempty "$OUT/d3/PROFILE-SUMMARY.md" 5 || { echo "  PROFILE-SUMMARY.md is missing or empty"; rc=1; }
  echo "  D-3: ran=$ran failed=$failed"
fi
echo "run.sh: done, rc=$rc, elapsed $(($(date +%s) - T0)) s, out $OUT"
exit "$rc"
