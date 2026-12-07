#!/usr/bin/env bash
# Kit bindings-ab-2612dev2c-laptop-20261207 (#353); pairs and estimate model as in ../bindings-ab-laptop-20261023, run times re-measured (calibration.txt).
# plan.sh [list|estimate|run [TIER]]: the ported A/B pairs (README amendment 2026-10-30) in priority order, per package. `list`: "tier | comparison | A | B | args"; `estimate`: wall time per tier and in total for PKGS packages (default 2: native, jvm);
# `run [TIER]` runs the pairs of ONE package (PACKAGE=jvm|native, OUT required) one after the other through pair_ab.sh (resumable). Starts TIMED runs: only through run_ab.sh (timed lock) or dry.sh.
# Tiers: 1 ingest at BIG rows (insert_columns / insert_dataframe pandas|polars / insert_arrow, 3 shapes); 2 udf (Python function vs the same logic as an SQL expression; deterministic=True vs False), MID and BIG rows, select and where;
# 3 ingest declared types and batch size at BIG rows; 5 callbacks (db.on before/after create on the bulk paths) at BIG rows. DROPPED from the old plan: tier 4 and 6 materialize (result-transport-ab covers it), tier 6 small sizes and row_loop,
# the 100k ingest pairs of tier 3, `insert_many+declared`, tiers 7 and 8 (loadpath: ingest-index-matrix and wrapper-vs-dsl-load cover load paths and index placement), tier 9 vectors, callbacks at 100k, udf at 10k.
# A/A PAIRS (README 'Study standard (DECISIONS #240)', 2026-11-06, point 1 option b): ONE per tier family and package, the SAME arm on both sides, listed FIRST of their tier so the noise floor exists before the pairs it judges: tier 1 `insert_columns` vs itself (1,000,000 mixed rows; also the A/A of tier 3, same comparison `ingest`),
# tier 2 `python_function` vs itself (select, BIG rows; also the A/A of the where pairs), tier 5 `none` vs `none` (insert_many, BIG rows). A pair with A equal to B is an A/A pair; score.py reads them (family = comparison). 3 extra pairs per package (40 in all).
# Sizes: BIG (default 1,000,000), MID (100,000); dry runs scale them down (dry.sh). Env LIMIT=n: only the first n pairs. ROUNDS/MAX: 12/20.
H=$(cd "$(dirname "$0")" && pwd); ROUNDS=${ROUNDS:-12}; MAX=${MAX:-20}; BIG=${BIG:-1000000}; MID=${MID:-100000}
SHAPES="numeric mixed temporal"
ing() { local t=$1 n=$2 s=$3; shift 3; while [ $# -gt 0 ]; do echo "$t|ingest|$1|$2|--rows $n --shape $s"; shift 2; done; }
aa() { echo "1|ingest|insert_columns|insert_columns|--rows $BIG --shape mixed"; echo "2|udf|python_function|python_function|--mode select --rows $BIG"; echo "5|callbacks|none|none|--rows $BIG --via insert_many"; }
pairs() {
  aa
  for s in $SHAPES; do ing 1 $BIG $s insert_columns insert_dataframe_pandas  insert_columns insert_dataframe_polars  insert_columns insert_arrow  insert_many insert_dataframe_pandas  insert_dataframe_pandas insert_dataframe_polars; done
  for n in $MID $BIG; do for m in select where; do echo "2|udf|python_function|sql_expression|--mode $m --rows $n"; echo "2|udf|python_function|python_function_det|--mode $m --rows $n"; done; done
  for s in $SHAPES; do echo "3|ingest|insert_dataframe_pandas|insert_dataframe_pandas+declared|--rows $BIG --shape $s"; echo "3|ingest|insert_columns|insert_columns+declared|--rows $BIG --shape $s"; done
  for b in 1000 50000; do echo "3|ingest|insert_dataframe_pandas@bs10000|insert_dataframe_pandas@bs$b|--rows $BIG --shape numeric"; done
  for via in insert_many insert_columns; do for a in after_create_noop before_create_noop before_create_veto_none; do echo "5|callbacks|none|$a|--rows $BIG --via $via"; done; done
}
# seconds of ONE run, start to exit (uv start, package start, data, setup, the timed call, check): the largest wall time of calibration.txt (this kit, one run per arm of each family on both wheels, cores 14,15 of the laptop, which are slower than the timed cores, so an upper bound; the one slow native run is insert_arrow on the temporal shape); ANALYSE_S = ab.py and to_jsonl.py per pair visit, measured in a dry run. NOT a timing of the study (the dry run's
# timings are not timings): `estimate` is a model, replaced by the first ab/ rows. GATE_S = expected wait before each run (night_arm_gate), ASSUMED 20 s as in the old model.
runsec() { case "$1:$2" in
  ingest:1000000) echo 24;; ingest:100000) echo 4;; udf:1000000) echo 13;; udf:100000) echo 4;; callbacks:1000000) echo 18;; *) echo 5;; esac; }
ANALYSE_S=${ANALYSE_S:-45}; GATE_S=${GATE_S:-20}; TOPUP=${TOPUP:-2}; PKGS=${PKGS:-2}
case "${1:-estimate}" in
  list) pairs | tr '|' '\t' ;;
  estimate) pairs | while IFS='|' read -r t c a b args; do n=$(echo "$args" | sed -n 's/.*--rows \([0-9]*\).*/\1/p'); echo "$t|$c|$a|$b|$args|$(runsec "$c" "$n")"; done |
      awk -F'|' -v R=$ROUNDS -v T=$TOPUP -v G=$GATE_S -v P=$PKGS -v AN=$ANALYSE_S '{ runs = 2 * (R + 1 + T); sec = (runs * ($6 + G) + AN) * P; tier[$1] += sec; tot += sec; np[$1]++; if ($3 == $4) { aah += sec; naa++ } }
      END { for (t = 1; t <= 5; t++) if (np[t]) printf "tier %d: %d pairs x %d packages, %.1f h\n", t, np[t], P, tier[t] / 3600; printf "total: %d pairs x %d packages, %.1f h (%d rounds + %d top-up on average, %d s gate wait per run assumed); of which %d A/A pairs per package, %.1f h; without them %.1f h\n", NR, P, tot / 3600, R, T, G, naa, aah / 3600, (tot - aah) / 3600 }' ;;
  run) shift; want=${1:-}; : "${PACKAGE:?set PACKAGE=jvm|native}"; pairs | sort -t'|' -s -k1,1n | while IFS='|' read -r t c a b args; do [ -n "$want" ] && [ "$t" != "$want" ] && continue
         NPAIR=$((${NPAIR:-0} + 1)); [ -n "${LIMIT:-}" ] && [ "$NPAIR" -gt "$LIMIT" ] && break
         echo "== $PACKAGE tier $t $c $a vs $b $args"
         "$H/pair_ab.sh" "$c" "$a" "$b" $args -n "$ROUNDS" -m "$MAX" < /dev/null
         rc=$?; [ "$rc" = 75 ] && exit 75
         [ "$rc" = 4 ] && { echo "PLAN ABORT (rc 4): the runs of $PACKAGE tier $t $c $a vs $b produce no result; the rest of this plan.sh call is NOT run"; exit 4; }
         [ "$rc" = 0 ] || { echo "PLAN rc=$rc: $PACKAGE tier $t $c $a vs $b: stop"; exit "$rc"; }; done ;;
  *) echo "usage: plan.sh [list|estimate|run [TIER]]"; exit 2 ;;
esac
