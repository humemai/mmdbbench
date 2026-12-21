#!/usr/bin/env bash
# The whole numbers check, in the order landing round N runs it before any PR. Writes every output into OUT.
#   OUT=round2 HARNESS=... SITE=... FREEZE=... PAPER_CSV=... run_all.sh
# Environment (round 1 values are the defaults):
#   HARNESS        harness worktree of the landing branch (code, runs.jsonl, freeze, payload)
#   LANDING_BRANCH its branch name, written into the manifest
#   SITE, SITE_REF the humem.ai clone and ref whose src/data/dbbench-benchmarks.json is the live payload (git show, never the working tree)
#   FREEZE         the landing freeze CSV; PAPER_CSV, PAPER_SUMS the copy in the paper notes and its SHA256SUMS
#   ROWS           the harness rows file (runs.jsonl), read for the outcome cells (OOM, time caps)
#   MMDBBENCH_ROWS the rows asset of mmdbbench when it exists (optional)
#   ENGINE_PIN, COMPARATOR_PIN, LANES   the landing's pins and lanes; PY the harness python
#   NO_DETERMINISM=1 skips the two pipeline runs (minutes)
#   MP_ARMS, MP_BUILDS  the landing's dense overlay parameters (land_stage --mp-arms/--mp-builds, BENCH_MP_ARMS/BENCH_MP_BUILDS): handed to the determinism pipeline as arguments
# Exit 0 only when every step passes. A difference in step 2 or 3 is a finding for the owner, never patched here.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HERE/round1-20261114}
HARNESS=${HARNESS:-$BUILD_SCRATCH/landing-live-20261114}
LANDING_BRANCH=${LANDING_BRANCH:-landing/2611-n3-e2-l1tpc-l2}
SITE=${SITE:-$REPOS/humemai/humem.ai}; SITE_REF=${SITE_REF:-origin/main}
# The harness lives in benchmarks/experiments of the old repository and in experiments/ of humemai/mmdbbench (2026-11-14): the layout is read from the checkout.
if [ -f "$HARNESS/experiments/export_web.py" ]; then EXPDIR=experiments; else EXPDIR=benchmarks/experiments; fi
RES=$HARNESS/$EXPDIR/results
FREEZE=${FREEZE:-$RES/runs_paper.csv}
# PAPER_NOTES (the private paper notes folder) is needed only when PAPER_CSV or PAPER_SUMS is not given
if [ -z "${PAPER_CSV:-}" ] || [ -z "${PAPER_SUMS:-}" ]; then : "${PAPER_NOTES:?set PAPER_NOTES, or both PAPER_CSV and PAPER_SUMS}"; fi
PAPER_DIR=${PAPER_NOTES:-}/numbers-n3-draft-20261114
PAPER_CSV=${PAPER_CSV:-$PAPER_DIR/runs_paper_e2_l1tpc_l2_draft.csv}; PAPER_SUMS=${PAPER_SUMS:-$PAPER_DIR/SHA256SUMS}
ROWS=${ROWS:-$RES/runs.jsonl}
OVERLAY_DIRS=${OVERLAY_DIRS:-}   # the landing's dense overlay directories (dense_mp5_<pin>, dense_mp5_small_<pin>), space separated: a parameter, for the l3d table
OV=(); for d in $OVERLAY_DIRS; do OV+=(--overlay-dir "$d"); done
ENGINE_PIN=${ENGINE_PIN:-a3a5d1245}; COMPARATOR_PIN=${COMPARATOR_PIN:-e85469273}; LANES=${LANES:-e2,l1tpc,l2}
PY=${PY:-$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python}
RUN="uv run --no-project python -I"
mkdir -p "$OUT" || exit 2
PAYLOAD=$OUT/payload-live.json
git -C "$SITE" show "$SITE_REF:src/data/dbbench-benchmarks.json" > "$PAYLOAD" || { echo "cannot read the live payload"; exit 2; }
fail=0
echo "== 1. compare_copies: the private-notes CSV against the landing freeze"
$RUN "$HERE/compare_copies.py" "$PAPER_CSV" "$FREEZE" --sums "$PAPER_SUMS" > "$OUT/compare_copies.txt" 2>&1; rc=$?; tail -3 "$OUT/compare_copies.txt"; [ $rc -eq 0 ] || { echo "  step 1 exit $rc"; fail=1; }
echo "== 2. verify_numbers: live payload against the freeze (rep rows recomputed)"
$RUN "$HERE/verify_numbers.py" --payload "$PAYLOAD" --csv "$FREEZE" --runs-log "$ROWS" "${OV[@]}" --report "$OUT/verify_freeze.json" > "$OUT/verify_freeze.txt" 2>&1; rc=$?; head -14 "$OUT/verify_freeze.txt" | cut -c1-200; [ $rc -eq 0 ] || { echo "  step 2 exit $rc (see $OUT/verify_freeze.txt)"; fail=1; }
echo "== 3. verify_numbers: live payload against the private-notes CSV"
$RUN "$HERE/verify_numbers.py" --payload "$PAYLOAD" --csv "$PAPER_CSV" --runs-log "$ROWS" "${OV[@]}" --report "$OUT/verify_paper.json" > "$OUT/verify_paper.txt" 2>&1; rc=$?; sed -n 3,6p "$OUT/verify_paper.txt" | cut -c1-200; [ $rc -eq 0 ] || { echo "  step 3 exit $rc (see $OUT/verify_paper.txt)"; fail=1; }
echo "== 4. manifest: every copy named by hash"
opt=(); [ -n "${MMDBBENCH_ROWS:-}" ] && opt=(--optional "mmdbbench_rows=$MMDBBENCH_ROWS") || opt=(--optional "mmdbbench_rows=$OUT/NO-MMDBBENCH-ROWS-YET")
$RUN "$HERE/numbers_manifest.py" --out "$OUT/manifest.json" --harness-repo "$HARNESS" --landing-branch "$LANDING_BRANCH" \
  --engine-pin "$ENGINE_PIN" --comparator-pin "$COMPARATOR_PIN" --file "freeze=$FREEZE" --file "payload=$PAYLOAD" \
  --file "paper_draft=$PAPER_CSV" --file "rows=$ROWS" "${opt[@]}" \
  --site-repo "$SITE" --site-ref "$SITE_REF" || { echo "  step 4 failed"; fail=1; }
