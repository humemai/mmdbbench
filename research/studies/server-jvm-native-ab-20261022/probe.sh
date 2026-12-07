#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. probe.sh OUTDIR [CPUS] [HELPERS]: UNTIMED scaling probe of the two insub statements (README "Untimed probe") for the JVM image defaults (A) and the native image (B):
# rows 3000 / 10000 / 30000 (PROBE_SIZES), cap PROBE_CAP_S (600). Heavy when native is slow: start it through tools/quiet_build.sh on the laptop (NEED_GB=6), or on a free helper slot of mini by the parent.
# Output: OUTDIR/probe.log (`PROBE ...` and `PROBE-SCALE ...` lines), OUTDIR/DONE. Containers srvab-*, removed by srvrun.py.
set -u; D=$(cd "$(dirname "$0")" && pwd); O=${1:?OUTDIR}; export CPUS=${2:-12,13} HELPERS=${3:-14,15} MEM=${MEM:-4g}; mkdir -p "$O"
for a in A B; do echo "=== $a (cpus $CPUS, mem $MEM, cap ${PROBE_CAP_S:-600} s)"; taskset -c "$HELPERS" python3 -I "$D/srvrun.py" $a --probe 2>&1 | cut -c1-300; done > "$O/probe.log" 2>&1
touch "$O/DONE"
