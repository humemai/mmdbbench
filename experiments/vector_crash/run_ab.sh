#!/usr/bin/env bash
# run_ab.sh: one entry point for a job runner (or a person): `OUT=<label> bash run_ab.sh`. Labels:
#   smoke   prep (compile with both JDKs, seed the templates), then the dry run on BOTH JDKs (every kill point with few iterations, one 15 s cell, one 15 s many cell), then score.py on the dry output.
#           A rehearsal of the harness: never a result, its figures are not data.
#   a, b    study A (kill -9) and study B (concurrent writers and readers); each needs prep.OK and dry.OK of the same BASE (the smoke writes them). A registered run is started only after the pin is declared in README.md.
# Output goes to $BASE/out/<label> (BASE of env.sh), never into the source tree. A label runs once: an existing output folder is refused.
# Exit: 0 every stage ran and the scorer ran, 2 usage or a label that ran already, other: the failing stage's code (its marker says why).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
LABEL=${OUT:-}
case $LABEL in smoke|a|b) ;; *) echo "run_ab.sh: OUT must be smoke, a or b (got '$LABEL')" >&2; exit 2;; esac
O=$BASE/out/$LABEL
[ ! -e "$O" ] || { echo "run_ab.sh: $O exists: a label runs once" >&2; exit 2; }
mkdir -p "$BASE/out"
export OUT=$O
py() { uv run --no-project --quiet python -I -B "$@"; }
if [ "$LABEL" = smoke ]; then
  bash "$H/run_all.sh" prep || exit $?
  DRY_JDKS=${DRY_JDKS:-"25 21"} bash "$H/run_all.sh" dry || exit $?
  # the scorer on the dry output: a plumbing check of the judge (the verdicts are INCOMPLETE by design: 2 valid kills, not 20)
  py "$H/score.py" a "$O"; echo "score.py a rc=$?"
  py "$H/score.py" b "$O"; echo "score.py b rc=$?"
  echo "smoke: never a result"
else
  bash "$H/run_all.sh" "$LABEL"; rc=$?
  py "$H/score.py" "$LABEL" "$O" | tee "$O/analysis.txt"
  exit $rc
fi
