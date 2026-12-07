#!/usr/bin/env bash
# run_all.sh [smoke]   Cases 1-7 of the merged-native fault probe (cases 1-4 on both bulk paths: columnar = default | json = ARCADEDB_NATIVE_BULK=0), one wheel.
# Resumable: a unit with a non-empty results/<unit>.json is skipped. Ends with results/DONE (only when every unit has a result) after compare.py.
# Launch (heavy-job discipline: quiet flag + memory gate via quiet_build.sh, cores 0-3, never 6,7):
#   cd .../repros/native-merged-faults-20261026 && HEAVY_CPUS=0-3 NEED_GB=4 bash ../../tools/quiet_build.sh bash $PWD/run_all.sh [smoke]
set -u
R=$(dirname "$(readlink -f "$0")"); MODE=${1:-full}; CPUS=${CPUS:-0-3}
ENVD=$HOME/build-scratch/native-merged-faults-20261026/env
if [ "$MODE" = smoke ]; then OUT=$R/results/smoke; KILLS=2; KT=100000; KC=5000; KDT=50000; DT=10000; DC=1000; RT=20000; RC=2000; RR=1; RN=2; GB="--nv 12000 --vb 4000 --vc 1000 --eb 4000 --ec 2000"; AT="--t 1000 --r 20"; SIGREPS=3
else OUT=$R/results; KILLS=20; KT=400000; KC=10000; KDT=200000; DT=100000; DC=10000; RT=300000; RC=10000; RR=5; RN=4; GB=""; AT=""; SIGREPS=20; fi
mkdir -p "$OUT"; cd "$ENVD" || exit 1
export PROBE_WORK=${PROBE_WORK:-$HOME/build-scratch/native-merged-faults-20261026/work}; mkdir -p "$PROBE_WORK"
units=()
unit() {   # unit NAME PATHMODE script args...
  local name=$1 pm=$2; shift 2; units+=("$name")
  if [ -s "$OUT/$name.json" ]; then echo "$(date +%T) skip $name"; return; fi
  echo "$(date +%T) start $name"
  PATHMODE=$pm taskset -c "$CPUS" uv run --frozen python -u "$R/$1" "${@:2}" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1 < /dev/null
  echo "$(date +%T) end $name rc=$? $( [ -s "$OUT/$name.json" ] && echo result || echo NO-RESULT )"
}
unit control columnar kill.py control
unit control5 columnar graphbatch.py control
for P in columnar json; do unit det-$P $P det.py --total "$DT" --chunk "$DC"; done
for P in columnar json; do for A in insert_many arrow; do for S in calls onecall; do
  unit readers-$P-$A-$S $P readers.py --api $A --shape $S --total "$RT" --chunk "$RC" --readers "$RN" --reps "$RR"
done; done; done
for P in columnar json; do for A in insert_many arrow; do for S in onecall calls; do
  unit kill-$P-$A-$S $P kill.py drive --unit kill-$P-$A-$S --api $A --shape $S --total "$KT" --chunk "$KC" --kills "$KILLS"
done; done; done
for P in columnar json; do   # NEW: insert_many with NO commit_every (the merged default, 1000 rows per transaction)
  unit kill-$P-insert_many_default-onecall $P kill.py drive --unit kill-$P-insert_many_default-onecall --api insert_many_default --shape onecall --total "$KDT" --chunk 1000 --kills "$KILLS"
done
unit graphbatch-default columnar graphbatch.py drive --unit graphbatch-default --mode default --kills "$KILLS" $GB
unit graphbatch-wal columnar graphbatch.py drive --unit graphbatch-wal --mode wal --kills "$KILLS" $GB
unit async-default columnar asyncx.py drive --unit async-default --par 0 --kills "$KILLS" $AT
unit async-p1 columnar asyncx.py drive --unit async-p1 --par 1 --kills "$KILLS" $AT
unit sigint-fn columnar sigint.py drive --scenario fn --reps "$SIGREPS"
unit sigint-insert columnar sigint.py drive --scenario insert --reps "$SIGREPS"
missing=0; for u in "${units[@]}"; do [ -s "$OUT/$u.json" ] || { echo "MISSING $u"; missing=$((missing + 1)); }; done
python3 "$R/compare.py" "$OUT" > "$OUT/RESULT.md"; verdict=$(grep -m1 '^VERDICT' "$OUT/RESULT.md")
if [ "$missing" -eq 0 ]; then echo "$verdict" > "$OUT/DONE"; echo "$(date +%T) DONE $verdict"; else echo "$(date +%T) INCOMPLETE: $missing unit(s) without a result; run again to resume"; exit 2; fi
