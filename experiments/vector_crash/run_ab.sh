#!/usr/bin/env bash
# run_ab.sh: one entry point for a job runner (or a person): `OUT=<label> bash run_ab.sh`. Labels:
#   build     fetch the engine jars, check their sha256 against the pin, compile with both JDKs, seed the templates (prep.sh). Reruns are fine.
#   smoke     (build if prep.OK is missing), then the dry run on BOTH JDKs (every kill point with few iterations, one 15 s cell, one 15 s many cell), then score.py on the dry output.
#             A rehearsal of the harness: never a result, its figures are not data. Asserts that rows were scored (rows > 0) or exits 5.
#   a, b      the counted runs: study A (kill -9) and study B (concurrent writers and readers); each needs prep.OK and dry.OK (the smoke writes the latter).
#   summary   score.py a and b over the counted output, written to results/summary.txt; exit 0 only when both studies were judged (the verdict lines say PASS, FAIL or INCOMPLETE).
# Output goes to $RESULTS/<label> (default: results/ next to this file, the kit's results folder); a label other than build and summary runs once: an existing output folder is refused.
# One run at a time: an exclusive lock on $BASE/run.lock (BASE of env.sh is this kit's own work folder). The kit is checked against SHA256SUMS first (results/ is not in it).
# Exit: 0 every stage ran and the scorer ran, 2 usage, a changed kit or a label that ran already, 4 another run holds the lock, 5 no scored rows, other: the failing stage's code (its marker says why).
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; . "$H/env.sh"
LABEL=${OUT:-}
case $LABEL in build|smoke|a|b|summary) ;; *) echo "run_ab.sh: OUT must be build, smoke, a, b or summary (got '$LABEL')" >&2; exit 2;; esac
if [ -e "$H/SHA256SUMS" ]; then
  sha256sum --quiet -c "$H/SHA256SUMS" || { echo "run_ab.sh: the kit differs from SHA256SUMS: a partial copy or an edit" >&2; exit 2; }
else echo "run_ab.sh: no SHA256SUMS (a kit in a repo checkout; the study root copy has one)" >&2; fi
RESULTS=${RESULTS:-$H/results}
mkdir -p "$BASE"
exec 9> "$BASE/run.lock"; flock -n 9 || { echo "run_ab.sh: another run holds $BASE/run.lock" >&2; exit 4; }
py() { uv run --no-project --quiet python -I -B "$@"; }
O=$RESULTS/$LABEL
case $LABEL in build|summary) ;; *) [ ! -e "$O" ] || { echo "run_ab.sh: $O exists: a label runs once" >&2; exit 2; };; esac
mkdir -p "$RESULTS"
if [ "$LABEL" = build ]; then
  bash "$H/run_all.sh" prep; exit $?
elif [ "$LABEL" = summary ]; then
  mkdir -p "$O"; S=$O/summary.txt; : > "$S"; rc=0
  for st in a b; do
    [ -d "$RESULTS/$st" ] || { echo "summary: no $RESULTS/$st (run OUT=$st first)" | tee -a "$S"; rc=2; continue; }
    py "$H/score.py" "$st" "$RESULTS/$st" | tee -a "$S"; [ "${PIPESTATUS[0]}" = 0 ] || rc=${PIPESTATUS[0]}
  done
  exit $rc
fi
mkdir -p "$O"; export OUT=$O
if [ "$LABEL" = smoke ]; then
  [ -e "$MK/prep.OK" ] || bash "$H/run_all.sh" prep || exit $?
  DRY_JDKS=${DRY_JDKS:-"25 21"} bash "$H/run_all.sh" dry || exit $?
  # the scorer on the dry output: a plumbing check of the judge (the verdicts are INCOMPLETE by design: 2 valid kills, not 20)
  py "$H/score.py" a "$O"; echo "score.py a rc=$?"
  py "$H/score.py" b "$O"; echo "score.py b rc=$?"
  # rows > 0: result lines of study A (one per kill) and of study B (one file with cell lines per cell), per JDK
  ra=$(cat "$O"/results-jdk*.txt 2>/dev/null | grep -c . ); rb=$(cat "$O"/jdk*/*.txt 2>/dev/null | grep -c . )
  echo "smoke rows: study A result lines=$ra, study B cell lines=$rb"
  { [ "$ra" -gt 0 ] && [ "$rb" -gt 0 ]; } || { echo "smoke: no scored rows" >&2; exit 5; }
  echo "smoke: never a result"
else
  bash "$H/run_all.sh" "$LABEL"; rc=$?
  py "$H/score.py" "$LABEL" "$O" | tee "$O/analysis.txt"
  exit $rc
fi
