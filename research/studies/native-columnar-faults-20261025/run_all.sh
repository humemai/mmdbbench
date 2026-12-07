#!/usr/bin/env bash
# run_all.sh [smoke]   Cases 1-4 of the native columnar fault probe, both paths (columnar | json = ARCADEDB_NATIVE_BULK=0), same wheel.
# Resumable: a unit with a non-empty results/<unit>.json is skipped. Ends with results/DONE (only when every unit has a result) after compare.py.
# Launch (heavy-job discipline, cores 0-3, never 6,7):
#   cd .../repros/native-columnar-faults-20261025 && HEAVY_CPUS=0-3 NEED_GB=4 bash ../../tools/quiet_build.sh bash $PWD/run_all.sh
set -u
R=$(dirname "$(readlink -f "$0")"); MODE=${1:-full}; CPUS=${CPUS:-0-3}
ENVD=$HOME/build-scratch/native-columnar-faults-20261025/env
if [ "$MODE" = smoke ]; then OUT=$R/results/smoke; KILLS=2; KT=10000; KC=500; DT=10000; DC=1000; RT=10000; RC=1000; RR=1; RN=2
elif [ "$MODE" = smoke2 ]; then OUT=$R/results/smoke2; KILLS=3; KT=400000; KC=10000; DT=10000; DC=1000; RT=10000; RC=1000; RR=1; RN=2   # kill units at full size, 3 kills
else OUT=$R/results; KILLS=20; KT=400000; KC=10000; DT=100000; DC=10000; RT=300000; RC=10000; RR=5; RN=4; fi
mkdir -p "$OUT"; cd "$ENVD" || exit 1
export PROBE_WORK=${PROBE_WORK:-$HOME/build-scratch/native-columnar-faults-20261025/work}
units=()
unit() {   # unit NAME PATHMODE script args...
  local name=$1 pm=$2; shift 2; units+=("$name")
  if [ -s "$OUT/$name.json" ]; then echo "$(date +%T) skip $name"; return; fi
  echo "$(date +%T) start $name"
  PATHMODE=$pm taskset -c "$CPUS" uv run --frozen python -u "$R/$1" "${@:2}" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1 < /dev/null
  echo "$(date +%T) end $name rc=$? $( [ -s "$OUT/$name.json" ] && echo result || echo NO-RESULT )"
}
if [ "$MODE" != smoke2 ]; then
unit control columnar kill.py control
for P in columnar json; do unit det-$P $P det.py --total "$DT" --chunk "$DC"; done
for P in columnar json; do for A in insert_many arrow; do for S in calls onecall; do
  unit readers-$P-$A-$S $P readers.py --api $A --shape $S --total "$RT" --chunk "$RC" --readers "$RN" --reps "$RR"
done; done; done
fi
for P in columnar json; do for A in insert_many arrow; do for S in onecall calls; do
  unit kill-$P-$A-$S $P kill.py drive --unit kill-$P-$A-$S --api $A --shape $S --total "$KT" --chunk "$KC" --kills "$KILLS"
done; done; done
missing=0; for u in "${units[@]}"; do [ -s "$OUT/$u.json" ] || { echo "MISSING $u"; missing=$((missing + 1)); }; done
python3 "$R/compare.py" "$OUT" > "$OUT/RESULT.md"; verdict=$(grep -m1 '^VERDICT' "$OUT/RESULT.md")
if [ "$missing" -eq 0 ]; then echo "$verdict" > "$OUT/DONE"; echo "$(date +%T) DONE $verdict"; else echo "$(date +%T) INCOMPLETE: $missing unit(s) without a result; run again to resume"; exit 2; fi
