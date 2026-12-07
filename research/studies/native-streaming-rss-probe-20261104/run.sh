#!/usr/bin/env bash
# REMOVE WHEN: the TA-11 verdict (native streaming results) is recorded in BACKLOG-bindings.md and the study native-streaming-ab-laptop-20261104 is finished or dropped.
# run.sh NATIVE_WHEEL JVM_WHEEL: peak RSS of a 1M-row read through each result path (probe.py), native wheel against JVM wheel, UNTIMED (MEASURE job: runs alone, cores 8-15).
# Start it only through MEASURE-QUEUE.txt (quiet_build.sh), never by hand on the laptop (CORES.md). README.md has the question, the drop rule and the MEASURE line.
# Per wheel: one `load` process builds the 1M-row database once (not measured); then every (path, rep) is ONE fresh process that opens a fresh copy of it, so no path inherits another's memory.
# Env (defaults): OUT=$H/out-<UTC date>  WORK=$HOME/build-scratch/tmp/native-streaming-rss-probe  N=1000000  REPS=3 (rss processes per path and wheel)  TMREPS=1 (tracemalloc processes)
#   CPUS=8-15 (only 8..15 accepted)  HEAP=2g (both wheels, the same explicit flag)  PYV=3.12  NP=2.5.4 PA=26.0.0 PD=3.1.0 PL=2.1.0 JP=1.7.1  UVOFF=--offline  PROC_TIMEOUT=900  SMOKE=1 (N=20000, REPS=1, plumbing only)
#   PATHS="ijb ijb1k iter_dicts to_list to_json_list to_columns to_arrow to_polars to_dataframe"
# Exit status: 0 only if every process exited 0, every log has DONE failed=0 and a CHECK ok=1, and score.py printed a VERDICT line. Exit 1 otherwise (all cells still run). Exit 2: bad arguments or environment.
set -u
H=$(cd "$(dirname "$0")" && pwd)
[ $# -eq 2 ] || { echo "usage: run.sh NATIVE_WHEEL JVM_WHEEL" >&2; exit 2; }
NATIVE_WHEEL=$(realpath "$1") || exit 2
JVM_WHEEL=$(realpath "$2") || exit 2
for f in "$NATIVE_WHEEL" "$JVM_WHEEL"; do [ -s "$f" ] || { echo "run.sh: missing wheel $f" >&2; exit 2; }; done
case $(basename "$NATIVE_WHEEL") in arcadedb-*-py3-none-*.whl) ;; *) echo "run.sh: $NATIVE_WHEEL is not an arcadedb-<v>-py3-none-<platform>.whl (the native distribution)" >&2; exit 2;; esac
case $(basename "$JVM_WHEEL") in arcadedb_jvm-*.whl) ;; *) echo "run.sh: $JVM_WHEEL is not an arcadedb_jvm-<v>-*.whl (the JVM distribution)" >&2; exit 2;; esac
SMOKE=${SMOKE:-0}
if [ "$SMOKE" = 1 ]; then N=${N:-20000}; REPS=${REPS:-1}; TMREPS=${TMREPS:-1}; else N=${N:-1000000}; REPS=${REPS:-3}; TMREPS=${TMREPS:-1}; fi
HEAP=${HEAP:-2g}; PYV=${PYV:-3.12}; NP=${NP:-2.5.4}; PA=${PA:-26.0.0}; PD=${PD:-3.1.0}; PL=${PL:-2.1.0}; JP=${JP:-1.7.1}; UVOFF=${UVOFF---offline}
CPUS=${CPUS:-8-15}; PROC_TIMEOUT=${PROC_TIMEOUT:-900}
PATHS=${PATHS:-"ijb ijb1k iter_dicts to_list to_json_list to_columns to_arrow to_polars to_dataframe"}
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || date -u +%Y%m%d)}
WORK=${WORK:-$HOME/build-scratch/tmp/native-streaming-rss-probe}
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed for this job (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null || { echo "run.sh: uv not found" >&2; exit 2; }
command -v taskset > /dev/null || { echo "run.sh: taskset not found" >&2; exit 2; }
taskset -c "$CPUS" true || { echo "run.sh: taskset -c $CPUS failed" >&2; exit 2; }
[ -s "$H/probe.py" ] && [ -s "$H/score.py" ] || { echo "run.sh: probe.py or score.py is missing next to run.sh" >&2; exit 2; }
mkdir -p "$OUT" "$WORK" || exit 2
TMPD=$(mktemp -d "$WORK/run.XXXXXX") || exit 2
sha256sum "$NATIVE_WHEEL" "$JVM_WHEEL" > "$OUT/WHEELS.sha256"
UVA=(); [ -n "$UVOFF" ] && UVA+=("$UVOFF")
rc=0

# pyrun KIND LOG ARGS...: one fresh process of probe.py on the wheel of KIND, pinned, same explicit heap flag on both wheels, disk TMPDIR.
pyrun() {
  local kind=$1 log=$2; shift 2
  local wheel with extra
  local envs=(-u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_BIN_REPLY)
  with=(--with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" --with "polars==$PL")
  if [ "$kind" = native ]; then wheel=$NATIVE_WHEEL; extra=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP"); else wheel=$JVM_WHEEL; extra=(ARCADEDB_JVM_ARGS="-Xmx$HEAP"); with+=(--with "JPype1==$JP"); fi
  env "${envs[@]}" "${extra[@]}" PYTHONHASHSEED=0 TMPDIR="$TMPD" \
    timeout "$PROC_TIMEOUT" taskset -c "$CPUS" nice -n 0 \
    uv run "${UVA[@]}" --no-project --python "$PYV" --with "$wheel" "${with[@]}" python -I "$H/probe.py" "$@" > "$log" 2>&1 < /dev/null
}

# check LOG: DONE failed=0 and at least one CHECK ok=1, no ok=0
check() {
  local log=$1
  grep -q '^DONE failed=0' "$log" || { echo "   FAIL no 'DONE failed=0' line in $log"; rc=1; return; }
  grep -q '^CHECK .* ok=1' "$log" || { echo "   FAIL no CHECK ok=1 line in $log"; rc=1; }
  if grep -q '^CHECK .* ok=0' "$log"; then echo "   FAIL a CHECK is ok=0 in $log"; rc=1; fi
}

for kind in native jvm; do
  db="$TMPD/$kind-db"
  mkdir -p "$db" || { echo "   FAIL mkdir $db"; rc=1; continue; }
  echo "== load $kind N=$N ($(date -u +%H:%M:%S))"
  pyrun "$kind" "$OUT/load-$kind.log" load "$db/db" "$N"; st=$?
  if [ "$st" -ne 0 ]; then echo "   FAIL load exit $st (see $OUT/load-$kind.log)"; rc=1; continue; fi
  check "$OUT/load-$kind.log"
  for path in $PATHS; do
    for rep in $(seq 1 "$REPS") $(for t in $(seq 1 "$TMREPS"); do echo "tm$t"; done); do
      cp -r "$db" "$TMPD/$kind-run" || { echo "   FAIL copy of the template database"; rc=1; continue; }
      mode=; case $rep in tm*) mode=tm; sfx=-tm.${rep#tm};; *) sfx=.$rep;; esac
      log="$OUT/$kind-$path$sfx.log"
      pyrun "$kind" "$log" read "$TMPD/$kind-run/db" "$path" "$N" $mode; st=$?
      echo "== $kind $path $rep exit=$st $(grep -o '"delta_mib": [0-9.]*' "$log" 2> /dev/null | head -1)"
      if [ "$st" -ne 0 ]; then echo "   FAIL exit $st (see $log)"; rc=1; fi
      check "$log"
      [ -d "$TMPD/$kind-run" ] && case $TMPD in "$WORK"/run.*) rm -rf -- "$TMPD/$kind-run";; esac
    done
  done
done

uv run "${UVA[@]}" --no-project --python "$PYV" python -I "$H/score.py" "$OUT" | tee "$OUT/SUMMARY.txt"
grep -q '^VERDICT ' "$OUT/SUMMARY.txt" || { echo "   FAIL no VERDICT line (score.py)"; rc=1; }
{ echo "### ENV"; grep -h '^ENV ' "$OUT"/*.log | sort -u; } >> "$OUT/SUMMARY.txt"
# the scratch folder is this run's own (mktemp above); gate the removal on that
[ -d "$TMPD" ] && case $TMPD in "$WORK"/run.*) rm -rf -- "$TMPD";; esac
exit $rc
