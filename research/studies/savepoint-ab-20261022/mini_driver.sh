#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. mini_driver.sh: the savepoint-ab study (A = savepoints on, B = off, one engine jar) on a mini lane (default lane 2, CPUs 6,8), pattern of ../native-ab-20261022/mini_driver.sh.
# Phases: wait for the lanes calibration DONE (no CPU) -> start rule (lane_lib.sh: lane and lane 1 passed, else NOSTART and exit) -> free lane, no stage at its alone gate -> pin check + prep.sh (tree) + uv warm-up on the helper cores (network, untimed)
# -> ABBA rounds (round 0 dropped, ROUNDS=12, +2 until every figure has >= 10 clean pairs, cap MAXR=24), tools/ab.py --noise (mini's noise log). Markers in ~/ab-2610/out/savepoint-ab-20261022/: NOSTART or DONE, driver.log, driver.pid, ab.txt, A|B.K.txt|.meta, fig-*.jsonl.
# Cancel: `touch ~/ab-2610/conf/skip-savepoint-ab` (before the start: NOSTART) or `touch $OUT/abort` (stops after the current run, writes DONE).
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
( cd "$PIN" && nice -n 19 taskset -c "$AB_HELPERS" sha256sum -c SHA256SUMS ) >> "$OUT/driver.log" 2>&1 || { END_NOTE="pinned files changed (sha256): stop"; exit 1; }
nice -n 19 taskset -c "$AB_HELPERS" "$H/prep.sh" "$PIN" "$TREE" >> "$OUT/driver.log" 2>&1 || { END_NOTE="prep.sh failed: see driver.log"; exit 1; }
{ echo "A savepoints ON (engine default, arcadedb.txStatementSavepointMaxEntries=100000); B savepoints OFF (-Darcadedb.txStatementSavepointMaxEntries=0 through start_jvm(jvm_args=[...])); same tree $TREE, python $PYV, JPype1 $JP, heap ${SP_HEAP:-4g}"
  cat "$PIN/PIN.txt"; echo "mini lane $LANE CPUs $CPUS siblings $SIBS helpers $AB_HELPERS; rounds $ROUNDS cap $MAXR; SCALE=${SCALE:-1} PASSES=${PASSES:-3}; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/arms.txt"
say "$TAG: warm-up of the uv cache and the page cache (network, helper cores $AB_HELPERS)"
taskset -c "$AB_HELPERS" nice -n 10 bash -c '. "$1/mini_env.sh"; run_arm A -c "import jpype, arcadedb_embedded; from arcadedb_embedded.jvm import start_jvm; start_jvm(heap_size=\"512m\"); print(\"warm ok\")"' _ "$H" > "$OUT/warmup.txt" 2>&1
grep -q 'warm ok' "$OUT/warmup.txt" || { END_NOTE="uv warm-up failed: see $OUT/warmup.txt"; exit 1; }
export UV_OFFLINE=1
round0_ok() { [ "$(grep -a -c '^CHECK ok' "$OUT/A.0.txt")" = "$NCHECK" ] && [ "$(grep -a -c '^CHECK ok' "$OUT/B.0.txt")" = "$NCHECK" ]; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A A "$k"; lane_one B B "$k"; else lane_one B B "$k"; lane_one A A "$k"; fi; }
lane_rounds pair; exit $?
