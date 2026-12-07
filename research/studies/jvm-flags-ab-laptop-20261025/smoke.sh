#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study is finished. smoke.sh [ARMS]: UNTIMED concurrency and crash smoke (smoke.py) for each arm's JVM flags (default arms: A B C D = wheel default, compact headers off, ParallelGC, ZGC); no timing claim.
# Per arm: one `conc` run (8 threads, SMOKE_SECS seconds, default 20), then SMOKE_CYCLES (default 3) crash cycles: `load` in its own process group, kill -9 of the whole group 2+cycle s after the first acknowledged commit, `verify` in a fresh process.
# Results: smoke/results.txt (one line per step: PASS/FAIL + the SMOKE line) and the logs in smoke/. Exit 0 only when every step passed. Run through quiet_build: NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=8-15 tools/quiet_build.sh repros/jvm-flags-ab-laptop-20261025/smoke.sh
# Never the timed pair: refuses a CPUS list that contains core 6 or 7.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; CPUS=${CPUS:-8-15}
python3 -I - "$CPUS" <<'PYEOF' || { echo "CPUS=$CPUS contains the timed cores 6,7: refused" >&2; exit 2; }
import sys
s = set()
for p in sys.argv[1].split(","):
    lo, _, hi = p.partition("-"); s.update(range(int(lo), int(hi or lo) + 1))
sys.exit(1 if s & {6, 7} else 0)
PYEOF
export CPUS; SECS=${SMOKE_SECS:-20}; CYC=${SMOKE_CYCLES:-3}; ARMS=${1:-"A B C D"}; O=${SMOKE_OUT:-$H/smoke}; W=$WORK0/${SMOKE_OUT:+rel-}smoke; mkdir -p "$O" "$W"; : > "$O/results.txt"; RC=0
step() { local name=$1 log=$2 rc=$3; local line; line=$(grep -a -E "^SMOKE" "$log" | head -1); if [ "$rc" = 0 ] && grep -a -q "^CHECK ok smoke_" "$log"; then echo "PASS $name | $line" >> "$O/results.txt"; else echo "FAIL $name rc=$rc | $line $(grep -a -E '^ERROR|Traceback|Error' "$log" | head -2 | tr '\n' ' ')" >> "$O/results.txt"; RC=1; fi; }
for arm in $ARMS; do
  export ARCADEDB_JVM_ARGS; ARCADEDB_JVM_ARGS=$(arm_args "$arm")
  dir=$W/conc.$arm; rm -rf "$dir"; "$H/py.sh" smoke.py conc "$dir" "$SECS" > "$O/conc.$arm.log" 2>&1; step "arm $arm conc ($(arm_cfg "$arm"))" "$O/conc.$arm.log" $?
  for cyc in $(seq 1 "$CYC"); do
    dir=$W/crash.$arm.$cyc; rm -rf "$dir" "$dir.last"; mkdir -p "$dir"
    setsid "$H/py.sh" smoke.py load "$dir" "$dir.last" > "$O/load.$arm.$cyc.log" 2>&1 &
    pid=$!; w=0; while [ ! -s "$dir.last" ] && [ $w -lt 240 ]; do sleep 1; w=$((w + 1)); done
    sleep $((cyc + 1)); kill -9 -- "-$pid" 2> /dev/null; wait "$pid" 2> /dev/null
    "$H/py.sh" smoke.py verify "$dir" "$dir.last" > "$O/verify.$arm.$cyc.log" 2>&1; step "arm $arm crash cycle $cyc (kill -9 after $((cyc + 1)) s, acked $(cat "$dir.last" 2> /dev/null))" "$O/verify.$arm.$cyc.log" $?
    rm -rf "$dir" "$dir.last"
  done
done
cat "$O/results.txt"; exit $RC
