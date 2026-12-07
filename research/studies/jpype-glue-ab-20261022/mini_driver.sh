#!/usr/bin/env bash
# REMOVE WHEN: the JPype glue A/B is finished. mini_driver.sh: the study (A = main bindings, B = branch jpype-glue-crossings; two wheels from ONE base wheel, make_arms.py) on mini lane 2 (CPUs 6,8), started by ~/ab-2610/lanes/lane_queue.sh after native-ab; see README.md "Mini lane port".
# Phases: wait for the lanes calibration DONE (no CPU) -> start rule (lane 2 and lane 1 passed, else NOSTART) -> wait for a free lane and no stage at its alone gate -> sha256 of the copied files -> uv warm-up on the helper cores (network, untimed)
# -> ABBA rounds as run_ab.sh (round 0 dropped, 12 rounds, +2 until every figure has >= 10 clean pairs, cap round MAXR=20), through ab.py --noise (mini's noise log).
# Markers in ~/ab-2610/out/jpype-glue-ab-20261022/: NOSTART (content = reason) or DONE (`rc=N date note`); driver.log, arms.txt, ab.txt, A|B.K.txt|.meta, fig-*.jsonl, noise-slice.jsonl.
# Cancel before the start: `touch ~/ab-2610/conf/skip-jpype-glue` or `touch $OUT/abort` (also stops a running study after its current run).
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
( cd "$H" && nice -n 19 taskset -c "$AB_HELPERS" sha256sum -c mini_SHA256SUMS ) >> "$OUT/driver.log" 2>&1 || { END_NOTE="copied files changed (sha256): stop"; exit 1; }
{ printf 'A main    wheel %s\nB branch  wheel %s\n(python %s, JPype1 %s, numpy %s; both wheels = one base wheel + the bindings of main / of the branch, make_arms.py)\n' "$WHEEL_MAIN" "$WHEEL_BRANCH" "$PYV" "$JP" "$NP"
  echo "probe args: ${PROBE_ARGS:-default (full size)}"; echo "mini lane $LANE CPUs $CPUS siblings ${SIBS:-none} helpers $AB_HELPERS; rounds $ROUNDS cap $MAXR; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; } > "$OUT/arms.txt"
say "$TAG: warm-up of the uv cache (network, helper cores $AB_HELPERS)"
taskset -c "$AB_HELPERS" nice -n 10 bash -c '. "$1/mini_env.sh"; run_arm main -c "import numpy, jpype, arcadedb_embedded; print(\"warm main ok\")"; run_arm branch -c "import numpy, jpype, arcadedb_embedded; print(\"warm branch ok\")"' _ "$H" > "$OUT/warmup.txt" 2>&1
[ "$(grep -c 'warm .* ok' "$OUT/warmup.txt")" = 2 ] || { END_NOTE="uv warm-up failed: see $OUT/warmup.txt"; exit 1; }
export UV_OFFLINE=1
round0_ok() { grep -a -q 'CHECK ok' "$OUT/A.0.txt" && grep -a -q 'CHECK ok' "$OUT/B.0.txt"; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A main "$k"; lane_one B branch "$k"; else lane_one B branch "$k"; lane_one A main "$k"; fi; }
lane_rounds pair; exit $?