if [ "${NO_DETERMINISM:-0}" != 1 ]; then
  echo "== 5. determinism: the pipeline twice, different env, every output by sha256"
  "$HERE/run_determinism.sh" "$HARNESS" "${SCRATCH:-$BUILD_SCRATCH/determinism-$(basename "$OUT")}" "$ENGINE_PIN" "$COMPARATOR_PIN" "$LANES" "$PY" "$SITE" "$SITE_REF" "$PAYLOAD" "${MP_ARMS:-}" "${MP_BUILDS:-3}" > "$OUT/determinism.txt" 2>&1; rc=$?
  cat "$OUT/determinism.txt" | cut -c1-200; [ $rc -eq 0 ] || { echo "  step 5 exit $rc"; fail=1; }
fi
echo "== 6. roster against the page: every staged cell the freeze holds is printed on the page or declared (landing_gates.py page, mmdbbench#78)"
if [ -f "$HARNESS/$EXPDIR/landing_gates.py" ]; then
  BENCH_ONLY_LANES="$LANES" $RUN "$HARNESS/$EXPDIR/landing_gates.py" page --roster "$HARNESS/$EXPDIR/roster_2611.json" --payload "$PAYLOAD" --freeze "$FREEZE" > "$OUT/roster_page.txt" 2>&1; rc=$?
  tail -4 "$OUT/roster_page.txt" | cut -c1-200; [ $rc -eq 0 ] || { echo "  step 6 exit $rc"; fail=1; }
else
  echo "  the tools of this landing have no landing_gates.py: a landing without the roster gate does not pass"; fail=1
fi
[ $fail -eq 0 ] && echo "ALL STEPS PASSED" || echo "AT LEAST ONE STEP FAILED: read the files in $OUT"
exit $fail
