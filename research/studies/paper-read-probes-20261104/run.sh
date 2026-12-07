#!/usr/bin/env bash
# REMOVE WHEN: the 26.11.1 wheel freeze (2026-11-10) has passed and the verdicts of both probes are in PAPER-PATHS.md / BACKLOG-bindings.md.
# run.sh NATIVE_WHEEL JVM_WHEEL: probe_json_list.py on the native wheel, probe_timeseries.py on the native and then the JVM wheel, UNTIMED, one fresh process each, pinned to the MEASURE-lane cores.
# Start it only through MEASURE-QUEUE.txt (quiet_build.sh), never by hand on the laptop (CORES.md). README.md has the question, the outcomes and the MEASURE line.
# Needs ../paper-ingest-probes-20261104/_common.py (shared helpers, loaded by path): do not delete that folder before this one.
# Env (defaults): OUT=$H/out-<UTC date>  WORK=$HOME/build-scratch/tmp/paper-read-probes  CPUS=8-15 (only 8..15 accepted)  HEAP=2g (both wheels)  PYV=3.12  NP=2.5.4
#   UVOFF=--offline (UVOFF="" when a package is not cached)  PROC_TIMEOUT=900 (s per process)  SMOKE=1 (tiny sizes, plumbing only)
#   PROBE_N PROBE_REPS_SCALE PROBE_SHAPES PROBE_VEC_ROWS (probe_json_list)  PROBE_TS_POINTS PROBE_TS_HOSTS PROBE_TS_CHUNK PROBE_TS_PRIMITIVE (probe_timeseries)
# Exit status: 0 only if all three processes exited 0, every log has its DONE line with failed=0 missing=0, the number of CHECK ok=1 lines is the expected one, and the two wheels read back the same
# source samples (src_sha). Exit 1 otherwise (all three still run). Exit 2: bad arguments or environment.
set -u
H=$(cd "$(dirname "$0")" && pwd)
[ $# -eq 2 ] || { echo "usage: run.sh NATIVE_WHEEL JVM_WHEEL" >&2; exit 2; }
NATIVE_WHEEL=$(realpath "$1") || exit 2
JVM_WHEEL=$(realpath "$2") || exit 2
for f in "$NATIVE_WHEEL" "$JVM_WHEEL"; do [ -s "$f" ] || { echo "run.sh: missing wheel $f" >&2; exit 2; }; done
case $(basename "$NATIVE_WHEEL") in arcadedb-*-py3-none-*.whl) ;; *) echo "run.sh: $NATIVE_WHEEL is not an arcadedb-<v>-py3-none-<platform>.whl (the native distribution)" >&2; exit 2;; esac
case $(basename "$JVM_WHEEL") in arcadedb_jvm-*.whl) ;; *) echo "run.sh: $JVM_WHEEL is not an arcadedb_jvm-<v>-*.whl (the JVM distribution)" >&2; exit 2;; esac
[ -f "$H/../paper-ingest-probes-20261104/_common.py" ] || { echo "run.sh: ../paper-ingest-probes-20261104/_common.py is missing (the probes load it by path)" >&2; exit 2; }
SMOKE=${SMOKE:-0}
HEAP=${HEAP:-2g}; PYV=${PYV:-3.12}; NP=${NP:-2.5.4}; UVOFF=${UVOFF---offline}
CPUS=${CPUS:-8-15}; PROC_TIMEOUT=${PROC_TIMEOUT:-900}
if [ "$SMOKE" = 1 ]; then
  export PROBE_N=${PROBE_N:-2000} PROBE_REPS_SCALE=${PROBE_REPS_SCALE:-0.02} PROBE_VEC_ROWS=${PROBE_VEC_ROWS:-300} PROBE_TS_POINTS=${PROBE_TS_POINTS:-200000}
