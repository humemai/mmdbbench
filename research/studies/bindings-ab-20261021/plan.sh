#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# plan.sh [list|estimate|run [TIER]]: every A/B pair of the study in priority order (tier 1 first), 12 rounds each (13 runs per arm with the dropped warm-up round)
# and an adaptive top-up inside run_ab.sh to 12 clean pairs, at most 20 rounds. `list` prints "tier | comparison | A | B | args"; `estimate` also prints the
# estimated wall time per tier and in total; `run [TIER]` runs the pairs one after the other (resumable: finished runs are skipped; needs WHEEL=<merged wheel>
# and starts TIMED runs, so only when the laptop is free: nothing else on cores 6-7, no video call). Not started by whoever wrote it.
# Tiers: 1 ingest at 1M rows; 2 udf; 3 ingest at 100k plus the batch-size and declared-type sweeps; 4 materialize at 100k and 1M; 5 callbacks; 6 the small sizes and row_loop;
# 7 loadpath: the engine-side load choices of UPSTREAM-ALIGNMENT.md D1 (parallel/buckets), D2 (async SQL command path), D3 (commitEvery size, IMPORT DATABASE too);
# 8 loadpath D4 (index before or after the load; UNIQUE, NOTUNIQUE, UNIQUE_HASH, buildMode SORTED); it is engine-bound (#10334: 26.10.x builds a UNIQUE index quadratically
# after the load, 26.11.1 picks the sorted build itself), so it runs once per engine: `ENGINE=26.10.2 WHEEL=<26.10.2 wheel> ./plan.sh run 8`, then `ENGINE=main WHEEL=<26.11.1 wheel> ./plan.sh run 8`
# (output ab-engine-<ENGINE>/; gen_tables.py takes the directory: `./gen_tables.py ab-engine-main tables-engine-main`); 9 vectors: D6 (mutationsBeforeRebuild).
# D5 (R35, PRODUCT against INT8) is DEFERRED: not a speed figure until ArcadeData/arcadedb#10514 lands. vectors.py already has the `int8` and `product` arms (product never run); `plan.sh deferred` lists it.
# The async writers default to cores minus 1 and the A/B box pins cores 6-7, so tier 7 sets --workers 2 explicitly; the output records it (RESULT workers, cpus).
H=$(cd "$(dirname "$0")" && pwd); ROUNDS=${ROUNDS:-12}; MAX=${MAX:-20}
SHAPES="numeric mixed temporal"
ing() { local t=$1 n=$2 s=$3; shift 3; while [ $# -gt 0 ]; do echo "$t|ingest|$1|$2|--rows $n --shape $s"; shift 2; done; }
lpp() { local t=$1 n=$2 a=$3 b=$4; echo "$t|loadpath|$a|$b|--rows $n --workers 2"; }
lp7() {
  for bk in 1 2 4 8; do lpp 7 1000000 sync@bk$bk par@bk$bk; done                      # D1: is the gain from parallel=True there at every bucket count, as import.md says?
  lpp 7 1000000 par@bk1 par@bk2; lpp 7 1000000 par@bk2 par@bk8                        # D1: does the bucket count change the parallel load itself (lvca: one bucket gives no async gain)?
  for bk in 1 8; do lpp 7 100000 sync@bk$bk par@bk$bk; done                           # D1 at the small size
  for n in 100000 1000000; do lpp 7 $n par@bk2 async_command@bk2; done; lpp 7 100000 par@bk1 async_command@bk1   # D2: the async SQL command path against insert_many(parallel=True) (also rows_lost)
  for n in 100000 1000000; do lpp 7 $n sync@bs1000 sync@bs10000; lpp 7 $n sync@bs5000 sync@bs10000; lpp 7 $n sync@bs10000 sync@bs100000; done; lpp 7 1000000 sync@bs10000 sync@bs50000   # D3: commit size
  for n in 100000 1000000; do lpp 7 $n import_csv@bs5000 import_csv@bs50000; done; lpp 7 1000000 import_csv@bs5000 import_csv@bs10000; lpp 7 1000000 import_csv@bs50000 import_csv@bs100000   # D3: IMPORT DATABASE commitEvery
  for n in 100000 1000000; do lpp 8 $n idx_unique_before idx_unique_after; lpp 8 $n idx_notunique_before idx_notunique_after; lpp 8 $n idx_hash_before idx_hash_after; lpp 8 $n idx_unique_after idx_unique_sorted_after; done   # D4
  for n in 20000 50000; do echo "9|vectors|mbr_default|mbr_high+rebuild|--rows $n --dim 128"; echo "9|vectors|mbr_default|mbr_high|--rows $n --dim 128"; done   # D6
}
pairs() {
  for s in $SHAPES; do ing 1 1000000 $s insert_columns insert_dataframe_pandas  insert_columns insert_dataframe_polars  insert_columns insert_arrow  insert_many insert_dataframe_pandas  insert_dataframe_pandas insert_dataframe_polars; done
  for n in 10000 100000 1000000; do for m in select where; do echo "2|udf|python_function|sql_expression|--mode $m --rows $n"; done; done
  for n in 100000 1000000; do for m in select where; do echo "2|udf|python_function|python_function_det|--mode $m --rows $n"; done; done
  for s in $SHAPES; do ing 3 100000 $s insert_columns insert_dataframe_pandas  insert_columns insert_dataframe_polars  insert_columns insert_arrow  insert_many insert_dataframe_pandas  insert_dataframe_pandas insert_dataframe_polars; done
  for s in $SHAPES; do echo "3|ingest|insert_dataframe_pandas|insert_dataframe_pandas+declared|--rows 1000000 --shape $s"; echo "3|ingest|insert_columns|insert_columns+declared|--rows 1000000 --shape $s"; done
  echo "3|ingest|insert_many|insert_many+declared|--rows 1000000 --shape mixed"
  for b in 1000 50000; do echo "3|ingest|insert_dataframe_pandas@bs10000|insert_dataframe_pandas@bs$b|--rows 1000000 --shape numeric"; done
  for n in 1000000 100000; do for s in numeric strings; do
    for p in "to_polars to_arrow" "to_polars to_dataframe" "to_arrow to_columns" "to_columns to_dataframe" "to_dataframe to_list" "to_arrow to_list"; do set -- $p; echo "4|materialize|$1|$2|--rows $n --shape $s"; done; done; done
  for n in 100000 1000000; do for via in insert_many insert_columns; do for a in after_create_noop before_create_noop before_create_veto_none; do echo "5|callbacks|none|$a|--rows $n --via $via"; done; done; done
  lp7
  for s in $SHAPES; do ing 6 10000 $s insert_many insert_dataframe_pandas  insert_columns insert_arrow  insert_columns insert_dataframe_pandas; echo "6|ingest|row_loop|insert_many|--rows 10000 --shape $s"; done
  for s in numeric strings; do for p in "to_polars to_arrow" "to_polars to_dataframe" "to_arrow to_columns" "to_columns to_dataframe" "to_dataframe to_list" "to_arrow to_list"; do set -- $p; echo "6|materialize|$1|$2|--rows 1000 --shape $s"; done; done
}
# seconds of ONE run, start to exit (uv start, JVM start, data, setup, the timed call, check), from calibration.txt (4g heap, untimed, cores 4,5,8,9,12,13) with
# the slower arm of a pair taken; GATE_S is the expected wait for the 65 C gate before each run, ASSUMED (the gate waits at most 300 s).
runsec() { case "$1:$2" in
  ingest:1000000) echo 9.5;; ingest:100000) echo 3.8;; ingest:10000) echo 3;; materialize:1000000) echo 8;; materialize:100000) echo 3.5;; materialize:1000) echo 2.5;;
  udf:1000000) echo 10;; udf:100000) echo 4;; udf:10000) echo 2.5;; callbacks:1000000) echo 9.5;; callbacks:100000) echo 3.5;; *) echo 5;; esac; }
