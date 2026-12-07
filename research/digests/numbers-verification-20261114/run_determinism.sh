#!/usr/bin/env bash
# Run the generation pipeline twice from the same inputs into two clean scratch directories, under
# DIFFERENT conditions on purpose (PYTHONHASHSEED, TZ, LC_ALL, scratch path), then compare every output file.
#   run_determinism.sh HARNESS_WORKTREE SCRATCH_DIR ENGINE_PIN COMPARATOR_PIN LANES PYTHON SITE_REPO SITE_REF [LIVE_PAYLOAD]
# The exporter also reads the SITE's page source (src/lib/dbbench/lanes.ts, for the order of the coverage table's columns, via
# BENCH_SITE_DIR) and refresh_web_page.check_table_coverage rewrites the payload afterwards (pending_tables): both are part of the
# pipeline here. The site source is a git-archive copy of SITE_REF, never the working tree.
# The code is read from HARNESS_WORKTREE and never written (PYTHONDONTWRITEBYTECODE; BENCH_RESULTS_DIR
# points at the copies; the worktree's git status is compared before and after). Inputs are copied from
# HARNESS_WORKTREE/<experiments dir>/results (experiments/ in mmdbbench, benchmarks/experiments/ in the old repository) minus the three outputs, which must be regenerated.
# Entry points: make_paper_tables.py then export_web.py, as refresh_web_page.py calls them
# (make_paper_figures.py is not run: it draws, it does not number).
# Exit 0: every output file identical. 1: a difference. 2: a step failed.
set -u
WT=${1:?worktree}; SCR=${2:?scratch dir}; PIN=${3:?engine pin}; CPIN=${4:?comparator pin}; LANES=${5:?lanes}; PY=${6:?python}; SITE=${7:?site repo}; SITE_REF=${8:?site ref}; LIVE=${9:-}
MPARMS=${10:-}; MPBUILDS=${11:-3}   # the landing's dense overlay parameters (BENCH_MP_ARMS, BENCH_MP_BUILDS): arguments, never inherited env
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -f "$WT/experiments/export_web.py" ]; then EXPDIR=experiments; else EXPDIR=benchmarks/experiments; fi   # mmdbbench or the old repository
REF=$WT/$EXPDIR/results
EXP=$WT/$EXPDIR
before=$(git -C "$WT" status --porcelain | sort | sha256sum)
mkdir -p "$SCR" || exit 2
mkdir -p "${SCR:?}/site" && git -C "$SITE" archive "$SITE_REF" src | tar -x -C "$SCR/site" || exit 2
for X in A B; do
  D="${SCR:?}/${X:?}"
  [ -d "$D" ] && { echo "refusing: $D exists (use a new scratch dir)"; exit 2; }
  mkdir -p "$D" && cp -a "$REF" "$D/results" || exit 2
  R="$D/results"
  for f in runs_paper.csv web_benchmarks.json; do rm -f "${R:?}/$f"; done
  rm -rf "${R:?}/generated"
done
declare -A SEED=( [A]=1 [B]=4242 ) TZS=( [A]=UTC [B]=Asia/Seoul ) LCS=( [A]=C [B]=C.UTF-8 )
for X in A B; do
  (
    cd "$WT" || exit 2
    export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=${SEED[$X]} TZ=${TZS[$X]} LC_ALL=${LCS[$X]}
    export BENCH_SITE_DIR="$SCR/site" BENCH_RESULTS_DIR="$SCR/$X/results" BENCH_ENGINE_COMMIT=$PIN BENCH_COMPARATOR_PIN=$CPIN BENCH_ONLY_LANES=$LANES
    export BENCH_MP_BUILDS=$MPBUILDS; if [ -n "$MPARMS" ]; then export BENCH_MP_ARMS=$MPARMS; else unset BENCH_MP_ARMS; fi
    nice -n 19 "$PY" "$EXP/make_paper_tables.py" > "$SCR/$X/make_paper_tables.log" 2>&1 || { echo "make_paper_tables failed in $X (see $SCR/$X/make_paper_tables.log)"; exit 2; }
    nice -n 19 "$PY" "$EXP/export_web.py" > "$SCR/$X/export_web.log" 2>&1 || { echo "export_web failed in $X (see $SCR/$X/export_web.log)"; exit 2; }
    "$PY" - "$EXP" "$SCR/site" "$SCR/$X/results/web_benchmarks.json" "$LANES" > "$SCR/$X/coverage_step.log" 2>&1 <<'PY' || { echo "check_table_coverage failed in $X"; exit 2; }
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import refresh_web_page as m
rc = m.check_table_coverage(Path(sys.argv[3]), Path(sys.argv[2]) / m.PAGE_SOURCE, {x for x in sys.argv[4].split(",") if x})
sys.exit(rc)
PY
  ) || exit 2
done
after=$(git -C "$WT" status --porcelain | sort | sha256sum)
if [ "$before" = "$after" ]; then echo "harness worktree untouched"; else echo "HARNESS WORKTREE CHANGED BY THE RUN"; exit 2; fi
echo "== A vs B (everything under results/)"
uv run --no-project python -I "$HERE/compare_dirs.py" "$SCR/A/results" "$SCR/B/results"; rc=$?
echo "== A vs the freeze and payload the landing committed"
if [ -n "$LIVE" ]; then
  if cmp -s "$SCR/A/results/web_benchmarks.json" "$LIVE"; then echo "  web_benchmarks.json: byte-identical to the live site payload"; else echo "  web_benchmarks.json: DIFFERS from the live site payload"; rc=1; fi
fi
for f in runs_paper.csv web_benchmarks.json; do
  if cmp -s "$SCR/A/results/$f" "$REF/$f"; then echo "  $f: identical to the committed copy"; else echo "  $f: DIFFERS from the committed copy"; rc=1; fi
done
exit $rc
