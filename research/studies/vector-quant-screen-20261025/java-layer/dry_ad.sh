#!/usr/bin/env bash
# dry_ad.sh: dry run of the AD-variant timed scripts at small N on a plumbing path (README "Re-pin 2026-10-29"): layer-1 prep of sift128-10000 (200 queries; ad-NONE ad-INT8 ad-BINARY ad-PQ16 jv-FP32 jv-PQ16 lu-FP32 lu-BBQ1) into a PRIVATE tree on
# the jars of upstream main L1AD (default a3a5d12457), then (a) the TIMED build study (STUDY=build, NIGHT_DRY=1, no gates, private lock, cores 14,15, one round, short JMH), (b) the reopen prep (run_ab_ext.sh prep, STUDY=reopen) and
# (c) the TIMED reopen study (NIGHT_DRY=1, one round). Every java process writes a class-load log (L1CLASSLOG): the proof which engine jar the ad arms ran on. On success (all four stages ok AND the class-load proof names the jars-$L1AD engine) it writes ad-dry-<sha10>.OK and calls release_ad.sh (which releases the build-ad lines, and the reopen-ad lines whose prep_ad_cell.sh already ended OK); no number of it is kept or cited.
# Run through quiet_build: MEASURE=0 NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/dry_ad.sh   REMOVE WHEN: the build-ad and reopen-ad timed lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1AD=${L1AD:-a3a5d12457}; D=${DRY_DIR:-$HOME/build-scratch/ad-dry}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D/cl" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g L1CLASSLOG=$D/cl/cl L1LUCENE=1
. "$H/env-ext.sh"
SUB="ad-NONE ad-INT8 ad-BINARY ad-PQ16 jv-FP32 jv-PQ16 lu-FP32 lu-BBQ1"
ARMS="$SUB" STUDY=lucene bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep-l1.out" 2>&1 || { echo "dry: layer-1 prep failed (see $D/prep-l1.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep-l1.out" || { echo "dry: an arm failed in layer-1 prep (see $D/prep-l1.out)" >&2; exit 1; }
common() { env NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 FORCE_UNMATCHED=1 "$@"; }
fail=0
common STUDY=build ARMS="$SUB" JMH_EXTRA="-f 1 -wi 0 -i 1" bash "$H/run_ab_java.sh" time "$CELL" > "$D/time-build.out" 2>&1; rc=$?
B=$OUT/$CELL/ab-build
if [ $rc -eq 0 ] && tail -1 "$D/time-build.out" | grep -q '^ALLDONE' && [ -s "$B/ab.txt" ] && ls "$B"/ad-NONE.build.*.json "$B"/ad-PQ16.ingest.*.json "$B"/jv-PQ16.build.*.json "$B"/lu-BBQ1.build.*.json > /dev/null 2>&1; then echo "$(date -Is) build dry run ok ($D/time-build.out)"
else echo "build dry run FAILED rc=$rc (see $D/time-build.out)" >&2; tail -5 "$D/time-build.out" >&2; fail=1; fi
env STUDY=reopen bash "$H/run_ab_ext.sh" prep "$CELL" > "$D/prep-reopen.out" 2>&1; rc=$?
if [ $rc -eq 0 ] && ! grep -q '^FAILED' "$D/prep-reopen.out" && grep -q '^ALLDONE prep reopen' "$D/prep-reopen.out"; then echo "$(date -Is) reopen prep ok ($D/prep-reopen.out)"; else echo "reopen prep FAILED rc=$rc (see $D/prep-reopen.out)" >&2; fail=1; fi
common STUDY=reopen bash "$H/run_ab_ext.sh" time "$CELL" > "$D/time-reopen.out" 2>&1; rc=$?
A=$OUT/$CELL/ab-reopen
if [ $rc -eq 0 ] && tail -1 "$D/time-reopen.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] && ls "$A"/ad-INT8.reopen.1.log "$A"/lu-BBQ1.reopen.1.json "$A"/jv-PQ16.reopen.0.json > /dev/null 2>&1; then echo "$(date -Is) reopen dry run ok ($D/time-reopen.out)"
else echo "reopen dry run FAILED rc=$rc (see $D/time-reopen.out)" >&2; tail -5 "$D/time-reopen.out" >&2; fail=1; fi
echo "--- proof: engine and jvector jars the java processes loaded (class-load logs in $D/cl)"
for c in com.arcadedb.index.vector.LSMVectorIndex io.github.jbellis.jvector.graph.GraphIndexBuilder org.apache.lucene.index.IndexWriter; do
  echo "$c: $(grep -h -m1 "^$c source:" "$D"/cl/cl.*.log 2> /dev/null | sed 's/.*source: //' | sort | uniq -c | tr '\n' ' ')"; done
echo "classes loaded from the 26.10.2 wheel engine (must be 0): $(grep -l 'arcadedb-engine-26.10.2' "$D"/cl/cl.*.log 2> /dev/null | wc -l) log files"
echo "log files that loaded any class from jvector-4.0.1 (must be 0): $(grep -l 'jvector-4\.0\.1' "$D"/cl/cl.*.log 2> /dev/null | wc -l)"
echo "GraphIndexBuilder source, processes WITH the ArcadeDB vector index (ad arms): $(for f in $(grep -l '^com.arcadedb.index.vector.LSMVectorIndex ' "$D"/cl/cl.*.log); do grep -h -m1 '^io.github.jbellis.jvector.graph.GraphIndexBuilder source:' "$f"; done | sed 's/.*source: //' | sort | uniq -c | tr '\n' ' ')"
echo "GraphIndexBuilder source, processes WITHOUT it (jv arms): $(for f in $(grep -L '^com.arcadedb.index.vector.LSMVectorIndex ' "$D"/cl/cl.*.log); do grep -h -m1 '^io.github.jbellis.jvector.graph.GraphIndexBuilder source:' "$f"; done | sed 's/.*source: //' | sort | uniq -c | tr '\n' ' ')"
echo "arms.txt AD lines:"; grep -h -A4 '^AD VARIANT' "$B/arms.txt" | cut -c1-260
if [ $fail -eq 0 ] && { n_all=$(grep -h -m1 '^com.arcadedb.index.vector.LSMVectorIndex source:' "$D"/cl/cl.*.log 2> /dev/null | wc -l); n_ok=$(grep -h -m1 '^com.arcadedb.index.vector.LSMVectorIndex source:' "$D"/cl/cl.*.log 2> /dev/null | grep -c "jars-$L1AD/arcadedb-lib/arcadedb-engine-"); [ "$n_all" -gt 0 ] && [ "$n_all" = "$n_ok" ]; } && [ "$(grep -l 'arcadedb-engine-26.10.2' "$D"/cl/cl.*.log 2> /dev/null | wc -l)" = 0 ]; then
  date -Is > "$H/ad-dry-$L1AD.OK"; echo "$(date -Is) ad dry run ok at $L1AD"; bash "$H/release_ad.sh"
else echo "dry_ad: no ad-dry-$L1AD.OK written (a stage failed or the class-load proof does not name jars-$L1AD)" >&2; [ $fail -ne 0 ] || fail=1; fi
exit $fail