# loadpath and vectors: wall seconds of ONE run per arm from calibration2.txt (calibrate2.sh: untimed, 4g heap, cores 12,13; vectors 50k is interpolated between the 20k and 100k runs), the slower arm of a pair.
armsec() { local n=$2; case "$1:$n" in
  async_command*:1000000) echo 20.2;; idx_unique_after:1000000) echo 25.8;; idx_unique_before:1000000|idx_hash_*:1000000) echo 17.1;; idx_*:1000000) echo 13;; *:1000000) echo 9.7;;
  async_command*:100000) echo 5.4;; idx_*:100000) echo 5.1;; *:100000) echo 4.4;; *:20000) echo 20;; *:50000) echo 65;; *) echo 5;; esac; }
GATE_S=${GATE_S:-20}; TOPUP=${TOPUP:-2}; ENGINES=${ENGINES:-2}   # tier 8 runs once per engine
case "${1:-estimate}" in
  list) pairs | tr '|' '\t' ;;
  estimate) pairs | while IFS='|' read -r t c a b args; do n=$(echo "$args" | sed -n 's/.*--rows \([0-9]*\).*/\1/p')
        if [ "$c" = loadpath ] || [ "$c" = vectors ]; then x=$(armsec "$a" "$n"); y=$(armsec "$b" "$n"); r=$(echo "$x $y" | awk '{print ($1 > $2) ? $1 : $2}'); else r=$(runsec "$c" "$n"); fi
        echo "$t|$c|$a|$b|$args|$r"; done |
      awk -F'|' -v R=$ROUNDS -v T=$TOPUP -v G=$GATE_S -v E=$ENGINES '
      { runs = 2 * (R + 1 + T); sec = runs * ($6 + G); if ($1 == 8) sec *= E; tier[$1] += sec; tot += sec; np[$1]++; printf "%s\t%s\t%s\t%s\t%s\t%.0f min\n", $1, $2, $3, $4, $5, sec / 60 }
      END { print ""; for (t = 1; t <= 9; t++) printf "tier %d: %d pairs, %.1f h%s\n", t, np[t], tier[t] / 3600, (t == 8 ? sprintf(" (all %d engines)", E) : ""); printf "total: %d pairs (tier 8 counted once per engine: %d runs of it), %.1f h (%d rounds + %d top-up on average, %d s gate wait per run assumed)\n", NR, np[8] * E, tot / 3600, R, T, G; print "deferred, not counted: D5 (R35) PRODUCT against INT8, waiting for ArcadeData/arcadedb#10514" }' ;;
  run) shift; want=${1:-}; pairs | sort -t'|' -s -k1,1n | while IFS='|' read -r t c a b args; do [ -n "$want" ] && [ "$t" != "$want" ] && continue
         NPAIR=$((${NPAIR:-0} + 1)); [ -n "${LIMIT:-}" ] && [ "$NPAIR" -gt "$LIMIT" ] && break   # LIMIT=n: only the first n pairs (dry runs)
         echo "== tier $t $c $a vs $b $args"
         if [ "$t" = 8 ]; then : "${ENGINE:?tier 8 is engine-bound: set ENGINE=26.10.2 or main, and WHEEL to the wheel of that engine}"; OUT=${OUT_ROOT:-$H}/ab-engine-$ENGINE "$H/run_ab.sh" "$c" "$a" "$b" $args -n "$ROUNDS" -m "$MAX"
         else "$H/run_ab.sh" "$c" "$a" "$b" $args -n "$ROUNDS" -m "$MAX"; fi
         rc=$?; [ "$rc" = 75 ] && exit 75   # 2026-10-23: night queue deadline: stop here, the queue resumes the study
         [ "$rc" = 4 ] && { echo "PLAN ABORT (rc 4): the runs of tier $t $c $a vs $b produce no result; the rest of this plan.sh call is NOT run"; exit 4; }; done ;;
  deferred) echo "D5 (R35): vectors.py --arm int8 vs --arm product, 100,000 vectors of 384 dimensions. DEFERRED: PRODUCT is not a speed figure until ArcadeData/arcadedb#10514 lands (the arm has never been run)." ;;
  *) echo "usage: plan.sh [list|estimate|deferred|run [TIER]]"; exit 2 ;;
esac
