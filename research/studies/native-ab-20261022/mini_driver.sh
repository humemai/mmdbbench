#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study is finished. mini_driver.sh: the native-ab study (A = JPype wheel, B = native image) on mini lane 2 (CPUs 6,8), started detached by mini_launch.sh; see README.md "Mini lane port".
# Phases: wait for the lanes calibration DONE (no CPU: a sleep loop) -> start rule (lane 2 and lane 1 passed, else NOSTART marker and exit) -> wait for a free lane and no stage at its alone gate -> pin check + uv warm-up
# on the helper cores (network, untimed) -> ABBA rounds as the laptop's run_ab.sh (round 0 dropped, 12 rounds, +2 until every figure has >= 10 clean pairs, cap round MAXR=24), through ab.py --noise (mini's noise log).
# Markers in ~/ab-2610/out/native-ab-20261022/: NOSTART (start rule said no; content = reason) or DONE (content `rc=N date note`); driver.log, driver.pid, ab.txt, A|B.K.txt|.meta, fig-*.jsonl, noise-slice.jsonl.
# Cancel before the start: `touch ~/ab-2610/conf/skip-native-ab` or `touch $OUT/abort` (also stops a running study after its current run).
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
( cd "$PIN" && nice -n 19 taskset -c "$AB_HELPERS" sha256sum -c SHA256SUMS ) >> "$OUT/driver.log" 2>&1 || { END_NOTE="pinned library changed (sha256): stop"; exit 1; }
{ printf 'A JPype wheel %s (python %s, JPype1 %s, numpy %s)\nB native image %s (glue %s/glue, isolate args %s)\n' "$WHEEL_JPYPE" "$PYV" "$JP" "$NP" "$PIN/lib/libarcadedb.so" "$PIN" "$ISOLATE_ARGS"; cat "$PIN/PIN.txt"
  echo "mini lane $LANE CPUs $CPUS siblings $SIBS helpers $AB_HELPERS; rounds $ROUNDS cap $MAXR; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/arms.txt"
say "$TAG: warm-up of the uv cache (network, helper cores $AB_HELPERS)"
taskset -c "$AB_HELPERS" nice -n 10 bash -c '. "$1/mini_env.sh"; run_arm A -c "import numpy, jpype, arcadedb_embedded; print(\"warm A ok\")"; run_arm B -c "import numpy, jpype; print(\"warm B ok\")"' _ "$H" > "$OUT/warmup.txt" 2>&1
[ "$(grep -c 'warm . ok' "$OUT/warmup.txt")" = 2 ] || { END_NOTE="uv warm-up failed: see $OUT/warmup.txt"; exit 1; }
export UV_OFFLINE=1
round0_ok() { [ "$(grep -a -c 'CHECK ok' "$OUT/A.0.txt")" = 4 ] && [ "$(grep -a -c 'CHECK ok' "$OUT/B.0.txt")" = 4 ]; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A A "$k"; lane_one B B "$k"; else lane_one B B "$k"; lane_one A A "$k"; fi; }
lane_rounds pair; exit $?
