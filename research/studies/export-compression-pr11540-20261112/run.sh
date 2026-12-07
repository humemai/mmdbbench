#!/usr/bin/env bash
# End-to-end verification of ArcadeData/arcadedb PR 11540 (head and base: common.sh, README.md). Started by the heavy-lane runner (MEASURE 0 lines pr11540-run and pr11540-edge), never from a session shell.
#   run.sh          the cells (N = 20,000 and 100,000 x JDK 25 and 21: a base JVM, then a head JVM, then the verification of every kept file), the settings probes and the stream
#                   differentials of both JDKs, then `summarize.py run` -> RESULTS.md. smoke.sh must have passed (it writes $W/smoke.OK).
#   run.sh edge     the streams above 4 GiB (one JVM per stream and JDK, verified and deleted one at a time), then `summarize.py final` -> RESULTS.md
#   MODE=smoke bash run.sh   the same code at the smallest scale (N = 2,000, one timed run, a 64 MiB edge stream), into smoke/ (called by smoke.sh, writes no RESULTS.md)
# Resumable: every unit leaves a marker in $W/units/<mode>/ and is skipped when it exists (delete the marker or the whole directory to redo a unit). Cores: CPUS (default 12-15), nice 19.
# Raw output: raw/ (smoke/ for the smoke): JSON rows of the Java tools, manifests (*.files.tsv), verification rows (*.verify.jsonl, verify_gz.py), logs/ (JVM output).
# Exit: 0 decided, 2 HARNESS-FAIL (summarize.py), 3 a unit failed or a precondition is missing.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
MODE=${MODE:-run}
TASK=${1:-all}
if [ "$MODE" = smoke ]; then
  OUT=$HERE/smoke; REPS=1; CELLS="2000"; HEAPN=2g
else
  OUT=$HERE/raw; CELLS="20000 100000"
fi
LOGS=$OUT/logs
PY="$UV run --no-project --python 3.12 python -I"
UNITS=$W/units/$MODE

check_sums() { (cd "$HERE" && sha256sum -c --quiet SHA256SUMS) || die "SHA256SUMS does not match (a source changed after it was written: regenerate it deliberately)"; }
unit_done() { [ -e "$UNITS/$1.OK" ]; }
unit_mark() { mkdir -p "$UNITS" && date -Is > "$UNITS/$1.OK"; }
heap_for() { if [ "$MODE" = smoke ]; then echo 2g; elif [ "$1" -ge 50000 ]; then echo 3g; else echo 2g; fi; }

setup() {
  need_libs || die "libraries are not ready (jars_ci.sh)"
  check_sums
  [ "$MODE" = smoke ] || test -e "$W/smoke.OK" || { echo "smoke.OK missing: smoke.sh has not passed" >&2; exit 3; }
  mkdir -p "$OUT" "$LOGS" "$W/tmp"
  case $W in "$B"/export-compression-pr11540*) ;; *) die "bad scratch dir $W" ;; esac
  test -d "$W/cls" && test -d "$W/cls-stream" || compile_all
}

# verify MANIFEST OUT_JSONL: the readers of the study on every file listed
verify() {
  $PY "$HERE/verify_gz.py" "$1" "$2" > "$LOGS/$(basename "$2").log" 2>&1 || die "verify_gz.py failed on $1 (see $LOGS/$(basename "$2").log)"
}

