#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. mini_driver.sh: A = merge base 564fcc964f, B = PR head 733686c048 of ArcadeData/arcadedb#10577, same wheel, on ONE core pair, pattern of ../savepoint-ab-20261022/mini_driver.sh.
# Registered as the single-lane fallback stage (jobs.conf TAG bucket-freespace; fallback_stage.sh runs it after qMA06 with LANE_MODE=stage: lane 1 CPUs 2,4, wait_alone, cool-down before every timed process). As a lane job (LANE=2|3, no LANE_MODE) it needs a passed calibration (it was FAILED on 2026-10-22).
# Phases: (lane mode: wait for the calibration verdict; stage mode: wait_alone) -> sha256 check of pin + prep.sh (both trees) + uv warm-up on helper cores (network, untimed) -> ABBA rounds (round 0 dropped, ROUNDS=12, +2 until every figure has >= 10 clean pairs, cap MAXR=24) -> tools/ab.py --noise.
# Markers in ~/ab-2610/out/bucket-freespace-ab-20261022/: NOSTART or DONE, driver.log, driver.pid, arms.txt, ab.txt, A|B.K.txt|.meta, fig-*.jsonl, noise-slice.jsonl. Cancel: touch ~/ab-2610/conf/skip-bucket-freespace (before the start: NOSTART) or touch $OUT/abort.
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
( cd "$PIN" && nice -n 19 taskset -c "$AB_HELPERS" sha256sum -c SHA256SUMS ) >> "$OUT/driver.log" 2>&1 || { END_NOTE="pinned files changed (sha256): stop"; exit 1; }
nice -n 19 taskset -c "$AB_HELPERS" "$H/prep.sh" "$PIN" "$TREE" >> "$OUT/driver.log" 2>&1 || { END_NOTE="prep.sh failed: see driver.log"; exit 1; }
{ echo "A = merge base 564fcc964f (every bucket insert walks every slot); B = PR head 733686c048 (page summary); same wheel, trees $TREE-A / $TREE-B, python $PYV, JPype1 $JP, heap ${BF_HEAP:-4g}"
  cat "$PIN/PIN.txt"; echo "mini lane $LANE CPUs $CPUS siblings ${SIBS:-none} helpers $AB_HELPERS mode ${LANE_MODE:-lane}; rounds $ROUNDS cap $MAXR; SCALE=${SCALE:-1} PASSES=${PASSES:-3}; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/arms.txt"
say "$TAG: warm-up of the uv cache and the page cache (network, helper cores $AB_HELPERS)"
taskset -c "$AB_HELPERS" nice -n 10 bash -c '. "$1/mini_env.sh"; run_arm A -c "import jpype, arcadedb_embedded; from arcadedb_embedded.jvm import start_jvm; start_jvm(heap_size=\"512m\"); print(\"warm ok\")"' _ "$H" > "$OUT/warmup.txt" 2>&1
grep -q 'warm ok' "$OUT/warmup.txt" || { END_NOTE="uv warm-up failed: see $OUT/warmup.txt"; exit 1; }
export UV_OFFLINE=1
round0_ok() { [ "$(grep -a -c '^CHECK ok' "$OUT/A.0.txt")" = "$NCHECK" ] && [ "$(grep -a -c '^CHECK ok' "$OUT/B.0.txt")" = "$NCHECK" ]; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A A "$k"; lane_one B B "$k"; else lane_one B B "$k"; lane_one A A "$k"; fi; }
lane_rounds pair; exit $?
