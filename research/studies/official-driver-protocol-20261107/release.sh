#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped. WRITTEN 2026-11-07, NOT RUN.
# release.sh [UNIT...] (default: jvm native): the light gate before the timed lines may run. UNTIMED, cores 14,15 (MEASURE-QUEUE line, MEASURE 0: it reports no latency; the dry run claims nothing).
# Per unit: (1) server.sh start (idle cores 14,15 here), protocol port probe, image content witness; (2) the CORRECTNESS matrix, one process per arm environment (X: o4, O: o2, G: grpc, L: lean pg bolt mongo
# redis), merged into logs/<unit>/correctness.md; (3) the DRY RUN of the real run_ab.sh (NIGHT_DRY=1, no gates, CPUS=14,15, 1 round, 200 calls) and a score.py pass on it; (4) the gate: every arm of
# ARMS_HEADLINE ran, no ADAPTER-FAIL in the headline arms, no INVALID, the dry run printed ALLDONE. On pass it removes skip/<study>@ab-<unit> from the timed queue's skip dir (only that file). The correctness
# DIFFs are NOT a gate for the timed run (a DIFF is a finding for the report); adapter failures are (a broken adapter measures nothing).
set -u
H=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$H"); QDIR=$H/../laptop-night-queue-20261022; L=$H/logs; mkdir -p "$L"
UNITS=${*:-"jvm native"}; rc_all=0
for u in $UNITS; do
  export UNIT=$u; . "$H/env.sh" || exit 1; LU=$L/$u; mkdir -p "$LU"
  export IDLE_CPUS=14,15 CPUS=14,15
  { echo "== $(date '+%F %T') unit $u"; "$H/server.sh" start "$LU"; } > "$LU/server.out" 2>&1 || { echo "unit $u: server did not start"; rc_all=1; continue; }
  # the data the statements read (Crud, the vectors): run_ab.sh loads it only when it starts the server itself, and this server was started here
  ( cd "$H/inputs/harness" && "$H/uvrun.sh" L -c "import runpy, sys; sys.path.insert(0, '.'); runpy.run_path('setup_data.py', run_name='__main__')" ) > "$LU/setup.out" 2>&1 || { echo "unit $u: setup_data failed (see $LU/setup.out)"; rc_all=1; "$H/server.sh" stop; continue; }
  ( cd "$H" && "$H/uvrun.sh" L client/correctness.py "$LU" --clients lean,pg,bolt,mongo,redis
    "$H/uvrun.sh" X client/correctness.py "$LU" --clients o4
    "$H/uvrun.sh" O client/correctness.py "$LU" --clients o2
    "$H/uvrun.sh" G client/correctness.py "$LU" --clients grpc ) > "$LU/correctness.out" 2>&1
  ( cd "$H" && "$H/uvrun.sh" L client/correctness.py "$LU" --merge ) > "$LU/correctness-merge.out" 2>&1; echo "unit $u: correctness merge rc=$? (see $LU/correctness.md)"
  "$H/server.sh" stop
  rm -rf "$LU/dry" "$LU/dry.lock"   # run_ab.sh resumes from existing run files: a stale dry dir hid the grpcio fix (G.1.txt of 11:24 was read at 12:29)
  NIGHT_DRY=1 NIGHT_LOCK=$LU/dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) OUT=$LU/dry NROUNDS=1 MAXR=1 CALLS=200 WARM=50 SCORE_NOISE=none "$H/run_ab.sh" > "$LU/dry.log" 2>&1
  ok=1
  grep -q '^ALLDONE' "$LU/dry.log" || ok=0
  for a in $ARMS_HEADLINE; do [ -s "$LU/dry/ab/$a.1.txt" ] && grep -q '^RESULT' "$LU/dry/ab/$a.1.txt" || { echo "unit $u: arm $a produced no RESULT"; ok=0; }; done
  grep -q '"class": "ADAPTER-FAIL"' "$LU/correctness.jsonl" 2> /dev/null && grep '"class": "ADAPTER-FAIL"' "$LU/correctness.jsonl" | grep -q -E '"client": "(lean|o4|o2|grpc)"' && { echo "unit $u: ADAPTER-FAIL in a headline client (see $LU/correctness.md)"; ok=0; }
  if [ $ok = 1 ]; then rm -f "$QDIR/skip/$STUDY@ab-$u"; echo "unit $u: RELEASED (removed skip/$STUDY@ab-$u if it was there)"; else echo "unit $u: NOT RELEASED: read $LU/dry.log and $LU/correctness.out"; rc_all=1; fi
done
exit $rc_all
