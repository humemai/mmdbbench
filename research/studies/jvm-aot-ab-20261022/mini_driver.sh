#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. mini_driver.sh: the AOT-cache study (A none, B1 broad cache, B2 tiny cache) on mini lane 3 (E cores 12,13), started detached by mini_launch.sh; see README.md "Mini lane port".
# Phases: wait for the lanes calibration DONE (sleep loop, no CPU) -> start rule (lane 3 and lane 1 passed, else NOSTART marker and exit) -> wait for a free lane and no stage at its alone gate -> uv warm-up on the helper cores
# (network, untimed) -> create + verify both caches ON MINI on the lane CPUs (untimed) -> ABBA rounds as the laptop's run_ab.sh (even A,B1,B2; odd B2,B1,A; round 0 dropped; 12 rounds, +2 until every figure has >= 10 clean pairs, cap MAXR=24),
# through ab.py --noise (mini's noise log). Markers in ~/ab-2610/out/jvm-aot-ab-20261022/: NOSTART (content = reason) or DONE (content `rc=N date note`); driver.log, ab.txt, arms.txt, A|B1|B2.K.txt|.meta, fig-*.jsonl, noise-slice.jsonl.
# Cancel before the start: `touch ~/ab-2610/conf/skip-jvm-aot` or `touch $OUT/abort` (also stops a running study after its current run).
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
say "$TAG: warm-up of the uv cache (network, helper cores $AB_HELPERS)"
taskset -c "$AB_HELPERS" nice -n 10 "$H/mini_py.sh" -c 'import arcadedb_embedded; print("warm ok")' > "$OUT/warmup.txt" 2>&1
grep -q 'warm ok' "$OUT/warmup.txt" || { END_NOTE="uv warm-up failed: see $OUT/warmup.txt"; exit 1; }
export UV_OFFLINE=1
lane_wait 1 || { END_NOTE="stopped before cache creation"; exit 0; }
CPUS=$CPUS "$H/mini_mkcache.sh" > "$OUT/mkcache.out" 2>&1 || { END_NOTE="cache creation or verification failed: see $OUT/mkcache.out and $CACHE_DIR/*.log"; exit 1; }
{ echo "wheel $WHEEL (python $PYV)"; cat "$CACHE_DIR/creation.txt"; ls -l "$CACHE_DIR"/*.aot
  echo "mini lane $LANE CPUs $CPUS (E cores: ratios are hints for P-core claims) helpers $AB_HELPERS; rounds $ROUNDS cap $MAXR; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/arms.txt"
round0_ok() { local a; for a in A B1 B2; do grep -a -q 'CHECK ok' "$OUT/$a.0.txt" || return 1; done; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A A "$k"; lane_one B1 B1 "$k"; lane_one B2 B2 "$k"; else lane_one B2 B2 "$k"; lane_one B1 B1 "$k"; lane_one A A "$k"; fi; }
lane_rounds pair; exit $?
