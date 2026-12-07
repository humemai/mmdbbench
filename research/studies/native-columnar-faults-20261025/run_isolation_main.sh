#!/usr/bin/env bash
# run_isolation_main.sh   The jvm units of run_isolation.sh (insert_many, ids) on the wheel built from humemai main 2817fd1c3f (engine = ArcadeData main of 2026-10-22 08:24, 26.11.1-SNAPSHOT).
#   cd .../repros/native-columnar-faults-20261025 && HEAVY_CPUS=8-11 NEED_GB=4 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh bash $PWD/run_isolation_main.sh
set -u
R=$(dirname "$(readlink -f "$0")"); OUT=$R/results/isolation; mkdir -p "$OUT"
export PROBE_WORK=${PROBE_WORK:-$HOME/build-scratch/isolation-probe-20261025/work}; mkdir -p "$PROBE_WORK"
cd "$HOME/build-scratch/isolation-probe-20261025/jvm-main" || exit 1
for I in none rc rr; do
  name=jvmmain-insert_many-ids-$I; [ -s "$OUT/$name.json" ] && { echo "$(date +%T) skip $name"; continue; }
  echo "$(date +%T) start $name"
  ENGINE=jvm uv run --frozen python -u "$R/isolation.py" --iso "$I" --scan ids --writer insert_many --total 300000 --chunk 10000 --readers 4 --reps 5 --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1 < /dev/null
  echo "$(date +%T) end $name rc=$? $( [ -s "$OUT/$name.json" ] && echo result || echo NO-RESULT )"
done
echo "$(date +%T) DONE jvmmain"