fi
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || date -u +%Y%m%d)}
WORK=${WORK:-$HOME/build-scratch/tmp/paper-read-probes}
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed for this job (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null || { echo "run.sh: uv not found" >&2; exit 2; }
command -v taskset > /dev/null || { echo "run.sh: taskset not found" >&2; exit 2; }
taskset -c "$CPUS" true || { echo "run.sh: taskset -c $CPUS failed" >&2; exit 2; }
mkdir -p "$OUT" "$WORK" || exit 2
TMPD=$(mktemp -d "$WORK/run.XXXXXX") || exit 2
sha256sum "$NATIVE_WHEEL" "$JVM_WHEEL" > "$OUT/WHEELS.sha256"
UVA=(); [ -n "$UVOFF" ] && UVA+=("$UVOFF")
WITH=(--with "numpy==$NP")
rc=0

# pyrun KIND LOG SCRIPT: one fresh process on the wheel of KIND, pinned, with the arm's heap flag and a disk TMPDIR.
pyrun() {
  local kind=$1 log=$2 script=$3 wheel
  if [ "$kind" = native ]; then wheel=$NATIVE_WHEEL; else wheel=$JVM_WHEEL; fi
  local envs=(-u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_SAMPLE -u ARCADEDB_NATIVE_BIN_REPLY)
  local extra=()
  if [ "$kind" = native ]; then extra+=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP"); else extra+=(ARCADEDB_JVM_ARGS="-Xmx$HEAP"); fi
  env "${envs[@]}" "${extra[@]}" PYTHONHASHSEED=0 TMPDIR="$TMPD" \
    timeout "$PROC_TIMEOUT" taskset -c "$CPUS" nice -n 0 \
    uv run "${UVA[@]}" --no-project --python "$PYV" --with "$wheel" "${WITH[@]}" python -I "$H/$script" > "$log" 2>&1 < /dev/null
}

# expected number of CHECK ok=1 lines: json_list = 12 shapes + vec.bin_on + vec.bin_off + mixed; timeseries = lane A, lists A, lane B
expected_checks() { case $1 in probe_json_list.py) echo 15;; probe_timeseries.py) echo 3;; esac; }
if [ -n "${PROBE_SHAPES:-}" ]; then echo "run.sh: PROBE_SHAPES set: the expected CHECK count is not enforced" >&2; ENFORCE=0; else ENFORCE=1; fi

# JOBS: "kind script"
for job in "native probe_json_list.py" "native probe_timeseries.py" "jvm probe_timeseries.py"; do
  kind=${job% *}; script=${job#* }
  name=${script%.py}; name=${name#probe_}
  log="$OUT/$kind-$name.log"
  echo "== $kind $script ($(date -u +%H:%M:%S))"
  pyrun "$kind" "$log" "$script"; st=$?
  if [ "$st" -ne 0 ]; then echo "   FAIL exit $st (see $log)"; rc=1; fi
  if ! grep -q '^DONE ' "$log"; then echo "   FAIL no DONE line in $log"; rc=1; continue; fi
  if grep -q ' ok=0' "$log"; then echo "   FAIL a CHECK is ok=0 in $log"; rc=1; fi
  got=$(grep -c '^CHECK .* ok=1' "$log")
  want=$(expected_checks "$script")
  if [ "$ENFORCE" = 1 ] && [ "$SMOKE" != 1 ] && [ "$got" -ne "$want" ]; then echo "   FAIL $got CHECK ok=1 lines, expected $want ($log)"; rc=1; fi
  if [ "$got" -lt 1 ]; then echo "   FAIL no CHECK ok=1 line in $log"; rc=1; fi
  grep -q '^PATH ' "$log" || { echo "   FAIL no PATH line in $log"; rc=1; }
  grep -q '^DONE .* failed=0 missing=0' "$log" || { echo "   FAIL DONE line reports failed or missing checks in $log"; rc=1; }
done

# the two wheels must have compared their read-back with the same source samples
shas() { grep -o '^CHECK ts\..* src_sha=[0-9a-f]*' "$1" 2> /dev/null | sed 's/.* src_sha=//' | sort -u; }
sn=$(shas "$OUT/native-timeseries.log"); sj=$(shas "$OUT/jvm-timeseries.log")
if [ -z "$sn" ] || [ "$sn" != "$sj" ]; then echo "   FAIL src_sha of the read-back differs between the wheels or is missing (native: '$sn' jvm: '$sj')"; rc=1; fi

# one reading file: every fact line of the logs, in order
{ for pair in "native json_list" "native timeseries" "jvm timeseries"; do
    kind=${pair% *}; name=${pair#* }
    echo "### $kind $name"; grep -E '^(ENV|PATH|RESULT|CHUNK|MICRO|PROFILE_TOP|PROFILE|FINDING|NOTE|CHECK|DONE) ' "$OUT/$kind-$name.log" 2> /dev/null
  done; } > "$OUT/SUMMARY.txt"
echo "summary: $OUT/SUMMARY.txt"
# the scratch folder is this run's own (mktemp above); gate the removal on that
[ -d "$TMPD" ] && case $TMPD in "$WORK"/run.*) rm -rf -- "$TMPD";; esac
exit $rc