# cell N JDK: a base JVM then a head JVM on the same (JDK, N), then the readers on the kept files
cell() {
  local n=$1 j=$2 u work heap eng sha rc
  u=cell-n$n-jdk$j
  unit_done "$u" && { echo "$u: done earlier"; return 0; }
  work=$W/$MODE/$u
  heap=$(heap_for "$n")
  case $work in "$W"/*) ;; *) die "bad work dir $work" ;; esac
  rm -rf "${work:?}" && mkdir -p "$work/base" "$work/head" || die "cannot make $work"
  rm -f "$OUT/$u-base.jsonl" "$OUT/$u-head.jsonl" "$OUT/$u.files.tsv" "$OUT/$u.verify.jsonl"
  for eng in base head; do
    if [ $eng = base ]; then sha=$BASE_FULL; else sha=$HEAD_FULL; fi
    echo "$(date -Is) $u $eng JVM start" >> "$LOGS/progress.txt"
    jvm_run "$j" "$eng" "$heap" cls ExportCompression11540 --engine "$eng" --n "$n" --work "$work/$eng" --out "$OUT/$u-$eng.jsonl" --manifest "$OUT/$u.files.tsv" \
      --reps "$REPS" --expect-build "$sha" > "$LOGS/$u-$eng.log" 2>&1
    rc=$?
    [ $rc = 0 ] || { rm -rf "${work:?}"; die "$u $eng JVM failed rc=$rc (see $LOGS/$u-$eng.log)"; }
  done
  grep -h 'Compressing the export at level' "$LOGS/$u-head.log" > "$OUT/$u-compressing-lines.txt" 2>&1
  verify "$OUT/$u.files.tsv" "$OUT/$u.verify.jsonl"
  [ "${KEEP:-0}" = 1 ] || rm -rf "${work:?}"
  unit_mark "$u"
}

# probe JDK: the settings, on the base and on the head
probe() {
  local j=$1 u=probe-jdk$1 eng sha rc work
  unit_done "$u" && { echo "$u: done earlier"; return 0; }
  work=$W/$MODE/$u
  rm -rf "${work:?}" && mkdir -p "$work" || die "cannot make $work"
  rm -f "$OUT/$u-base.jsonl" "$OUT/$u-head.jsonl" "$OUT/$u.files.tsv" "$OUT/$u.verify.jsonl"
  for eng in base head; do
    if [ $eng = base ]; then sha=$BASE_FULL; else sha=$HEAD_FULL; fi
    mkdir -p "$work/$eng/cwd"
    JVM_CWD="$work/$eng/cwd" jvm_run "$j" "$eng" 1g cls SettingsProbe --engine "$eng" --work "$work/$eng" --out "$OUT/$u-$eng.jsonl" --manifest "$OUT/$u.files.tsv" --expect-build "$sha" > "$LOGS/$u-$eng.log" 2>&1
    rc=$?
    [ $rc = 0 ] || { rm -rf "${work:?}"; die "$u $eng JVM failed rc=$rc (see $LOGS/$u-$eng.log)"; }
  done
  verify "$OUT/$u.files.tsv" "$OUT/probe-jdk$j.verify.jsonl"
  [ "${KEEP:-0}" = 1 ] || rm -rf "${work:?}"
  unit_mark "$u"
}

# stream JDK: the stream differential on the head's classes
stream() {
  local j=$1 u=stream-jdk$1 work rc
  unit_done "$u" && { echo "$u: done earlier"; return 0; }
  work=$W/$MODE/$u
  rm -rf "${work:?}" && mkdir -p "$work" || die "cannot make $work"
  rm -f "$OUT/$u.jsonl" "$OUT/$u.files.tsv" "$OUT/$u.verify.jsonl"
  jvm_run "$j" head 1g cls-stream StreamDiff --mode small --work "$work" --out "$OUT/$u.jsonl" --manifest "$OUT/$u.files.tsv" > "$LOGS/$u.log" 2>&1
  rc=$?
  [ $rc = 0 ] || { rm -rf "${work:?}"; die "$u JVM failed rc=$rc (see $LOGS/$u.log)"; }
  verify "$OUT/$u.files.tsv" "$OUT/$u.verify.jsonl"
  [ "${KEEP:-0}" = 1 ] || rm -rf "${work:?}"
  unit_mark "$u"
}

# edge JDK ID LEVEL THREADS TOTAL: one stream above 4 GiB, written, read by Java, then verified and deleted before the next
edge_one() {
  local j=$1 id=$2 level=$3 threads=$4 total=$5 u work rc
  u=edge-jdk$j-$id
  unit_done "$u" && { echo "$u: done earlier"; return 0; }
  work=$W/$MODE/$u
  rm -rf "${work:?}" && mkdir -p "$work" || die "cannot make $work"
  rm -f "$OUT/$u.files.tsv"
  jvm_run "$j" head 1g cls-stream StreamDiff --mode edge --id "$id" --level "$level" --threads "$threads" --total "$total" --work "$work" --out "$OUT/edge-jdk$j.jsonl" \
    --manifest "$OUT/$u.files.tsv" > "$LOGS/$u.log" 2>&1
  rc=$?
  [ $rc = 0 ] || { rm -rf "${work:?}"; die "$u JVM failed rc=$rc (see $LOGS/$u.log)"; }
  verify "$OUT/$u.files.tsv" "$OUT/edge-jdk$j.verify.jsonl"
  [ "${KEEP:-0}" = 1 ] || rm -rf "${work:?}"
  unit_mark "$u"
}

edge_all() {
  local j
  for j in 25 21; do
    if [ "$MODE" = smoke ]; then
      edge_one "$j" edge-smoke 1 4 67108864
    else
      edge_one "$j" edge-l1-t4-over 1 4 4296028217
      edge_one "$j" edge-l6-t4-over 6 4 4296028217
      edge_one "$j" edge-l1-t1-over 1 1 4296028217
      edge_one "$j" edge-l1-t4-exact 1 4 4294967296
    fi
  done
}

setup
case $TASK in
  all)
    for j in 25 21; do env_header "$j" > "$OUT/env-jdk$j.txt" 2>&1; done
    for j in 25 21; do probe "$j"; stream "$j"; done
    if [ "$MODE" = smoke ]; then edge_all; fi
    for n in $CELLS; do for j in 25 21; do cell "$n" "$j"; done; done
    if [ "$MODE" = smoke ]; then
      $PY "$HERE/summarize.py" smoke "$OUT"
      exit $?
    fi
    $PY "$HERE/summarize.py" run "$OUT" --write "$HERE/RESULTS.md"
    exit $?
    ;;
  edge)
    edge_all
    $PY "$HERE/summarize.py" final "$OUT" --write "$HERE/RESULTS.md"
    exit $?
    ;;
  *) die "usage: run.sh [all|edge]" ;;
esac
