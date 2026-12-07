#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. laptop_heavy.sh OUTDIR: LAPTOP, UNTIMED (heavy: start it through tools/quiet_build.sh, NEED_GB=6, in the background; a quiet_build slot can take hours). Lane CPUs 12,13, client 14,15, as smoke_direct.sh.
# Step 1: ONE full-size A run and ONE full-size B run (defaults of srvrun.py, wall time per run in OUTDIR/wall.txt): gives the run length and shows the full-size figures once (not a measurement: laptop E cores, loaded machine, one run each).
# Step 2: the IN / NOT IN scaling probe (probe.sh, 3000/10000/30000 rows, cap 600 s) for A and B.
# Output: OUTDIR/full.A.txt, full.B.txt, wall.txt, probe/probe.log, OUTDIR/DONE. Copy the small text files into laptop-untimed/ of this folder afterwards (collect: cp OUTDIR/*.txt OUTDIR/probe/probe.log laptop-untimed/).
set -u; D=$(cd "$(dirname "$0")" && pwd); O=${1:?OUTDIR}; mkdir -p "$O"; export CPUS=12,13 HELPERS=14,15 MEM=4g CACHE=$O/cache
taskset -c 14,15 python3 -I "$D/srvrun.py" --build-cache > "$O/cache.txt" 2>&1
for a in A B; do s=$(date +%s.%N); taskset -c 14,15 python3 -I "$D/srvrun.py" $a > "$O/full.$a.txt" 2>&1; echo "arm $a wall $(awk -v a=$s -v b=$(date +%s.%N) 'BEGIN{printf "%.0f", b-a}') s, CHECK ok lines $(grep -c 'CHECK ok' "$O/full.$a.txt")" >> "$O/wall.txt"; done
bash "$D/probe.sh" "$O/probe" 12,13 14,15
touch "$O/DONE"
