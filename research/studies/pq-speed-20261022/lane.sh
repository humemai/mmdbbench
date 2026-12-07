#!/usr/bin/env bash
# lane.sh REGIME CPUS "TARGETS" ROUNDS LANEID: one lane. Rounds 0..ROUNDS (round 0 = warm-up, dropped by ab.py). Per round every arm x every target once, arm order a cyclic Latin square
# (3 orders, so every ordered pair of arms meets equally often over 3 rounds), target order alternating by round parity. One fresh process per run. Resumable (existing PREFIX.txt+.meta are skipped).
# Env: GATE=1 cool-down gate; ARMS (env.sh). Results: $RES/REGIME/LANEID/ARM.TARGET.K.{txt,meta}.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
REGIME=$1; CPUS=$2; TGTS=$3; ROUNDS=$4; export LANEID=$5; D=$RES/$REGIME/$LANEID; mkdir -p "$D"
read -ra A <<< "$ARMS"; n=${#A[@]}
for k in $(seq 0 "$ROUNDS"); do
  order=(); for i in $(seq 0 $((n - 1))); do order+=("${A[$(( (i + k) % n ))]}"); done
  tl=($TGTS); [ $((k % 2)) = 1 ] && { tl=(); for t in $TGTS; do tl=("$t" "${tl[@]:-}"); done; }
  for t in "${tl[@]}"; do if [ -n "$t" ]; then for arm in "${order[@]}"; do "$H/run_one.sh" "$REGIME" "$CPUS" "$arm" "$t" "$D/$arm.$t.$k"; done; fi; done   # if, not &&: an empty last target made the script exit 1
done
